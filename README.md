# 📄 PDFMaster

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![aiogram](https://img.shields.io/badge/aiogram-3.x-2CA5E0?logo=telegram&logoColor=white)
![PyMuPDF](https://img.shields.io/badge/PDF%20engine-PyMuPDF-EA4C1E)
![Cloud Run](https://img.shields.io/badge/Deploy-Google%20Cloud%20Run-4285F4?logo=googlecloud&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-3DA639.svg)
![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)

iLovePDF, brought straight into Telegram. Send a PDF, tap an operation, get the
result back in seconds — no websites, no uploads to third parties, no ads.

> **Try it:** [@ilovepdfmaster_bot](https://t.me/ilovepdfmaster_bot)

## Features

Send a **PDF** and pick from an inline menu:

| Tool | What it does |
|------|--------------|
| ✂️ **Split** | One PDF per page range (`1-3,4-8`) or `each` page, returned as a zip |
| 🔗 **Merge** | Combine several PDFs (send 2+ and the button appears) |
| 🗜 **Compress** | Low (lossless cleanup), Medium, High (rasterized) |
| 🔄 **Rotate** | 90° / 180° / 270° for every page |
| 📄 **Extract** | Keep only chosen pages |
| 🗑 **Delete pages** | Drop chosen pages |
| 🔢 **Page numbers** | Bottom-center / bottom-right / top-right |
| 💧 **Watermark** | Diagonal text watermark (e.g. `CONFIDENTIAL`) |
| 🔒 **Protect** | AES-256 password encryption |
| 🔓 **Unlock** | Remove a password you know |
| 🖼 **To images** | Every page as PNG or JPG, zipped |
| ℹ️ **Info** | Page count, encryption, version, metadata |

Send **images** (or photos) and tap **Make PDF** to combine them into one document.

## Stack

- **aiogram 3** — async Telegram Bot API
- **PyMuPDF (fitz)** — all PDF/image processing
- No database, no queue: one process, per-user temp files reaped by TTL

## Run

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # then put your @BotFather token in BOT_TOKEN
python -m app.main
```

### Config (`.env`)

| Variable | Default | Notes |
|----------|---------|-------|
| `BOT_TOKEN` | — | Required, from [@BotFather](https://t.me/BotFather) |
| `TELEGRAM_API_URL` | — | Optional local Bot API server to lift the 20 MB limit |
| `DATA_DIR` | `/tmp/pdfmaster` | Per-user working files |
| `MAX_FILE_SIZE_MB` | `20` | Upload cap (Telegram's own limit without a local API server) |
| `SESSION_TTL_SECONDS` | `3600` | Idle files are deleted after this |

## Tests

```bash
python scripts/smoke_pdfops.py   # exercises every PDF operation end-to-end
```

## Notes

- Telegram bots can download files up to **20 MB** through the standard Bot API.
  Run a [local Bot API server](https://github.com/tdlib/telegram-bot-api) and set
  `TELEGRAM_API_URL` to handle larger documents.
- **OCR is not included** in this version. It requires the Tesseract/OCRmyPDF
  system binaries; it can be added later behind a feature flag.
- PyMuPDF is AGPL-3.0 — keep that in mind if you distribute a hosted version.
