# VoiceStudio Remote GPU Worker (Kaggle)

## What stays local
The Windows VoiceStudio process remains the owner of authentication, projects, SQLite
database, voice profiles, generation history, effects, watermarking and final WAV files.
Only the synthesis request and (when cloning) the selected reference clip are sent to
the Kaggle worker. The worker returns 24 kHz PCM WAV bytes and deletes its temporary
reference upload.

## Files in this branch
- `backend/engines/omnivoice_kaggle.py`: TTS adapter using the project's declared
  `httpx` dependency, health probing, reference-file extension preservation and WAV decoding.
- `backend/remote_worker/app.py`: authenticated FastAPI worker. It bounds request sizes,
  warms the model explicitly, serializes T4 inference and removes temporary references.
- `notebooks/voicestudio_remote_worker_kaggle.ipynb`: executable Kaggle notebook.
- `notebooks/voicestudio_remote_worker_kaggle.md`: operational notes.
- `scripts/configure_kaggle_worker.ps1`: stores the tunnel URL and token in the Windows
  user environment and selects the remote engine.

## Desktop configuration
After the Kaggle notebook prints its HTTPS tunnel URL, run
`scripts/configure_kaggle_worker.ps1` in PowerShell. Paste the tunnel URL and the same
token stored in Kaggle Secrets. The script stores these values as Windows user environment
variables and selects `omnivoice-kaggle`. Fully close and restart VoiceStudio so its
backend inherits the variables.

The engine is registered as `omnivoice-kaggle`. Its availability probe checks the
worker's `/health` endpoint. The notebook calls the authenticated `/warmup` endpoint
before exposing the tunnel, so model downloads happen before desktop render timeouts begin.

## Kaggle lifecycle
Use a Kaggle Notebook with GPU enabled (T4). Store the bearer token in Kaggle Secrets as
`VOICESTUDIO_WORKER_TOKEN`. The notebook installs this branch, starts Uvicorn, loads the
model, then opens a Cloudflare Quick Tunnel. The tunnel URL is ephemeral and changes when
the session restarts. Start the notebook before opening VoiceStudio. Kaggle is not a
persistent server.

## Scope and limitations
This is the initial remote TTS path for the regular Generate workflow. Local effects,
watermark and history still run on Windows after the audio returns. Streaming previews
are delivered by the desktop API after each remote text chunk, but the worker returns a
complete WAV for each chunk. Batch, dubbing and every secondary TTS entry point have not
been certified end-to-end. Queueing is single-worker and serialized; there is no durable
job queue or cancellation signal propagated to an in-flight Kaggle request yet. Treat
this as a test integration until a real Kaggle T4 run passes.

## Security
Use a random token of at least 32 characters. Keep it in Kaggle Secrets and the local
Windows environment; never commit it or display it in notebook output. The worker has
no browser UI and requires bearer authentication for model warmup and synthesis. Health
reveals only a fixed engine label and sample rate. Use HTTPS; do not expose port 8765 directly.
