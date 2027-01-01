# Remote GPU Worker (Kaggle)

VoiceStudio can be extended with a remote OmniVoice inference worker while retaining the
desktop backend as the owner of projects, voice profiles, database and generated files.

## Components
- Desktop backend: API, authentication, profile resolution, history and output persistence.
- Kaggle worker: temporary GPU inference process; no persistent user data.
- HTTPS tunnel: outbound connection from Kaggle to a trusted tunnel provider.

## Current branch implementation
- `backend/engines/omnivoice_kaggle.py`: TTS adapter using a bearer-authenticated HTTPS request.
- `backend/remote_worker/app.py`: FastAPI worker, bounded request fields, temporary reference-file cleanup.
- `notebooks/voicestudio_remote_worker_kaggle.md`: setup guide.

The adapter is registered as `omnivoice-kaggle`. Configure the backend process with
`VOICESTUDIO_WORKER_URL` and `VOICESTUDIO_WORKER_TOKEN`; select it with
`OMNIVOICE_TTS_BACKEND=omnivoice-kaggle`.

## Important integration note
This is the remote transport and worker foundation, not a claim that every VoiceStudio
generation path, streaming route, batch workflow or Settings screen has been migrated.
The existing legacy generation route contains engine-specific local model orchestration;
test the adapter through the engine path before using it for production. UI-based worker
configuration, reconnect handling, queueing, retries, cancellation propagation and
integration tests remain follow-up work.

## Security
Use HTTPS, a long random token, and a private tunnel/access policy. Never commit credentials,
print them in notebook output, or expose the worker port publicly. Kaggle is ephemeral:
worker and tunnel must be restarted when the notebook session ends.
