# OnCue – OMR-server + PWA (KOCH Engineering, Henrik J. Koch, Denmark)
# Bygger på både arm64 (Raspberry Pi 5) og amd64.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 libgomp1 tesseract-ocr tesseract-ocr-dan tesseract-ocr-eng \
 && rm -rf /var/lib/apt/lists/*

RUN pip install "homr[cpu]==0.7.1" "fastapi>=0.110" "uvicorn[standard]>=0.29" python-multipart pypdfium2 Pillow
# Hent OMR-modellerne ind i imaget, så containeren ikke skal hente dem ved første kørsel
RUN homr --init

WORKDIR /app
COPY app/ /app/
# Build-info (sat af GitHub Actions) – vises nederst i appen og på forsiden
ARG GIT_SHA=dev
ARG BUILD_NUM=0
ARG BUILD_DATE=
ENV ONCUE_SHA=$GIT_SHA ONCUE_BUILD=$BUILD_NUM ONCUE_BUILD_DATE=$BUILD_DATE
# the app knows which version its own code is, so it can tell when the page needs a reload
RUN sed -i "s/__ONCUE_SHA__/$GIT_SHA/" /app/static/app.html
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/manifest.webmanifest')" || exit 1
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
