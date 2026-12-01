# OnCue – OMR-server + PWA (KOCH Engineering, Henrik J. Koch, Denmark)
# Bygger på både arm64 (Raspberry Pi 5) og amd64.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 libgomp1 \
 && rm -rf /var/lib/apt/lists/*

RUN pip install "homr[cpu]==0.7.1" "fastapi>=0.110" "uvicorn[standard]>=0.29" python-multipart pypdfium2 Pillow
# Hent OMR-modellerne ind i imaget, så containeren ikke skal hente dem ved første kørsel
RUN homr --init

WORKDIR /app
COPY app/ /app/
EXPOSE 8000
HEALTHCHECK --interval=60s --timeout=5s --start-period=30s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/manifest.webmanifest')" || exit 1
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
