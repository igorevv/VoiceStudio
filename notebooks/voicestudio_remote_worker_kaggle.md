# VoiceStudio Remote GPU Worker — Kaggle

This notebook runs **only the OmniVoice inference worker**. Keep VoiceStudio, its database,
voice profiles, project files and generated outputs on the Windows PC.

## Before running
1. Fork `igorevv/VoiceStudio` and keep the `remote-gpu-worker` branch.
2. In Kaggle, create a Notebook, enable **GPU (T4)**, and turn **Internet** on in notebook settings.
3. In Notebook **Add-ons → Secrets**, add `VOICESTUDIO_WORKER_TOKEN` with a random
   value of at least 32 characters. Grant the notebook access to that secret.
4. Run the notebook cells from top to bottom. The first setup can take several minutes.

The notebook clones this branch, syncs the project's CUDA dependencies, launches the
authenticated FastAPI worker, and starts a Cloudflare Quick Tunnel. It prints only the
tunnel URL (never the bearer token). The URL changes whenever Kaggle restarts the session.

## Configure the Windows backend
Set the following environment variables for the process that launches VoiceStudio, then
fully restart the app:

- `VOICESTUDIO_WORKER_URL`: the HTTPS tunnel URL printed by the notebook.
- `VOICESTUDIO_WORKER_TOKEN`: the same secret stored in Kaggle.
- `OMNIVOICE_TTS_BACKEND=omnivoice-kaggle`.
- Optional `VOICESTUDIO_WORKER_TIMEOUT=900`.

Select **OmniVoice (remote Kaggle GPU)** in the normal TTS engine picker. The desktop
process retains projects, profiles, history, local effects and final audio files.

## Operational notes
- Keep the Kaggle notebook session alive while generating.
- The T4 worker serializes requests to avoid concurrent VRAM use.
- The first synthesis loads the model and can take longer than later requests.
- Reference audio is transferred only for voice cloning, limited to 25 MB, and deleted
  from the worker's temporary directory after synthesis.
- The worker returns a complete WAV for each request. Cancellation does not yet interrupt
  a request already executing on Kaggle.
- This is an integration test path; do not treat secondary workflows (dub, batch, etc.)
  as certified until separately tested.
