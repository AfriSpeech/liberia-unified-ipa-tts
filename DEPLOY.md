# Self-Hosted Deployment Guide

## Prerequisites
- Docker 20.10+ and Docker Compose 2.0+
- OR Python 3.10+ with pip
- Hugging Face token (optional, model is now public)
- ~2 GB disk space for model cache

## Quick Start with Docker

```bash
# Build the image
docker build -t liberia-tts .

# Run the container
docker run -d \
  --name liberia-tts \
  -p 8000:8000 \
  -e HF_TOKEN=your_hf_token_here \
  -v $(pwd)/model_cache:/app/model_cache \
  liberia-tts
```

The API will be available at `http://localhost:8000`.

## Quick Start without Docker

```bash
# Create virtual environment
python -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Copy Africa G2P rules (required for Loma/Kpelle)
mkdir -p $(python -c "import africa_g2p; print(africa_g2p.__file__)")/../languages
cp deploy/africa_g2p_rules/*.json $(python -c "import africa_g2p; print(africa_g2p.__file__)")/../languages/

# Set environment variables
export LIBERIA_TTS_MODEL_REPO=AfriSpeech/liberia-unified-ipa-tts
export LIBERIA_TTS_MODEL_DIR=./model_cache
export HF_TOKEN=your_hf_token_here  # optional, model is public

# Run the API
uvicorn deploy.app:app --host 0.0.0.0 --port 8000
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `LIBERIA_TTS_MODEL_REPO` | `AfriSpeech/liberia-unified-ipa-tts` | HF repo ID for model |
| `LIBERIA_TTS_MODEL_DIR` | `/app/model_cache` | Local cache directory |
| `HF_TOKEN` | `""` | Hugging Face token (optional, model is public) |
| `LIBERIA_TTS_FEEDBACK_PATH` | `/data/feedback.jsonl` | Feedback log path |

## API Endpoints

- `GET /health` – health check, returns model info and available languages
- `GET /v1/voices` – list available voices per language
- `POST /v1/tts` – generate speech
  ```json
  {
    "text": "text to synthesize",
    "lang": "kpelle|kolokwa|liberian_english",
    "voice_id": "kp_2|kp_1|ko_2|ko_1|le_1|le_2",
    "voice_wav_base64": "optional base64-encoded WAV for custom voice",
    "seed": 2026,
    "cfg_coef": 1.0
  }
  ```
- `POST /v1/feedback` – submit feedback

## Language / Frontend Mapping

| Language | Model Tag | Frontend | Voices |
|----------|-----------|----------|--------|
| Kpelle | `<lang:kpelle>` | mixed (English orthography + Kpelle IPA) | `kp_2` (default), `kp_1` |
| Kolokwa | `<lang:kolokwa>` | transcript (raw text) | `ko_2` (default), `ko_1` |
| Liberian English | `<lang:liberian_english>` | transcript (raw text) | `le_1` (default), `le_2` |

## Custom Voice Prompts

The API accepts a base64-encoded WAV file via `voice_wav_base64` in the TTS request. The WAV should be:
- 24 kHz sample rate (will be resampled if different)
- Mono
- 3-5 seconds of continuous speech
- No long pauses in the middle

## Model Cache

On first run, the model (~500 MB) is downloaded from Hugging Face and cached in `LIBERIA_TTS_MODEL_DIR`. Subsequent starts reuse the cache.

## Health Check

```bash
curl http://localhost:8000/health
# {"status":"ok","model":"AfriSpeech/liberia-unified-ipa-tts","sample_rate":24000,"voices":6,"languages":["kpelle","kolokwa","liberian_english"],"device":"cpu"}
```

## Troubleshooting

- **Model download fails**: Ensure `HF_TOKEN` is set if the model becomes private again.
- **Africa G2P rules missing**: Copy `deploy/africa_g2p_rules/*.json` to the `africa_g2p` package's `languages` directory.
- **CUDA/GPU**: The current implementation runs on CPU. For GPU, modify `deploy/app.py` to pass `device="cuda"` to `UnifiedTTS.load()`.