"""Remote OmniVoice adapter for a Kaggle GPU worker.

The desktop backend remains authoritative for projects, profiles and output files.
Only synthesis inputs cross the worker boundary; returned audio is a WAV payload.
"""
from __future__ import annotations

import base64
import io
import os
from pathlib import Path
from typing import Optional

import httpx
import torch

from services.tts_backend import TTSBackend, TTSInputError


class OmniVoiceKaggleBackend(TTSBackend):
    id = "omnivoice-kaggle"
    display_name = "OmniVoice (remote Kaggle GPU)"
    _DEFAULT_SAMPLE_RATE = 24000
    # The desktop process performs no model inference; the GPU belongs to the worker.
    gpu_compat = ("cpu",)
    min_vram_gb = 0.0
    supports_voice_design = True
    instruct_vocabulary = "tags"
    supports_generation_seed = True

    def __init__(self):
        self.url = os.environ.get("VOICESTUDIO_WORKER_URL", "").rstrip("/")
        self.token = os.environ.get("VOICESTUDIO_WORKER_TOKEN", "")
        self.timeout = max(30, min(1800, int(os.environ.get("VOICESTUDIO_WORKER_TIMEOUT", "900"))))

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
        try:
            response = httpx.get(
                f"{url.rstrip('/')}/health",
                timeout=httpx.Timeout(5.0, connect=3.0),
                follow_redirects=False,
            )
            response.raise_for_status()
            data = response.json()
            if data.get("engine") != "omnivoice" or data.get("sample_rate") != 24000:
                return False, "The remote endpoint is reachable but is not a compatible OmniVoice worker."
        except (httpx.HTTPError, ValueError):
            return False, "The Kaggle worker is not reachable. Start its notebook and check the tunnel URL."
        return True, "Kaggle OmniVoice worker connected."

    def _request(self, payload: dict) -> torch.Tensor:
        if not self.url or not self.token:
            raise RuntimeError("Kaggle worker is not configured. Set worker URL and token.")
        try:
            response = httpx.post(
                f"{self.url}/v1/generate",
                json=payload,
                headers={"Authorization": f"Bearer {self.token}"},
                timeout=httpx.Timeout(self.timeout, connect=15.0),
                follow_redirects=False,
            )
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise TimeoutError(
                f"Kaggle worker did not finish within {self.timeout} seconds."
            ) from exc
        except httpx.HTTPStatusError as exc:
            # Do not echo response bodies: a proxy or worker may include sensitive diagnostics.
            raise RuntimeError(
                f"Kaggle worker returned HTTP {exc.response.status_code}."
            ) from None
        except httpx.HTTPError as exc:
            raise RuntimeError(
                f"Could not reach the Kaggle worker ({type(exc).__name__}). Check that the notebook and tunnel are running."
            ) from None

        content_type = response.headers.get("content-type", "").lower()
        if "audio/wav" not in content_type and "audio/x-wav" not in content_type:
            raise RuntimeError("Remote worker returned an unexpected audio format.")
        import soundfile as sf

        audio, sr = sf.read(io.BytesIO(response.content), dtype="float32", always_2d=True)
        if sr != self.sample_rate:
            raise RuntimeError(
                f"Remote worker sample rate mismatch: expected {self.sample_rate}, got {sr}."
            )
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
        reference_name = None
        if ref_audio:
            path = Path(ref_audio)
            raw = path.read_bytes()
            if len(raw) > 25 * 1024 * 1024:
                raise TTSInputError("Reference audio exceeds the 25 MB remote-worker limit.")
            reference = base64.b64encode(raw).decode("ascii")
            suffix = path.suffix.lower()
            reference_name = suffix if suffix in {
                ".wav", ".mp3", ".m4a", ".flac", ".ogg", ".oga", ".opus", ".aac", ".webm"
            } else ".wav"
        payload = {
            "text": text, "language": language, "ref_text": ref_text,
            "instruct": instruct, "duration": duration, "num_step": num_step,
            "guidance_scale": guidance_scale, "speed": speed,
            "ref_audio_b64": reference, "ref_audio_suffix": reference_name,
        }
        for key in ("denoise", "postprocess_output", "seed", "preprocess_prompt"):
            if key in extras:
                payload[key] = extras[key]
        return self._request(payload)
