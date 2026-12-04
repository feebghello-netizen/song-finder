# Song Finder

Paste a video/audio link → the server extracts the audio, samples up to 6 clips across the
timeline, and identifies the song via the AudD recognition API (audio fingerprinting, which
works on commercial/copyrighted catalog music and tolerates speech/noise on top).

## Setup
1. Install Python 3.10+, **ffmpeg** (includes ffprobe).
2. `pip install -r requirements.txt`
3. Get an API token at https://dashboard.audd.io and run:
   - macOS/Linux: `export AUDD_API_TOKEN=your_token`
   - Windows (PowerShell): `$env:AUDD_API_TOKEN="your_token"`
4. `python app.py` → open http://localhost:5000

## Deploy
Any host that can run Python + ffmpeg (Render, Railway, Fly.io, a VPS):
`gunicorn app:app --timeout 180`

## Notes
- Keep yt-dlp updated (`pip install -U yt-dlp`); sites change often.
- Only identifies songs; it does not save or serve the audio.
- Accuracy drops when music is very quiet or heavily mixed with speech; scanning more
  clips (raise MAX_CLIPS in app.py) helps.
- Respect the terms of the sites you pull audio from and AudD's usage limits.
