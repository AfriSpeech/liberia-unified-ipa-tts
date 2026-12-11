import base64
import io
import json
import os
import shutil
import tempfile
import threading
import time
from pathlib import Path

import soundfile as sf
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from unified_tts.routing import (
    PUBLIC_LANGS,
    default_voice_for,
    g2p_mode_for,
    model_lang_for,
    normalize_public_lang,
    public_voice_rows,
    voices_for,
)
from unified_tts.tts import UnifiedTTS
from unified_tts.validation import (
    MAX_TEXT_CHARS,
    MIN_WORDS,
    validate_tts_text,
)

MODEL_REPO = os.getenv(
    "LIBERIA_TTS_MODEL_REPO", "michsethowusu/liberia-unified-ipa-tts"
)
MODEL_DIR = Path(os.getenv("LIBERIA_TTS_MODEL_DIR", "/models/liberia-unified-ipa-tts"))
FEEDBACK_FILE = Path(os.getenv("LIBERIA_TTS_FEEDBACK_PATH", "/data/feedback.jsonl"))
STATIC_INDEX = Path(__file__).resolve().parent / "static/index.html"
RULES_DIR = Path(__file__).resolve().parent / "africa_g2p_rules"
MODEL_LOCK = threading.Lock()
MAX_CUSTOM_VOICE_BYTES = 10 * 1024 * 1024
MAX_CUSTOM_VOICE_BASE64_CHARS = ((MAX_CUSTOM_VOICE_BYTES + 2) // 3) * 4
MIN_CUSTOM_VOICE_SECONDS = 1.0
MAX_CUSTOM_VOICE_SECONDS = 15.0

app = FastAPI(title="Liberia Unified IPA TTS API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

ENGINE = None
VOICE_METADATA = []


class TTSRequest(BaseModel):
    text: str = Field(...)
    lang: str = Field("liberian_english")
    voice_id: str | None = None
    voice_wav_base64: str | None = None
    seed: int | None = None


class FeedbackRequest(BaseModel):
    text: str
    tags: list[str] = Field(default_factory=list)
    comment: str = ""
    timestamp: str | None = None


def b64_header(value):
    return base64.b64encode(value.encode("utf-8")).decode("ascii")


def ensure_model_files():
    if (MODEL_DIR / "model.safetensors").exists():
        return
    with MODEL_LOCK:
        if (MODEL_DIR / "model.safetensors").exists():
            return
        from huggingface_hub import snapshot_download

        snapshot_download(
            repo_id=MODEL_REPO,
            repo_type="model",
            local_dir=str(MODEL_DIR),
            token=os.getenv("HF_TOKEN"),
            allow_patterns=[
                "config.yaml",
                "model.safetensors",
                "tokenizer.json",
                "voice_prompts/*",
            ],
        )


def install_africa_g2p_rules():
    import africa_g2p

    target = Path(africa_g2p.__file__).resolve().parent / "languages"
    target.mkdir(parents=True, exist_ok=True)
    for source in RULES_DIR.glob("*.json"):
        shutil.copy2(source, target / source.name)


def voice_path_by_id(voice_id):
    row = next((row for row in VOICE_METADATA if row.get("id") == voice_id), None)
    if not row:
        raise ValueError(f"unknown voice_id: {voice_id}")
    return MODEL_DIR / row["wav"]


def write_custom_voice(encoded):
    if len(encoded) > MAX_CUSTOM_VOICE_BASE64_CHARS:
        raise HTTPException(status_code=400, detail="voice_wav_base64 is too large")
    try:
        voice_bytes = base64.b64decode(encoded, validate=True)
    except Exception as exc:
        raise HTTPException(status_code=400, detail="invalid voice_wav_base64") from exc
    if not voice_bytes:
        raise HTTPException(status_code=400, detail="voice_wav_base64 is empty")
    if len(voice_bytes) > MAX_CUSTOM_VOICE_BYTES:
        raise HTTPException(status_code=400, detail="voice_wav_base64 is too large")
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as handle:
        handle.write(voice_bytes)
        path = Path(handle.name)
    try:
        info = sf.info(str(path))
    except Exception as exc:
        path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=400,
            detail="voice_wav_base64 must be a readable WAV audio file",
        ) from exc
    if info.channels != 1:
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="voice prompt must be mono")
    duration = info.frames / info.samplerate if info.samplerate else 0
    if not MIN_CUSTOM_VOICE_SECONDS <= duration <= MAX_CUSTOM_VOICE_SECONDS:
        path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=400,
            detail=(
                "voice prompt must be between "
                f"{MIN_CUSTOM_VOICE_SECONDS:g} and "
                f"{MAX_CUSTOM_VOICE_SECONDS:g} seconds"
            ),
        )
    return path


