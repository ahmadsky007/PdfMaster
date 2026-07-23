from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Awaitable, Callable

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, Message

from . import keyboards, pdfops
from .config import Settings
from .session import SessionStore
from .states import Flow

logger = logging.getLogger(__name__)
router = Router()

WELCOME = (
    "<b>📄 PDFMaster</b> — iLovePDF, right inside Telegram.\n\n"
    "Send me a <b>PDF</b> and I'll show you what I can do: split, merge, "
    "compress, rotate, extract or delete pages, add page numbers or a "
    "watermark, protect or unlock, convert to images, and more.\n\n"
    "Send <b>images</b> and I'll turn them into a PDF.\n\n"
    "Send several PDFs to merge them. Use /reset to start over."
)


# --------------------------------------------------------------------------- #
# Commands
# --------------------------------------------------------------------------- #
@router.message(CommandStart())
@router.message(Command("help"))
async def cmd_start(message: Message, store: SessionStore) -> None:
    store.reset(message.from_user.id)
    await message.answer(WELCOME)


@router.message(Command("reset"))
async def cmd_reset(message: Message, store: SessionStore, state: FSMContext) -> None:
    store.reset(message.from_user.id)
    await state.clear()
    await message.answer("♻️ Cleared. Send me a PDF or images to begin.")


