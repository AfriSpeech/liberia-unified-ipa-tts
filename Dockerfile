FROM python:3.10-slim

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    ffmpeg \
    libsndfile1 \
    espeak-ng \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY pyproject.toml requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV LIBERIA_TTS_MODEL_REPO=AfriSpeech/liberia-unified-ipa-tts
ENV LIBERIA_TTS_MODEL_DIR=/app/model_cache
ENV HF_TOKEN=""

RUN mkdir -p /app/model_cache

EXPOSE 8000

CMD ["uvicorn", "deploy.app:app", "--host", "0.0.0.0", "--port", "8000"]