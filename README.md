# Liberia Unified TTS

Deployable inference API for a unified Pocket TTS model covering **Kpelle**, **Kolokwa**, and **Liberian English**.

This repository intentionally has no supported CLI. Inference is exposed through the FastAPI service in `deploy/app.py`, which can run on Modal or in Docker.

## Supported languages

| Public language | Model tag | Frontend | Voices |
|---|---|---|---|
| `kpelle` | `<lang:kpelle>` | `mixed` | `kp_2` default, `kp_1` |
| `kolokwa` | `<lang:kolokwa>` | `transcript` | `ko_2` default, `ko_1` |
| `liberian_english` | `<lang:liberian_english>` | `transcript` | `le_1` default, `le_2` |

`mixed` keeps English orthography and converts local-language text through Africa G2P. `transcript` passes raw text to the model.

**Loma is not exposed by the deployment API.** The tokenizer still contains the internal Loma tag, but the public service rejects it.

## Quick start

See [DEPLOY.md](DEPLOY.md) for complete Modal and Docker instructions.

### Modal

```bash
pip install modal
modal setup
modal secret create liberia-unified-ipa-tts-hf HF_TOKEN=hf_...
modal deploy deploy/modal_app.py
```

Use your own Modal profile if needed:

```bash
MODAL_PROFILE=your-profile modal deploy deploy/modal_app.py
```

### Docker

```bash
export HF_TOKEN=hf_...
docker compose up --build
```

The service listens on `http://localhost:8000`.

## API

- `GET /health` returns load status, supported languages, and validation limits.
- `GET /v1/voices` returns the six public voice IDs.
- `POST /v1/tts` returns a WAV file.
- `POST /v1/feedback` records optional feedback.
- `GET /` serves the demo page when `deploy/static` is available.

Example:

```bash
curl -X POST http://localhost:8000/v1/tts \
  -H 'Content-Type: application/json' \
  -d '{
    "text": "The teacher told us to bring our books tomorrow.",
    "lang": "liberian_english",
    "voice_id": "le_1"
  }' \
  --output speech.wav
```

Request body:

```json
{
  "text": "At least two words are required.",
  "lang": "kpelle|kolokwa|liberian_english",
  "voice_id": "optional public voice ID",
  "voice_wav_base64": "optional base64-encoded mono WAV",
  "seed": 2026
}
```

## Validation

The API rejects requests that are likely to produce unstable output:

- Empty text.
- Fewer than two words. Single-word synthesis is disabled.
- More than 500 characters.
- Unsupported languages, including `loma`.
- Voices that do not belong to the selected language.
- Custom voice prompts that are not readable WAV, are not mono, or are outside 1–15 seconds.

The demo page applies the same two-word minimum before calling the API.

## Model

The deployment expects the private checkpoint:

- `michsethowusu/liberia-unified-ipa-tts`

Set `HF_TOKEN` with access to that repository. Model files are downloaded into `LIBERIA_TTS_MODEL_DIR` on first startup and reused afterward.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `LIBERIA_TTS_MODEL_REPO` | `michsethowusu/liberia-unified-ipa-tts` | Hugging Face model repository |
| `LIBERIA_TTS_MODEL_DIR` | `/models/liberia-unified-ipa-tts` | Local model cache |
| `HF_TOKEN` | unset | Token for the private model repository |
| `LIBERIA_TTS_FEEDBACK_PATH` | `/data/feedback.jsonl` | Feedback log path |

## Training code

Training configs and scripts remain under `training/`. They are separate from the deployment service and are not required to run the API.

## Known limitations

The model can still be inconsistent on rare words, short phrases, and out-of-domain text. This is why the API enforces the two-word minimum and caps input length; it is not a guarantee of pronunciation quality.
