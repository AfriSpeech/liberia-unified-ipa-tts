# Liberia Unified TTS

Deployable inference API for a unified Pocket TTS model covering **Kpelle** and **Liberian English**. Liberian English exposes two voices: a Kolokwa-accent voice (`le_1`) and standard Liberian English (`le_2`).

This repository intentionally has no supported CLI. Inference is exposed through the FastAPI service in `deploy/app.py`, which can run on Modal or in Docker.

## Supported languages

| Public language | Model tag | Frontend | Voices |
|---|---|---|---|
| `kpelle` | `<lang:kpelle>` | `mixed` | `kp_1` |
| `liberian_english` | `<lang:liberian_english>` or `<lang:kolokwa>` | `transcript` | `le_1`, `le_2` |

`liberian_english` has two baked-in voices:

- `le_1` — **Liberian English 1 (Kolokwa accent)**: routed through the internal `<lang:kolokwa>` tag with transcript text.
- `le_2` — **Liberian English 2**: routed through `<lang:liberian_english>` with transcript text.

There is no separate public `kolokwa` language. To clone another voice, supply a custom mono WAV via `voice_wav_base64`.

`mixed` keeps English orthography and converts local-language text through Africa G2P. `transcript` passes raw text to the model.

**Loma is not exposed by the deployment API.** The tokenizer still contains the internal Loma tag, but the public service rejects it.

## Quick start

See [DEPLOY.md](DEPLOY.md) for complete Modal and Docker instructions.

### Modal

```bash
pip install modal
modal setup
modal deploy deploy/modal_app.py
```

Use your own Modal profile if needed:

```bash
MODAL_PROFILE=your-profile modal deploy deploy/modal_app.py
```

### Docker

```bash
docker compose up --build
```

The service listens on `http://localhost:8000`.

## API

- `GET /health` returns load status, supported languages, and validation limits.
- `GET /v1/voices` returns the three public voice IDs.
- `POST /v1/tts` returns a WAV file.
- `POST /v1/feedback` records optional feedback.
- `GET /` serves the bundled static frontend when `deploy/static` is available.

Example:

```bash
curl -X POST http://localhost:8000/v1/tts \
  -H 'Content-Type: application/json' \
  -d '{
    "text": "The teacher told us to bring our books tomorrow.",
    "lang": "liberian_english",
    "voice_id": "le_2"
  }' \
  --output speech.wav
```

Request body:

```json
{
  "text": "At least two words are required.",
  "lang": "kpelle|liberian_english",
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
- Unsupported languages, including `kolokwa` and `loma`.
- Voices that do not belong to the selected language.
- Custom voice prompts that are not readable WAV, are not mono, or are outside 1–15 seconds.

The demo page applies the same two-word minimum before calling the API.

## Model

The deployment uses the public checkpoint:

- `michsethowusu/liberia-unified-ipa-tts`

No Hugging Face token is required. Model files are downloaded into `LIBERIA_TTS_MODEL_DIR` on first startup and reused afterward.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `LIBERIA_TTS_MODEL_REPO` | `michsethowusu/liberia-unified-ipa-tts` | Hugging Face model repository |
| `LIBERIA_TTS_MODEL_DIR` | `/models/liberia-unified-ipa-tts` | Local model cache |
| `HF_TOKEN` | unset | Optional; not needed for the public model |
| `LIBERIA_TTS_FEEDBACK_PATH` | `/data/feedback.jsonl` | Feedback log path |

## Training code

Training configs and scripts remain under `training/`. They are separate from the deployment service and are not required to run the API.

## Known limitations

The model can still be inconsistent on rare words, short phrases, and out-of-domain text. This is why the API enforces the two-word minimum and caps input length; it is not a guarantee of pronunciation quality.