@app.on_event("startup")
def startup_event():
    global ENGINE, VOICE_METADATA
    install_africa_g2p_rules()
    ensure_model_files()
    voice_json = MODEL_DIR / "voice_prompts/voice_prompts.json"
    VOICE_METADATA = json.loads(voice_json.read_text(encoding="utf-8"))
    ENGINE = UnifiedTTS.load(
        checkpoint=MODEL_DIR / "model.safetensors",
        tokenizer=MODEL_DIR / "tokenizer.json",
        base_config=MODEL_DIR / "config.yaml",
        device="cpu",
        cfg=1.0,
        eos_threshold=-1.0,
    )
    for public_lang in PUBLIC_LANGS:
        for warm_voice_id in voices_for(public_lang):
            warm_model_lang = model_lang_for(public_lang, warm_voice_id)
            _ = ENGINE.generate(
                "warm up",
                warm_model_lang,
                voice=voice_path_by_id(warm_voice_id),
                style=warm_model_lang,
                g2p_mode=g2p_mode_for(public_lang, warm_voice_id),
            )


@app.get("/health")
def health():
    return {
        "status": "ok" if ENGINE is not None else "loading",
        "model": MODEL_REPO,
        "sample_rate": ENGINE.sample_rate if ENGINE else None,
        "voices": len(public_voice_rows(VOICE_METADATA)),
        "languages": list(PUBLIC_LANGS),
        "device": "cpu",
        "validation": {"min_words": MIN_WORDS, "max_chars": MAX_TEXT_CHARS},
    }


@app.get("/v1/voices")
def voices():
    return {"voices": public_voice_rows(VOICE_METADATA)}


@app.post("/v1/tts")
def tts(req: TTSRequest):
    if ENGINE is None:
        raise HTTPException(status_code=503, detail="model is not loaded")
    try:
        text = validate_tts_text(req.text)
        public_lang = normalize_public_lang(req.lang)
        allowed_voices = voices_for(public_lang)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    voice_id = req.voice_id or default_voice_for(public_lang)
    if req.voice_id and req.voice_id not in allowed_voices:
        raise HTTPException(
            status_code=400,
            detail=f"voice_id {req.voice_id} is not available for {public_lang}",
        )
    lang = model_lang_for(public_lang, voice_id)
    g2p_mode = g2p_mode_for(public_lang, voice_id)

    t0 = time.perf_counter()
    temp_path = None
    response_voice = voice_id
    try:
        if req.voice_wav_base64:
            temp_path = write_custom_voice(req.voice_wav_base64)
            voice = temp_path
            response_voice = "custom"
        else:
            try:
                voice = voice_path_by_id(voice_id)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

        result = ENGINE.generate(
            text,
            lang,
            voice=voice,
            seed=req.seed,
            style=lang,
            g2p_mode=g2p_mode,
        )
        audio = result["audio"]
        compute_seconds = time.perf_counter() - t0
        audio_seconds = len(audio) / ENGINE.sample_rate
        buffer = io.BytesIO()
        sf.write(buffer, audio, ENGINE.sample_rate, format="WAV", subtype="PCM_16")
        headers = {
            "X-Audio-Seconds": f"{audio_seconds:.3f}",
            "X-Compute-Seconds": f"{compute_seconds:.3f}",
            "X-Realtime-Factor": f"{audio_seconds / max(compute_seconds, 0.001):.3f}",
            "X-Spoken-Text": b64_header(result["text"]),
            "X-Demo-Language": public_lang,
            "X-Voice-Id": response_voice,
            "X-Model-Language": lang,
            "X-Model-Style": lang,
            "X-G2P-Mode": g2p_mode,
        }
        return Response(
            content=buffer.getvalue(), media_type="audio/wav", headers=headers
        )
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="generation failed") from exc
    finally:
        if temp_path is not None and ENGINE is not None:
            ENGINE._states.pop(str(temp_path), None)
            temp_path.unlink(missing_ok=True)


@app.post("/v1/feedback")
def feedback(req: FeedbackRequest):
    FEEDBACK_FILE.parent.mkdir(parents=True, exist_ok=True)
    row = req.model_dump()
    with FEEDBACK_FILE.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    try:
        import modal

        modal.Volume.from_name("liberia-unified-ipa-tts-feedback-vol").commit()
    except Exception:
        pass
    return {"status": "ok", "message": "Feedback recorded successfully"}


@app.get("/")
def index():
    if STATIC_INDEX.exists():
        return FileResponse(STATIC_INDEX)
    return {"status": "ok", "docs": "/docs"}
