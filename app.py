import os, glob, subprocess, tempfile, collections
import requests
from flask import Flask, request, jsonify, send_from_directory

AUDD_TOKEN = os.environ.get("AUDD_API_TOKEN")
CLIP_SECONDS = 20

BASE = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024  # 100 MB uploads (free plan has little memory)


def run(cmd, timeout=240):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=timeout)


def download_audio(url, workdir):
    out = os.path.join(workdir, "full.%(ext)s")
    run(["yt-dlp", "-x", "--audio-format", "mp3", "--no-playlist",
         "--max-filesize", "300M", "-o", out, url])
    files = glob.glob(os.path.join(workdir, "full.*"))
    if not files:
        raise RuntimeError("no audio")
    return files[0]


def get_duration(path):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", path])
    return float(r.stdout.strip())


def make_clip(path, start, workdir, tag):
    out = os.path.join(workdir, f"clip_{tag}.mp3")
    run(["ffmpeg", "-y", "-ss", str(start), "-t", str(CLIP_SECONDS), "-i", path,
         "-vn", "-ac", "1", "-ar", "44100", out])
    return out


def recognize(clip_path):
    with open(clip_path, "rb") as f:
        r = requests.post("https://api.audd.io/",
                          data={"api_token": AUDD_TOKEN, "return": "apple_music,spotify"},
                          files={"file": f}, timeout=60)
    r.raise_for_status()
    return r.json().get("result")


def scan(audio, dur, tmp, n_clips):
    n = max(1, min(n_clips, int(dur // CLIP_SECONDS)))
    step = max(dur - CLIP_SECONDS, 0) / max(n - 1, 1)
    starts = sorted({round(i * step) for i in range(n)})
    votes, details = collections.Counter(), {}
    for s in starts:
        try:
            res = recognize(make_clip(audio, s, tmp, f"{n_clips}_{s}"))
        except Exception:
            continue
        if res:
            key = (res.get("artist"), res.get("title"))
            votes[key] += 1
            details.setdefault(key, {**res, "found_at_seconds": s})
    return votes, details, len(starts)


def identify_audio(audio, tmp):
    dur = get_duration(audio)
    votes, details, tried = scan(audio, dur, tmp, 6)
    if not votes:  # nothing found: look much more closely
        votes, details, tried = scan(audio, dur, tmp, 18)
    if not votes:
        return jsonify(matches=[], message="No song recognized. The music may be too quiet, "
                                           "buried under speech, or not in the database.")
    matches = []
    for key, count in votes.most_common(3):
        d = details[key]
        matches.append({"artist": d.get("artist"), "title": d.get("title"),
                        "album": d.get("album"), "song_link": d.get("song_link"),
                        "clips_matched": count, "clips_tried": tried,
                        "found_at_seconds": d["found_at_seconds"]})
    return jsonify(matches=matches)


@app.route("/")
def index():
    return send_from_directory(BASE, "index.html")


@app.route("/api/identify", methods=["POST"])
def identify():
    if not AUDD_TOKEN:
        return jsonify(error="Server is missing AUDD_API_TOKEN."), 500
    with tempfile.TemporaryDirectory() as tmp:
        try:
            if "file" in request.files:
                f = request.files["file"]
                audio = os.path.join(tmp, "upload" + os.path.splitext(f.filename or "")[1])
                f.save(audio)
            else:
                url = (request.get_json(silent=True) or {}).get("url", "").strip()
                if not url.startswith(("http://", "https://")):
                    return jsonify(error="Please paste a valid http(s) link."), 400
                audio = download_audio(url, tmp)
            return identify_audio(audio, tmp)
        except Exception:
            return jsonify(error="Couldn't read audio from that link/file. Links that are "
                                 "private or region-locked won't work; try uploading the file."), 422


if __name__ == "__main__":
    app.run(debug=True, port=5000)
