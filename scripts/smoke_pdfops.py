"""Standalone smoke test for pdfops — no Telegram involved."""

import sys
from pathlib import Path

import fitz

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import pdfops  # noqa: E402

WORK = Path("/private/tmp/claude-501/-Users-ahmadjon/1a7c0956-6199-4c77-9c7e-651a7b579d5a/scratchpad/pdftest")
WORK.mkdir(parents=True, exist_ok=True)


def make_pdf(path: Path, pages: int, tag: str) -> Path:
    doc = fitz.open()
    for i in range(pages):
        page = doc.new_page()
        page.insert_text((72, 100), f"{tag} - page {i + 1}", fontsize=24)
    doc.save(path)
    doc.close()
    return path


def size(p: Path) -> str:
    return f"{p.stat().st_size / 1024:.1f} KB"


def main() -> None:
    a = make_pdf(WORK / "a.pdf", 3, "DOC-A")
    b = make_pdf(WORK / "b.pdf", 2, "DOC-B")
    ok = []

    def check(name, path):
        exists = Path(path).exists() and Path(path).stat().st_size > 0
        ok.append((name, exists))
        print(f"  {'OK ' if exists else 'FAIL'} {name:16} -> {Path(path).name} ({size(Path(path))})")

    print("parse_ranges:", pdfops.parse_ranges("1-3,5,8-10", 10))

    check("merge", pdfops.merge([a, b], WORK / "merged.pdf"))
    check("extract", pdfops.extract(a, "1,3", WORK / "extracted.pdf"))
    check("delete", pdfops.delete_pages(a, "2", WORK / "deleted.pdf"))
    check("split_ranges", pdfops.split_ranges(a, "1,2-3", WORK / "" or WORK))
    check("split_each", pdfops.split_ranges(a, "each", WORK))
    check("rotate", pdfops.rotate(a, 90, WORK / "rotated.pdf"))
    check("page_numbers", pdfops.page_numbers(a, "br", WORK / "numbered.pdf"))
    check("watermark", pdfops.watermark(a, "CONFIDENTIAL", WORK / "watermarked.pdf"))
    check("protect", pdfops.protect(a, "secret123", WORK / "protected.pdf"))
    check("unlock", pdfops.unlock(WORK / "protected.pdf", "secret123", WORK / "unlocked.pdf"))
    check("compress_low", pdfops.compress(a, "low", WORK / "c_low.pdf"))
    check("compress_med", pdfops.compress(a, "medium", WORK / "c_med.pdf"))
    check("compress_high", pdfops.compress(a, "high", WORK / "c_high.pdf"))
    check("pdf_to_png", pdfops.pdf_to_images(a, "png", WORK, dpi=100))
    check("pdf_to_jpg", pdfops.pdf_to_images(a, "jpg", WORK, dpi=100))

    # images -> pdf using the pngs we just made
    pngs = sorted(WORK.glob("page_*.png"))
    check("images_to_pdf", pdfops.images_to_pdf(pngs, WORK / "from_images.pdf"))

    meta = pdfops.metadata(WORK / "protected.pdf")
    print("metadata(protected):", {k: meta[k] for k in ("pages", "encrypted", "version")})

    # error paths
    for label, fn in [
        ("bad range", lambda: pdfops.parse_ranges("99", 3)),
        ("wrong pw", lambda: pdfops.unlock(WORK / "protected.pdf", "nope", WORK / "x.pdf")),
        ("delete all", lambda: pdfops.delete_pages(a, "1-3", WORK / "x.pdf")),
    ]:
        try:
            fn()
            print(f"  FAIL {label}: expected PdfError")
            ok.append((label, False))
        except pdfops.PdfError as e:
            print(f"  OK  error path '{label}': {e}")
            ok.append((label, True))

    fails = [n for n, good in ok if not good]
    print("\nRESULT:", "ALL PASS" if not fails else f"FAILURES: {fails}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
