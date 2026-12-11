import os
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parents[1]

image = (
    modal.Image.debian_slim(python_version="3.10")
    .apt_install("libsndfile1", "ffmpeg", "git")
    .pip_install_from_requirements(str(ROOT / "requirements.txt"))
    .env(
        {
            "PYTHONPATH": "/root:/root/deploy",
            "LIBERIA_TTS_DEVICE": "cpu",
            "LIBERIA_TTS_API_VERSION": "1.0.0",
        }
    )
    .add_local_dir(str(ROOT / "unified_tts"), remote_path="/root/unified_tts")
    .add_local_dir(str(ROOT / "deploy"), remote_path="/root/deploy")
)

app = modal.App("liberia-unified-ipa-tts-api", image=image)
model_volume = modal.Volume.from_name(
    "liberia-unified-ipa-tts-model-vol", create_if_missing=True
)
feedback_volume = modal.Volume.from_name(
    "liberia-unified-ipa-tts-feedback-vol", create_if_missing=True
)
hf_secret = modal.Secret.from_name("liberia-unified-ipa-tts-hf")


@app.function(
    cpu=4,
    memory=6144,
    min_containers=int(os.environ.get("LIBERIA_TTS_MIN_CONTAINERS", "0")),
    max_containers=int(os.environ.get("LIBERIA_TTS_MAX_CONTAINERS", "2")),
    scaledown_window=300,
    timeout=600,
    volumes={"/models": model_volume, "/data": feedback_volume},
    secrets=[hf_secret],
)
@modal.concurrent(max_inputs=16)
@modal.asgi_app()
def api():
    from app import app as fastapi_app

    return fastapi_app
