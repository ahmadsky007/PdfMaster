"""PDF operations powered by PyMuPDF (fitz).

Every function takes input path(s) and an output path/dir and returns the
path(s) it produced. They are pure filesystem transforms with no Telegram
knowledge, which keeps them trivially testable in isolation.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import fitz


class PdfError(Exception):
    """Raised for user-facing PDF problems (bad password, bad range, ...)."""


# --------------------------------------------------------------------------- #
# Page-range parsing
# --------------------------------------------------------------------------- #
def parse_ranges(spec: str, page_count: int) -> list[int]:
    """Parse a human range spec like ``1-3,5,8-10`` into 0-based page indices.

    Pages are 1-based in the spec, deduplicated, and returned in ascending
    order. Raises :class:`PdfError` on anything malformed or out of bounds.
    """
    pages: set[int] = set()
    spec = spec.strip().replace(" ", "")
    if not spec:
        raise PdfError("No pages given.")
    for part in spec.split(","):
        if not part:
            continue
        if "-" in part:
            a, _, b = part.partition("-")
            if not a.isdigit() or not b.isdigit():
                raise PdfError(f"Invalid range: {part!r}")
            start, end = int(a), int(b)
            if start > end:
                start, end = end, start
            for p in range(start, end + 1):
                pages.add(p)
        else:
            if not part.isdigit():
                raise PdfError(f"Invalid page: {part!r}")
            pages.add(int(part))
    if not pages:
        raise PdfError("No pages given.")
    lo, hi = min(pages), max(pages)
    if lo < 1 or hi > page_count:
        raise PdfError(f"Pages must be between 1 and {page_count}.")
    return sorted(p - 1 for p in pages)


def _open(path: Path, password: str | None = None) -> fitz.Document:
    doc = fitz.open(path)
    if doc.needs_pass:
        if password is None:
            doc.close()
            raise PdfError("This PDF is password protected.")
        if not doc.authenticate(password):
            doc.close()
            raise PdfError("Wrong password.")
    return doc


# --------------------------------------------------------------------------- #
# Info
# --------------------------------------------------------------------------- #
def metadata(path: Path) -> dict:
    doc = fitz.open(path)
    info = dict(doc.metadata or {})
    info["pages"] = doc.page_count
    info["encrypted"] = bool(doc.needs_pass)
    info["version"] = info.get("format", "PDF")
    doc.close()
    return info


# --------------------------------------------------------------------------- #
# Structure ops
# --------------------------------------------------------------------------- #
def merge(paths: list[Path], out: Path) -> Path:
    doc = fitz.open()
    try:
        for p in paths:
            src = _open(p)
            doc.insert_pdf(src)
            src.close()
        doc.save(out, garbage=4, deflate=True)
    finally:
        doc.close()
    return out


def extract(path: Path, spec: str, out: Path, password: str | None = None) -> Path:
    doc = _open(path, password)
    try:
        pages = parse_ranges(spec, doc.page_count)
        doc.select(pages)
        doc.save(out, garbage=4, deflate=True)
    finally:
        doc.close()
    return out


def delete_pages(path: Path, spec: str, out: Path, password: str | None = None) -> Path:
    doc = _open(path, password)
    try:
        drop = set(parse_ranges(spec, doc.page_count))
        keep = [i for i in range(doc.page_count) if i not in drop]
        if not keep:
            raise PdfError("That would delete every page.")
        doc.select(keep)
        doc.save(out, garbage=4, deflate=True)
    finally:
        doc.close()
    return out


def split_ranges(path: Path, spec: str, outdir: Path) -> Path:
    """Split into one PDF per comma-separated group; returns a zip of them.

    ``spec`` of ``each`` produces one file per page.
    """
    doc = _open(path)
    try:
        outputs: list[Path] = []
        if spec.strip().lower() == "each":
            groups = [[i] for i in range(doc.page_count)]
            labels = [str(i + 1) for i in range(doc.page_count)]
        else:
            groups, labels = [], []
            for part in spec.replace(" ", "").split(","):
                if not part:
                    continue
                idx = parse_ranges(part, doc.page_count)
                groups.append(idx)
                labels.append(part)
        if not groups:
            raise PdfError("Nothing to split.")
        for grp, label in zip(groups, labels):
            piece = fitz.open()
            piece.insert_pdf(doc, from_page=grp[0], to_page=grp[-1])
            fp = outdir / f"pages_{label.replace('-', '_')}.pdf"
            piece.save(fp, garbage=4, deflate=True)
            piece.close()
            outputs.append(fp)
    finally:
        doc.close()
    return _zip(outputs, outdir / "split.zip")


def rotate(path: Path, angle: int, out: Path, password: str | None = None) -> Path:
    doc = _open(path, password)
    try:
        for page in doc:
            page.set_rotation((page.rotation + angle) % 360)
        doc.save(out, garbage=4, deflate=True)
    finally:
        doc.close()
    return out


# --------------------------------------------------------------------------- #
# Enhancement ops
# --------------------------------------------------------------------------- #
_PNUM_POS = {
    "bc": ("bottom", "center"),
    "br": ("bottom", "right"),
    "tr": ("top", "right"),
}


def page_numbers(path: Path, position: str, out: Path) -> Path:
    vpos, hpos = _PNUM_POS.get(position, _PNUM_POS["bc"])
    doc = _open(path)
    try:
        total = doc.page_count
        for i, page in enumerate(doc):
            r = page.rect
            text = f"{i + 1} / {total}"
            y = r.height - 24 if vpos == "bottom" else 30
            if hpos == "center":
                x = r.width / 2 - len(text) * 3
            elif hpos == "right":
                x = r.width - 70
            else:
                x = 40
            page.insert_text((x, y), text, fontsize=11, color=(0.2, 0.2, 0.2))
        doc.save(out, garbage=4, deflate=True)
    finally:
        doc.close()
    return out


def watermark(path: Path, text: str, out: Path) -> Path:
    doc = _open(path)
    try:
        for page in doc:
            r = page.rect
            pivot = fitz.Point(r.width / 2, r.height / 2)
            mat = fitz.Matrix(1, 0, 0, 1, 0, 0).prerotate(45)
            page.insert_text(
                (pivot.x - len(text) * 9, pivot.y),
                text,
                fontsize=48,
                color=(0.6, 0.6, 0.6),
                fill_opacity=0.28,
                morph=(pivot, mat),
            )
        doc.save(out, garbage=4, deflate=True)
    finally:
        doc.close()
    return out


# --------------------------------------------------------------------------- #
# Security ops
# --------------------------------------------------------------------------- #
def protect(path: Path, password: str, out: Path) -> Path:
    doc = fitz.open(path)
    try:
        perm = int(
            fitz.PDF_PERM_ACCESSIBILITY
            | fitz.PDF_PERM_PRINT
            | fitz.PDF_PERM_COPY
        )
        doc.save(
            out,
            encryption=fitz.PDF_ENCRYPT_AES_256,
            owner_pw=password,
            user_pw=password,
            permissions=perm,
            garbage=4,
            deflate=True,
        )
    finally:
        doc.close()
    return out


def unlock(path: Path, password: str, out: Path) -> Path:
    doc = _open(path, password)
    try:
        doc.save(out, encryption=fitz.PDF_ENCRYPT_NONE, garbage=4, deflate=True)
    finally:
        doc.close()
    return out


# --------------------------------------------------------------------------- #
# Compression
# --------------------------------------------------------------------------- #
def compress(path: Path, level: str, out: Path) -> Path:
    if level == "high":
        return _compress_rasterize(path, out, dpi=100, quality=55)
    if level == "medium":
        return _compress_rasterize(path, out, dpi=144, quality=75)
    # low: lossless structural cleanup only
    doc = _open(path)
    try:
        doc.save(
            out,
            garbage=4,
            deflate=True,
            deflate_images=True,
            deflate_fonts=True,
            clean=True,
        )
    finally:
        doc.close()
    return out


def _compress_rasterize(path: Path, out: Path, dpi: int, quality: int) -> Path:
    src = _open(path)
    dst = fitz.open()
    try:
        zoom = dpi / 72
        for page in src:
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
            jpg = pix.tobytes("jpeg", jpg_quality=quality)
            newpage = dst.new_page(width=page.rect.width, height=page.rect.height)
            newpage.insert_image(page.rect, stream=jpg)
        dst.save(out, garbage=4, deflate=True)
    finally:
        src.close()
        dst.close()
    return out


# --------------------------------------------------------------------------- #
# Conversion
# --------------------------------------------------------------------------- #
def pdf_to_images(path: Path, fmt: str, outdir: Path, dpi: int = 150) -> Path:
    fmt = "jpg" if fmt.lower() in ("jpg", "jpeg") else "png"
    doc = _open(path)
    try:
        files: list[Path] = []
        for i, page in enumerate(doc):
            pix = page.get_pixmap(dpi=dpi, alpha=(fmt == "png"))
            fp = outdir / f"page_{i + 1}.{fmt}"
            pix.save(fp)
            files.append(fp)
    finally:
        doc.close()
    return _zip(files, outdir / f"images_{fmt}.zip")


def images_to_pdf(paths: list[Path], out: Path) -> Path:
    doc = fitz.open()
    try:
        for p in paths:
            img = fitz.open(p)
            pdfbytes = img.convert_to_pdf()
            img.close()
            imgpdf = fitz.open("pdf", pdfbytes)
            doc.insert_pdf(imgpdf)
            imgpdf.close()
        if doc.page_count == 0:
            raise PdfError("No valid images to convert.")
        doc.save(out, garbage=4, deflate=True)
    finally:
        doc.close()
    return out


# --------------------------------------------------------------------------- #
def _zip(files: list[Path], out: Path) -> Path:
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            zf.write(f, f.name)
    return out
