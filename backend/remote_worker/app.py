"""Authenticated, single-GPU FastAPI worker for a Kaggle notebook.

The worker holds model weights in memory only. Projects, profiles, history and
final output files remain on the desktop VoiceStudio installation.
"""
from __future__ import annotations

import base64
import hmac
import os
import tempfile
import threading
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

TOKEN = os.environ.get("VOICESTUDIO_WORKER_TOKEN", "")
if len(TOKEN) < 32:
    raise RuntimeError("VOICESTUDIO_WORKER_TOKEN must contain at least 32 characters.")

app = FastAPI(title="VoiceStudio Kaggle Worker", docs_url=None, redoc_url=None)
_backend = None
_backend_lock = threading.Lock()
_generate_lock = threading.Lock()
_ALLOWED_AUDIO_SUFFIXES = {
    ".wav", ".mp3", ".m4a", ".flac", ".ogg", ".oga", ".opus", ".aac", ".webm"
}


class GenerateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=12000)
    language: Optional[str] = None
    ref_text: Optional[str] = Field(default=None, max_length=2000)
    instruct: Optional[str] = Field(default=None, max_length=1000)
    duration: Optional[float] = Field(default=None, gt=0, le=300)
    num_step: int = Field(default=16, ge=1, le=128)
    guidance_scale: float = Field(default=2.0, ge=0, le=20)
    speed: float = Field(default=1.0, gt=0.25, le=4)
    ref_audio_b64: Optional[str] = None
    ref_audio_suffix: Optional[str] = None
    denoise: bool = True
    postprocess_output: Optional[bool] = None
    seed: Optional[int] = None
    preprocess_prompt: bool = True


def authorize(value: Optional[str]) -> None:
    supplied = (value or "").removeprefix("Bearer ").strip()
    if not hmac.compare_digest(supplied, TOKEN):
        raise HTTPException(status_code=401, detail="Unauthorized")


def backend():
    global _backend
    if _backend is None:
        with _backend_lock:
            if _backend is None:
                from services.tts_backend import OmniVoiceBackend
                _backend = OmniVoiceBackend()
    return _backend


@app.get("/health")
def health():
    return {"status": "ok", "engine": "omnivoice", "sample_rate": 24000}


@app.post("/warmup")
def warmup(authorization: Optional[str] = Header(default=None)):
    """Load/download model weights before the desktop starts its render timeout."""
    authorize(authorization)
    try:
        with _generate_lock:
            backend().ensure_ready()
        return {"status": "ready", "engine": "omnivoice", "sample_rate": 24000}
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"Worker model initialization failed: {type(exc).__name__}"
        ) from None


@app.post("/v1/generate")
def generate(body: GenerateRequest, authorization: Optional[str] = Header(default=None)):
    authorize(authorization)
    if not body.text.strip():
        raise HTTPException(status_code=422, detail="Text cannot be blank.")
    ref_path = None
    try:
        if body.ref_audio_b64:
            if len(body.ref_audio_b64) > 35 * 1024 * 1024:
                raise HTTPException(status_code=413, detail="Reference audio too large.")
            try:
                raw = base64.b64decode(body.ref_audio_b64, validate=True)
            except Exception:
                raise HTTPException(status_code=422, detail="Invalid reference audio.") from None
            if len(raw) > 25 * 1024 * 1024:
                raise HTTPException(status_code=413, detail="Reference audio too large.")
            suffix = (body.ref_audio_suffix or ".wav").lower()
            if suffix not in _ALLOWED_AUDIO_SUFFIXES:
                suffix = ".wav"
            fd, ref_path = tempfile.mkstemp(suffix=suffix)
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw)

        import io
        import soundfile as sf

        kwargs = {
            "ref_audio": ref_path, "ref_text": body.ref_text, "instruct": body.instruct,
            "language": body.language, "duration": body.duration, "num_step": body.num_step,
            "guidance_scale": body.guidance_scale, "speed": body.speed,
            "denoise": body.denoise, "postprocess_output": body.postprocess_output,
            "seed": body.seed, "preprocess_prompt": body.preprocess_prompt,
        }
        # A Kaggle T4 is a single shared accelerator. Serialize inference to avoid
        # concurrent requests competing for VRAM and corrupting model state.
        with _generate_lock:
            audio = backend().generate(body.text, **kwargs).detach().cpu().float().reshape(-1).numpy()
        buffer = io.BytesIO()
        sf.write(buffer, audio, 24000, format="WAV", subtype="PCM_16")
        return Response(buffer.getvalue(), media_type="audio/wav")
    except HTTPException:
        raise
    except Exception as exc:
        # Do not return stack traces, local paths, request text, or credentials.
        raise HTTPException(
            status_code=500, detail=f"Remote synthesis failed: {type(exc).__name__}"
        ) from None
    finally:
        if ref_path:
            try:
                Path(ref_path).unlink(missing_ok=True)
            except OSError:
                pass
