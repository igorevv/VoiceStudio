# VoiceStudio Remote GPU Worker — Kaggle

This notebook is a GPU-side worker only. Keep the VoiceStudio desktop app, database,
voice profiles, project files and generated-output library on the Windows PC.

## 1. Start a Kaggle notebook
- Create a Kaggle Notebook and select GPU (T4; one GPU is sufficient for the first test).
- Add the VoiceStudio source as a notebook input or clone the repository in the notebook.
- Install the backend dependencies using the project's documented setup. Do not install
  a second unrelated VoiceStudio server or copy your local database to Kaggle.

## 2. Configure the worker
Set a random secret of at least 32 characters in the notebook environment. Do not commit it
to GitHub or paste it into public notebook output.

```python
import os, secrets
os.environ["VOICESTUDIO_WORKER_TOKEN"] = secrets.token_urlsafe(48)
print("Save this token privately; configure the same value on the Windows backend.")
```

Set the repository backend directory on PYTHONPATH and launch the worker:

```python
import os, sys, subprocess
repo = "/kaggle/working/VoiceStudio"
sys.path.insert(0, repo + "/backend")
os.environ["PYTHONPATH"] = repo + "/backend"
subprocess.Popen([
    sys.executable, "-m", "uvicorn", "remote_worker.app:app",
    "--app-dir", repo + "/backend", "--host", "0.0.0.0", "--port", "8765"
])
```

Expose port 8765 only through a trusted HTTPS tunnel. A Kaggle notebook's public output
must never contain the bearer token. The tunnel URL can change between sessions; update
the Windows worker URL when it does. Do not expose the worker directly to the public
internet without HTTPS and access controls.

## 3. Connect the Windows backend
Configure these environment variables for the VoiceStudio backend process:

- `VOICESTUDIO_WORKER_URL=https://your-private-tunnel-host`
- `VOICESTUDIO_WORKER_TOKEN=<same-secret>`
- `OMNIVOICE_TTS_BACKEND=omnivoice-kaggle`

Restart the local backend after changing variables. The current adapter sends inference
requests only; the desktop app remains responsible for local storage and history.

## Limits and lifecycle
Kaggle sessions are temporary and can stop or expire. Start the notebook before generating,
check `GET /health`, and expect the tunnel URL to change after a restart. Do not rely on
Kaggle as persistent storage. This first implementation is single-request/synchronous and
caps reference audio at 25 MB. Do not run multiple concurrent jobs until queueing and
GPU-memory behavior have been tested.
