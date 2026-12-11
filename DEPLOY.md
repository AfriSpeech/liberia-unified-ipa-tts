# Deployment Guide

This repository deploys one FastAPI inference service for Kpelle and Liberian English:

| Language | Model tag | Frontend | Voices |
|---|---|---|---|
| Kpelle | `<lang:kpelle>` | `mixed` | `kp_1` |
| Liberian English | `<lang:liberian_english>` or `<lang:kolokwa>` | `transcript` | `le_1`, `le_2` |

`liberian_english` exposes two voices: `le_1` uses the internal `<lang:kolokwa>` tag for the Kolokwa-accent sample, and `le_2` uses `<lang:liberian_english>`. There is no separate public `kolokwa` language. A custom mono WAV can be supplied via `voice_wav_base64` for cloning.

Loma is intentionally not exposed by the deployment service.

## Prerequisites

- The model repository `michsethowusu/liberia-unified-ipa-tts` is public.
- Either a Modal account, or Docker with Docker Compose.
- No Hugging Face token is required for deployment.

## Option A: Modal

Install and authenticate the Modal client:

```bash
pip install modal
modal setup
```

Deploy:

```bash
modal deploy deploy/modal_app.py
```

If you use a non-default Modal profile:

```bash
MODAL_PROFILE=your-profile modal deploy deploy/modal_app.py
```

Modal prints the deployment URL. Test it:

```bash
curl https://YOUR-MODAL-URL/health
```

Optional tuning:

```bash
LIBERIA_TTS_MIN_CONTAINERS=0 LIBERIA_TTS_MAX_CONTAINERS=2 \
  modal deploy deploy/modal_app.py
```

Stop the app when idle:

```bash
modal app stop liberia-unified-ipa-tts-api
```

The Modal app stores model files in `liberia-unified-ipa-tts-model-vol` and feedback in `liberia-unified-ipa-tts-feedback-vol`.

## Option B: Docker

Build and run with Compose:

```bash
docker compose up --build
```

Or with plain Docker:

```bash
docker build -t liberia-tts .

docker run -d \
  --name liberia-tts \
  -p 8000:8000 \
  -v "$(pwd)/model_cache:/app/model_cache" \
  liberia-tts
```

The API is available at `http://localhost:8000`.

First startup downloads the model into the mounted cache. Startup can take several minutes. The container health check allows 180 seconds before it starts failing.

### Run without Docker

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export LIBERIA_TTS_MODEL_REPO=michsethowusu/liberia-unified-ipa-tts
export LIBERIA_TTS_MODEL_DIR=./model_cache

uvicorn deploy.app:app --host 0.0.0.0 --port 8000
```

## API

### `GET /health`

```bash
curl http://localhost:8000/health
```

```json
{
  "status": "ok",
  "model": "michsethowusu/liberia-unified-ipa-tts",
  "sample_rate": 24000,
  "voices": 3,
  "languages": ["kpelle", "liberian_english"],
  "device": "cpu",
  "validation": {"min_words": 2, "max_chars": 500}
}
```

### `GET /v1/voices`

Returns the three public voices: `kp_1`, `le_1`, and `le_2`. Loma voices and tags are not exposed.

### `POST /v1/tts`

```bash
curl -X POST http://localhost:8000/v1/tts \
  -H 'Content-Type: application/json' \
  -d '{
    "text": "The teacher told us to bring our books tomorrow.",
    "lang": "liberian_english",
    "voice_id": "le_2",
    "seed": 2026
  }' \
  --output speech.wav
```

Request fields:

| Field | Required | Notes |
|---|---|---|
| `text` | yes | At least two words, at most 500 characters |
| `lang` | no | Defaults to `liberian_english` |
| `voice_id` | no | Defaults to the language default |
| `voice_wav_base64` | no | Optional base64 mono WAV, 1–15 seconds |
| `seed` | no | Optional integer seed |

### `POST /v1/feedback`

Stores feedback as JSONL at `LIBERIA_TTS_FEEDBACK_PATH`.

## Validation rules

Requests are rejected with HTTP 400 when:

- Text is empty.
- Text contains fewer than two words.
- Text exceeds 500 characters.
- The language is not `kpelle` or `liberian_english`; `kolokwa` and `loma` are rejected.
- The voice does not belong to the selected language.
- A custom voice is not a readable WAV, is not mono, or is outside 1–15 seconds.

Single-word synthesis is blocked because the model is unpredictable on very short inputs.

## Model cache

The service downloads these files from Hugging Face:

- `config.yaml`
- `model.safetensors`
- `tokenizer.json`
- `voice_prompts/*`

Set `LIBERIA_TTS_MODEL_DIR` to a persistent path. The Docker Compose file mounts `./model_cache` by default.

## Troubleshooting

- **401 or 403 from Hugging Face:** the model is public; check the repository ID or whether access has been restricted.
- **Build fails on `pyproject.toml`:** this was an old Dockerfile bug; the current Dockerfile installs only `requirements.txt`.
- **Container is unhealthy during first start:** the first model download can exceed the normal start period; check `docker logs liberia-tts`.
- **Loma or Kolokwa is rejected:** this is intentional. The deployment API supports Kpelle and Liberian English only; the Kolokwa accent is available as the `le_1` voice under Liberian English.
