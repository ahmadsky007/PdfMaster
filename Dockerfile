FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

ENV DATA_DIR=/tmp/pdfmaster \
    PYTHONUNBUFFERED=1

# On Cloud Run, PORT is injected and a health server binds to it.
# On a VM (no PORT), the bot just long-polls.
CMD ["python", "-m", "app.main"]
