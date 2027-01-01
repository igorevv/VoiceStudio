# VoiceStudio Remote GPU Worker (Kaggle)

## What stays local
The Windows VoiceStudio process remains the owner of authentication, projects, SQLite
database, voice profiles, generation history, effects, watermarking and final WAV files.
Only the synthesis request and (when cloning) the selected reference clip are sent to
the Kaggle worker. The worker returns 24 kHz PCM WAV bytes and deletes its temporary
reference upload.

## Files in this branch
- `backend/engines/omnivoice_kaggle.py`: TTS adapter. It uses the project's declared
  `httpx` dependency, probes the worker health endpoint, preserves reference-file
  extensions, and converts returned WAV audio to the adapter tensor contract.
- `backend/remote_worker/app.py`: authenticated FastAPI worker. It bounds request
  sizes, serializes T4 inference, and removes temporary reference files.
- `notebooks/voicestudio_remote_worker_kaggle.ipynb`: Kaggle notebook bootstrap.
- `notebooks/voicestudio_remote_worker_kaggle.md`: operational notes.

## Desktop configuration
Set these environment variables on the Windows machine **for the VoiceStudio backend
process**, then fully restart VoiceStudio:

- `VOICESTUDIO_WORKER_URL=https://<your-cloudflare-quick-tunnel-host>`
- `VOICESTUDIO_WORKER_TOKEN=<same-secret-created-in-Kaggle>`
- `OMNIVOICE_TTS_BACKEND=omnivoice-kaggle`
- Optional: `VOICESTUDIO_WORKER_TIMEOUT=900` (seconds; clamped to 30–1800).

The engine is registered as `omnivoice-kaggle`. The normal engine picker can select it
once the environment variables are visible to the backend. The engine health probe checks
the HTTPS worker's `/health` endpoint before advertising it as available.

## Kaggle lifecycle
Use a Kaggle Notebook with GPU enabled (T4). Store the bearer token in Kaggle Secrets as
`VOICESTUDIO_WORKER_TOKEN`. The notebook installs this branch, starts Uvicorn and opens
a Cloudflare Quick Tunnel. The tunnel URL is ephemeral and changes when the session
restarts. Start the notebook before opening VoiceStudio. The notebook must remain active
during generation; Kaggle sessions are not persistent servers.

## Scope and limitations
This is the initial remote TTS path for the regular Generate workflow. The local effects,
watermark and history pipeline still runs on Windows after the audio returns. Streaming
previews are delivered by the desktop API after each remote text chunk, but the worker
itself returns a complete WAV for each chunk. Batch, dubbing and every secondary TTS
entry point have not been certified end-to-end. Queueing is single-worker and serialized;
there is no durable job queue or cancellation signal propagated to an in-flight Kaggle
request yet. Treat this as a test integration until a real Kaggle T4 run passes.

## Security
Use a random token of at least 32 characters. Keep it in Kaggle Secrets and a local
environment variable; never commit it or display it in notebook output. The worker has
no CORS/public browser UI and requires bearer authentication for synthesis. The health
endpoint reveals only a fixed engine label and sample rate. Use HTTPS; do not expose
port 8765 directly.
