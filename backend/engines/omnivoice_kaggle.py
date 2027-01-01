"""Remote OmniVoice adapter for a Kaggle GPU worker.

The desktop backend remains authoritative for projects, profiles and output files.
Only synthesis inputs cross the worker boundary; returned audio is a WAV payload.
"""
from __future__ import annotations

import base64
import io
import os
import tempfile
import wave
from typing import Optional

import requests
import torch

from services.tts_backend import TTSBackend, TTSInputError


class OmniVoiceKaggleBackend(TTSBackend):
    id = "omnivoice-kaggle"
    display_name = "OmniVoice (remote Kaggle GPU)"
    _DEFAULT_SAMPLE_RATE = 24000
    gpu_compat = ("cpu",)
    min_vram_gb = 0.0
    supports_voice_design = True
    instruct_vocabulary = "tags"
    supports_generation_seed = True

    def __init__(self):
        self.url = os.environ.get("VOICESTUDIO_WORKER_URL", "").rstrip("/")
        self.token = os.environ.get("VOICESTUDIO_WORKER_TOKEN", "")
        self.timeout = max(30, int(os.environ.get("VOICESTUDIO_WORKER_TIMEOUT", "900")))

    @property
    def sample_rate(self) -> int:
        return self._DEFAULT_SAMPLE_RATE

    @property
    def supported_languages(self) -> list[str]:
        return ["multi"]

    @classmethod
    def is_available(cls) -> tuple[bool, str]:
        url = os.environ.get("VOICESTUDIO_WORKER_URL", "").strip()
        token = os.environ.get("VOICESTUDIO_WORKER_TOKEN", "").strip()
        if not url or not token:
            return False, "Configure VOICESTUDIO_WORKER_URL and VOICESTUDIO_WORKER_TOKEN."
        return True, "Remote worker configured; availability is checked on connection."

    def _request(self, payload: dict) -> torch.Tensor:
        if not self.url or not self.token:
            raise RuntimeError("Kaggle worker is not configured. Set worker URL and token.")
        response = requests.post(
            f"{self.url}/v1/generate",
            json=payload,
            headers={"Authorization": f"Bearer {self.token}"},
            timeout=self.timeout,
        )
        response.raise_for_status()
        content_type = response.headers.get("content-type", "")
        if "audio/wav" not in content_type and "audio/x-wav" not in content_type:
            raise RuntimeError("Remote worker returned an unexpected audio format.")
        import soundfile as sf
        audio, sr = sf.read(io.BytesIO(response.content), dtype="float32", always_2d=True)
        if sr != self.sample_rate:
            raise RuntimeError(f"Remote worker sample rate mismatch: expected {self.sample_rate}, got {sr}.")
        return torch.from_numpy(audio.mean(axis=1).copy()).reshape(1, -1)

    def generate(
        self, text: str, *, ref_audio: Optional[str] = None, ref_text: Optional[str] = None,
        instruct: Optional[str] = None, language: Optional[str] = None,
        duration: Optional[float] = None, num_step: int = 16,
        guidance_scale: float = 2.0, speed: float = 1.0, **extras,
    ) -> torch.Tensor:
        if not isinstance(text, str) or not text.strip():
            raise TTSInputError("Text cannot be empty.")
        reference = None
        if ref_audio:
            with open(ref_audio, "rb") as stream:
                raw = stream.read()
            if len(raw) > 25 * 1024 * 1024:
                raise TTSInputError("Reference audio exceeds the 25 MB remote-worker limit.")
            reference = base64.b64encode(raw).decode("ascii")
        payload = {
            "text": text, "language": language, "ref_text": ref_text,
            "instruct": instruct, "duration": duration, "num_step": num_step,
            "guidance_scale": guidance_scale, "speed": speed,
            "ref_audio_b64": reference,
        }
        for key in ("denoise", "postprocess_output", "seed", "preprocess_prompt"):
            if key in extras:
                payload[key] = extras[key]
        return self._request(payload)
