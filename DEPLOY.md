# Deployment Guide

This repository deploys one FastAPI inference service for three languages:

| Language | Model tag | Frontend | Voices |
|---|---|---|---|
| Kpelle | `<lang:kpelle>` | `mixed` | `kp_2` default, `kp_1` |
| Kolokwa | `<lang:kolokwa>` | `transcript` | `ko_2` default, `ko_1` |
| Liberian English | `<lang:liberian_english>` | `transcript` | `le_1` default, `le_2` |

Loma is intentionally not exposed by the deployment service.

## Prerequisites

- Access to the private model repository `michsethowusu/liberia-unified-ipa-tts`.
- A Hugging Face token with read access to that repository.
- Either a Modal account, or Docker with Docker Compose.

The model repository is private. If it is made public later, `HF_TOKEN` can be omitted.

## Option A: Modal

Install and authenticate the Modal client:

```bash
pip install modal
modal setup
```

Create the Hugging Face secret used by `deploy/modal_app.py`:

```bash
modal secret create liberia-unified-ipa-tts-hf HF_TOKEN=hf_...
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
export HF_TOKEN=hf_...
docker compose up --build
```

Or with plain Docker:

```bash
docker build -t liberia-tts .

docker run -d \
  --name liberia-tts \
  -p 8000:8000 \
  -e HF_TOKEN=hf_... \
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
export HF_TOKEN=hf_...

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
  "voices": 6,
  "languages": ["kpelle", "kolokwa", "liberian_english"],
  "device": "cpu",
  "validation": {"min_words": 2, "max_chars": 500}
}
```

### `GET /v1/voices`

Returns the six public voices. Loma voices and tags are not exposed.

### `POST /v1/tts`

```bash
curl -X POST http://localhost:8000/v1/tts \
  -H 'Content-Type: application/json' \
  -d '{
    "text": "The teacher told us to bring our books tomorrow.",
    "lang": "liberian_english",
    "voice_id": "le_1",
    "seed": 2026
  }' \
  --output speech.wav
```

Request fields:

| Field | Required | Notes |
|---|---|---|
| `text` | yes | At least two words, at most 500 characters |
| `lang` | no | Defaults to `kolokwa` |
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
- The language is not `kpelle`, `kolokwa`, or `liberian_english`.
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

- **401 or 403 from Hugging Face:** the model is private; set a valid `HF_TOKEN`.
- **Build fails on `pyproject.toml`:** this was an old Dockerfile bug; the current Dockerfile installs only `requirements.txt`.
- **Container is unhealthy during first start:** the first model download can exceed the normal start period; check `docker logs liberia-tts`.
- **Loma is rejected:** this is intentional. The deployment API supports Kpelle, Kolokwa, and Liberian English only.
