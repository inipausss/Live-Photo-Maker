#!/usr/bin/env python3
"""Video -> Live Photo editor. Local web UI. Run: python3 app.py"""
import json, os, shutil, subprocess, sys, tempfile, uuid, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).parent
WORK = Path(tempfile.mkdtemp(prefix="liveframe_"))
OUT = Path.home() / "Pictures" / "LivePhotos"  # ponytail: fixed output dir, add a flag if needed
PORT = int(os.environ.get("PORT", 8765))


def run(*cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr.strip()[-500:])


def export(src, start, end, cover, name):
    """Cut [start,end] to MOV, grab cover frame as JPEG, pair them as a Live Photo."""
    from makelive import make_live_photo  # macOS only, imported lazily so the UI still starts elsewhere

    OUT.mkdir(parents=True, exist_ok=True)
    stem = "".join(c for c in name if c.isalnum() or c in "-_") or "live"
    img, mov = OUT / f"{stem}.jpg", OUT / f"{stem}.mov"
    # H.264 + AAC .mov, 3s max is Apple's norm; no hard cap here, Photos accepts longer.
    run("ffmpeg", "-y", "-ss", str(start), "-to", str(end), "-i", str(src),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", str(mov))
    run("ffmpeg", "-y", "-ss", str(cover), "-i", str(src), "-frames:v", "1", "-q:v", "2", str(img))
    make_live_photo(img, mov)
    return img, mov


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        body = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            return self.send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        if self.path.startswith("/video/"):
            f = WORK / Path(self.path).name
            if f.is_file():
                return self.send(200, f.read_bytes(), "video/mp4")  # ponytail: no Range support, fine for short clips
        self.send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        if self.path == "/upload":  # raw body = video bytes
            vid = f"{uuid.uuid4().hex}.mp4"
            with open(WORK / vid, "wb") as f:
                f.write(self.rfile.read(n))  # ponytail: whole file in RAM, fine for short clips
            return self.send(200, {"id": vid})
        if self.path == "/export":
            d = json.loads(self.rfile.read(n))
            try:
                src = WORK / Path(d["id"]).name
                if not src.is_file() or not 0 <= d["start"] < d["end"]:
                    return self.send(400, {"error": "input tidak valid"})
                img, mov = export(src, d["start"], d["end"], d["cover"], d.get("name", "live"))
                return self.send(200, {"image": str(img), "video": str(mov)})
            except Exception as e:
                return self.send(500, {"error": str(e)})
        self.send(404, {"error": "not found"})


if __name__ == "__main__":
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg belum ada. Install dulu: brew install ffmpeg")
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    print(f"Buka http://127.0.0.1:{PORT}  (Ctrl+C untuk berhenti)")
    webbrowser.open(f"http://127.0.0.1:{PORT}")
    try:
        srv.serve_forever()
    finally:
        shutil.rmtree(WORK, ignore_errors=True)
