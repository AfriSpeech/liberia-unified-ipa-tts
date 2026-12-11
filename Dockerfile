FROM python:3.10-slim

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    ffmpeg \
    libsndfile1 \
    espeak-ng \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV LIBERIA_TTS_MODEL_REPO=michsethowusu/liberia-unified-ipa-tts
ENV LIBERIA_TTS_MODEL_DIR=/app/model_cache

RUN mkdir -p /app/model_cache

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=180s --retries=3 \
    CMD curl -fsS http://localhost:8000/health || exit 1

CMD ["uvicorn", "deploy.app:app", "--host", "0.0.0.0", "--port", "8000"]