# --------------------------------------------------------------------------- #
# Uploads
# --------------------------------------------------------------------------- #
@router.message(F.document)
async def on_document(
    message: Message, bot: Bot, store: SessionStore, settings: Settings
) -> None:
    doc = message.document
    name = (doc.file_name or "file").lower()
    is_pdf = (doc.mime_type == "application/pdf") or name.endswith(".pdf")
    is_image = (doc.mime_type or "").startswith("image/") or name.endswith(
        (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tiff", ".webp")
    )
    if not (is_pdf or is_image):
        await message.answer("Please send a PDF or an image file.")
        return
    if doc.file_size and doc.file_size > settings.max_file_size_mb * 1024 * 1024:
        await message.answer(
            f"⚠️ That file is larger than the {settings.max_file_size_mb} MB limit."
        )
        return

    session = store.get(message.from_user.id)
    idx = len(session.pdfs) + len(session.images) + 1
    ext = "pdf" if is_pdf else Path(name).suffix.lstrip(".") or "img"
    dest = session.dir / f"upload_{idx}.{ext}"
    await bot.download(doc, destination=dest)
    session.touch()

    if is_pdf:
        session.pdfs.append(dest)
        session.current_pdf = dest
        await message.answer(
            f"✅ Got <b>{doc.file_name or 'your PDF'}</b>. Choose an operation:",
            reply_markup=keyboards.main_menu(len(session.pdfs)),
        )
    else:
        session.images.append(dest)
        await message.answer(
            f"🖼 Image added ({len(session.images)} total). Send more, or:",
            reply_markup=keyboards.images_menu(len(session.images)),
        )


@router.message(F.photo)
async def on_photo(message: Message, bot: Bot, store: SessionStore) -> None:
    session = store.get(message.from_user.id)
    idx = len(session.pdfs) + len(session.images) + 1
    dest = session.dir / f"photo_{idx}.jpg"
    await bot.download(message.photo[-1], destination=dest)
    session.images.append(dest)
    session.touch()
    await message.answer(
        f"🖼 Image added ({len(session.images)} total). Send more, or:",
        reply_markup=keyboards.images_menu(len(session.images)),
    )


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
async def _deliver(message: Message, produce: Callable[[], Path], caption: str) -> None:
    """Run a blocking pdfop off-thread, send the result, surface PdfErrors."""
    status = await message.answer("⏳ Processing…")
    try:
        out = await asyncio.to_thread(produce)
    except pdfops.PdfError as e:
        await status.edit_text(f"⚠️ {e}")
        return
    except Exception:  # noqa: BLE001
        logger.exception("operation failed")
        await status.edit_text("❌ Something went wrong processing that file.")
        return
    await status.delete()
    await message.answer_document(
        FSInputFile(out, filename=out.name), caption=caption
    )


def _current(store: SessionStore, user_id: int) -> Path | None:
    pdf = store.get(user_id).current_pdf
    return pdf if pdf and pdf.exists() else None


async def _need_pdf(cb: CallbackQuery) -> None:
    await cb.message.answer("Send me a PDF first.")
    await cb.answer()


# --------------------------------------------------------------------------- #
# Menu callbacks
# --------------------------------------------------------------------------- #
@router.callback_query(F.data == "op:reset")
async def cb_reset(cb: CallbackQuery, store: SessionStore, state: FSMContext) -> None:
    store.reset(cb.from_user.id)
    await state.clear()
    await cb.message.answer("♻️ Cleared. Send me a PDF or images to begin.")
    await cb.answer()


@router.callback_query(F.data == "op:back")
async def cb_back(cb: CallbackQuery, store: SessionStore) -> None:
    count = len(store.get(cb.from_user.id).pdfs)
    await cb.message.edit_reply_markup(reply_markup=keyboards.main_menu(count))
    await cb.answer()


@router.callback_query(F.data == "op:merge")
async def cb_merge(cb: CallbackQuery, store: SessionStore) -> None:
    session = store.get(cb.from_user.id)
    if len(session.pdfs) < 2:
        await cb.answer("Send at least two PDFs.", show_alert=True)
        return
    pdfs = list(session.pdfs)
    out = session.dir / "merged.pdf"
    await cb.answer()
    await _deliver(cb.message, lambda: pdfops.merge(pdfs, out), "🔗 Merged PDF")


@router.callback_query(F.data == "op:info")
async def cb_info(cb: CallbackQuery, store: SessionStore) -> None:
    pdf = _current(store, cb.from_user.id)
    if not pdf:
        return await _need_pdf(cb)
    m = pdfops.metadata(pdf)
    lines = [
        "<b>ℹ️ Document info</b>",
        f"Pages: {m.get('pages')}",
        f"Encrypted: {'yes' if m.get('encrypted') else 'no'}",
        f"Version: {m.get('version')}",
    ]
    for key in ("title", "author", "creationDate", "modDate", "producer"):
        if m.get(key):
            lines.append(f"{key}: {m[key]}")
    await cb.message.answer("\n".join(lines))
    await cb.answer()


@router.callback_query(F.data == "op:img2pdf")
async def cb_img2pdf(cb: CallbackQuery, store: SessionStore) -> None:
    session = store.get(cb.from_user.id)
    if not session.images:
        await cb.answer("Send some images first.", show_alert=True)
        return
    imgs = list(session.images)
    out = session.dir / "images.pdf"
    await cb.answer()
    await _deliver(cb.message, lambda: pdfops.images_to_pdf(imgs, out), "🖼 Images → PDF")


# --- sub-menu openers ------------------------------------------------------ #
@router.callback_query(F.data == "op:compress")
async def cb_compress_menu(cb: CallbackQuery, store: SessionStore) -> None:
    if not _current(store, cb.from_user.id):
        return await _need_pdf(cb)
    await cb.message.edit_reply_markup(reply_markup=keyboards.compress_menu())
    await cb.answer()


@router.callback_query(F.data == "op:rotate")
async def cb_rotate_menu(cb: CallbackQuery, store: SessionStore) -> None:
    if not _current(store, cb.from_user.id):
        return await _need_pdf(cb)
    await cb.message.edit_reply_markup(reply_markup=keyboards.rotate_menu())
    await cb.answer()


@router.callback_query(F.data == "op:toimg")
async def cb_toimg_menu(cb: CallbackQuery, store: SessionStore) -> None:
    if not _current(store, cb.from_user.id):
        return await _need_pdf(cb)
    await cb.message.edit_reply_markup(reply_markup=keyboards.toimg_menu())
    await cb.answer()


@router.callback_query(F.data == "op:pnum")
async def cb_pnum_menu(cb: CallbackQuery, store: SessionStore) -> None:
    if not _current(store, cb.from_user.id):
        return await _need_pdf(cb)
    await cb.message.edit_reply_markup(reply_markup=keyboards.pnum_menu())
    await cb.answer()


# --- sub-menu actions ------------------------------------------------------ #
@router.callback_query(F.data.startswith("rotate:"))
async def cb_rotate(cb: CallbackQuery, store: SessionStore) -> None:
    pdf = _current(store, cb.from_user.id)
    if not pdf:
        return await _need_pdf(cb)
    angle = int(cb.data.split(":")[1])
    out = pdf.parent / "rotated.pdf"
    await cb.answer()
    await _deliver(cb.message, lambda: pdfops.rotate(pdf, angle, out), f"🔄 Rotated {angle}°")


@router.callback_query(F.data.startswith("compress:"))
async def cb_compress(cb: CallbackQuery, store: SessionStore) -> None:
    pdf = _current(store, cb.from_user.id)
    if not pdf:
        return await _need_pdf(cb)
    level = cb.data.split(":")[1]
    out = pdf.parent / "compressed.pdf"
    await cb.answer()
    await _deliver(cb.message, lambda: pdfops.compress(pdf, level, out), f"🗜 Compressed ({level})")


@router.callback_query(F.data.startswith("toimg:"))
async def cb_toimg(cb: CallbackQuery, store: SessionStore) -> None:
    pdf = _current(store, cb.from_user.id)
    if not pdf:
        return await _need_pdf(cb)
    fmt = cb.data.split(":")[1]
    out_dir = pdf.parent
    await cb.answer()
    await _deliver(cb.message, lambda: pdfops.pdf_to_images(pdf, fmt, out_dir), f"🖼 Pages as {fmt.upper()}")


@router.callback_query(F.data.startswith("pnum:"))
async def cb_pnum(cb: CallbackQuery, store: SessionStore) -> None:
    pdf = _current(store, cb.from_user.id)
    if not pdf:
        return await _need_pdf(cb)
    pos = cb.data.split(":")[1]
    out = pdf.parent / "numbered.pdf"
    await cb.answer()
    await _deliver(cb.message, lambda: pdfops.page_numbers(pdf, pos, out), "🔢 Page numbers added")


# --- ops that need typed input --------------------------------------------- #
_PROMPTS: dict[str, tuple] = {
    "op:split": (Flow.split, "Send page ranges to split, e.g. <code>1-3,4-8</code> — or <code>each</code> to split every page."),
    "op:extract": (Flow.extract, "Send pages to extract, e.g. <code>1,3,5-7</code>."),
    "op:delete": (Flow.delete, "Send pages to delete, e.g. <code>2,4-6</code>."),
    "op:watermark": (Flow.watermark, "Send the watermark text, e.g. <code>CONFIDENTIAL</code>."),
    "op:protect": (Flow.protect, "Send a password to encrypt the PDF."),
    "op:unlock": (Flow.unlock, "Send the current password to unlock the PDF."),
}


@router.callback_query(F.data.in_(_PROMPTS.keys()))
async def cb_prompt(cb: CallbackQuery, store: SessionStore, state: FSMContext) -> None:
    pdf = _current(store, cb.from_user.id)
    if not pdf:
        return await _need_pdf(cb)
    flow, prompt = _PROMPTS[cb.data]
    await state.set_state(flow)
    await state.update_data(pdf=str(pdf))
    await cb.message.answer(prompt)
    await cb.answer()


async def _run_input(
    message: Message, state: FSMContext, make: Callable[[Path, str, Path], Path],
    out_name: str, caption: str, hide: bool = False,
) -> None:
    data = await state.get_data()
    await state.clear()
    pdf = Path(data.get("pdf", ""))
    if not pdf.exists():
        await message.answer("That PDF expired — please resend it.")
        return
    value = (message.text or "").strip()
    if not value:
        await message.answer("Empty input — cancelled.")
        return
    if hide:
        try:
            await message.delete()
        except Exception:  # noqa: BLE001
            pass
    out = pdf.parent / out_name
    await _deliver(message, lambda: make(pdf, value, out), caption)


@router.message(Flow.split)
async def in_split(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    pdf = Path(data.get("pdf", ""))
    if not pdf.exists():
        await message.answer("That PDF expired — please resend it.")
        return
    spec = (message.text or "").strip()
    if not spec:
        await message.answer("Empty input — cancelled.")
        return
    await _deliver(message, lambda: pdfops.split_ranges(pdf, spec, pdf.parent), "✂️ Split result")


@router.message(Flow.extract)
async def in_extract(message: Message, state: FSMContext) -> None:
    await _run_input(message, state, pdfops.extract, "extracted.pdf", "📄 Extracted pages")


@router.message(Flow.delete)
async def in_delete(message: Message, state: FSMContext) -> None:
    await _run_input(message, state, pdfops.delete_pages, "deleted.pdf", "🗑 Pages deleted")


@router.message(Flow.watermark)
async def in_watermark(message: Message, state: FSMContext) -> None:
    await _run_input(message, state, pdfops.watermark, "watermarked.pdf", "💧 Watermarked")


@router.message(Flow.protect)
async def in_protect(message: Message, state: FSMContext) -> None:
    await _run_input(message, state, pdfops.protect, "protected.pdf", "🔒 Protected", hide=True)


@router.message(Flow.unlock)
async def in_unlock(message: Message, state: FSMContext) -> None:
    await _run_input(message, state, pdfops.unlock, "unlocked.pdf", "🔓 Unlocked", hide=True)


# --------------------------------------------------------------------------- #
@router.message()
async def fallback(message: Message) -> None:
    await message.answer("Send me a PDF or images to get started. /help for more.")
