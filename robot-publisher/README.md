# Robot Publisher

Private single-owner tool that renders original pixel-art explainer Shorts and uploads them to the owner's own YouTube channels (Tiny Robot Explains, Biotech in Pixels) on a schedule.

- `publisher/youtube.py`: OAuth refresh-token exchange, resumable `videos.insert` upload, `videos.list` statistics
- `publisher/publish.py`: hourly scheduler; picks the next approved episode, renders it, uploads it
- `.github/workflows/publish.yml`: the scheduled GitHub Actions job (secrets are stored as encrypted repository secrets)
- `studio/`: renderer (text-to-speech, pixel animation, ffmpeg)
- `episodes/tre/microwave/`: one sample episode

Scopes used: `youtube.upload`, `youtube.readonly`. One user (the channel owner). No sign-up, no access to other channels' data.

Privacy policy: https://at-creator16.github.io/privacy.html
