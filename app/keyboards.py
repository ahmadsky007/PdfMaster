from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def _rows(rows: list[list[tuple[str, str]]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t, callback_data=d) for t, d in row]
            for row in rows
        ]
    )


def main_menu(pdf_count: int) -> InlineKeyboardMarkup:
    rows: list[list[tuple[str, str]]] = [
        [("✂️ Split", "op:split"), ("🗜 Compress", "op:compress")],
        [("🔄 Rotate", "op:rotate"), ("📄 Extract", "op:extract")],
        [("🗑 Delete pages", "op:delete"), ("🔢 Page numbers", "op:pnum")],
        [("💧 Watermark", "op:watermark"), ("🖼 To images", "op:toimg")],
        [("🔒 Protect", "op:protect"), ("🔓 Unlock", "op:unlock")],
        [("ℹ️ Info", "op:info")],
    ]
    if pdf_count >= 2:
        rows.insert(0, [(f"🔗 Merge {pdf_count} PDFs", "op:merge")])
    rows.append([("♻️ Start over", "op:reset")])
    return _rows(rows)


def images_menu(count: int) -> InlineKeyboardMarkup:
    return _rows(
        [
            [(f"🖼 Make PDF from {count} image(s)", "op:img2pdf")],
            [("♻️ Start over", "op:reset")],
        ]
    )


def rotate_menu() -> InlineKeyboardMarkup:
    return _rows(
        [
            [("↻ 90°", "rotate:90"), ("180°", "rotate:180"), ("↺ 270°", "rotate:270")],
            [("« Back", "op:back")],
        ]
    )


def compress_menu() -> InlineKeyboardMarkup:
    return _rows(
        [
            [("Low (lossless)", "compress:low")],
            [("Medium", "compress:medium"), ("High", "compress:high")],
            [("« Back", "op:back")],
        ]
    )


def toimg_menu() -> InlineKeyboardMarkup:
    return _rows(
        [
            [("PNG", "toimg:png"), ("JPG", "toimg:jpg")],
            [("« Back", "op:back")],
        ]
    )


def pnum_menu() -> InlineKeyboardMarkup:
    return _rows(
        [
            [("Bottom center", "pnum:bc"), ("Bottom right", "pnum:br")],
            [("Top right", "pnum:tr")],
            [("« Back", "op:back")],
        ]
    )
