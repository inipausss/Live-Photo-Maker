#!/usr/bin/env python3
"""Video -> Live Photo editor. Local web UI. Run: python3 app.py"""
import json, os, shutil, subprocess, sys, tempfile, uuid, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).parent
WORK = Path(tempfile.mkdtemp(prefix="liveframe_"))
OUT = Path.home() / "Pictures" / "LivePhotos"  # ponytail: fixed output dir, add a flag if needed
PORT = int(os.environ.get("PORT", 8765))
CHUNK = 1 << 20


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


def make_preview(src):
    """Browser-friendly H.264 copy (same timeline) for videos the browser can't play directly."""
    out = src.with_name(src.stem + "_preview.mp4")
    if not out.exists():
        run("ffmpeg", "-y", "-i", str(src), "-vf", "scale=-2:'min(720,ih)'", "-c:v", "libx264",
            "-preset", "veryfast", "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", str(out))
    return out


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

    def send_video(self, f):
        """Serve with HTTP Range support. Safari refuses to play video without it."""
        size = f.stat().st_size
        start, end, rng = 0, size - 1, self.headers.get("Range", "")
        try:
            if rng.startswith("bytes="):
                a, _, b = rng[6:].split(",")[0].partition("-")
                if a:
                    start = int(a)
                    end = min(int(b), size - 1) if b else end
                else:  # suffix range: last N bytes
                    start = max(size - int(b), 0)
            else:
                rng = ""
        except ValueError:
            rng = ""
        if start > end or start >= size:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Content-Length", "0")
            return self.end_headers()
        self.send_response(206 if rng else 200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if rng:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        try:
            with open(f, "rb") as fh:
                fh.seek(start)
                left = end - start + 1
                while left:
                    chunk = fh.read(min(CHUNK, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass  # browsers cancel range requests all the time

    def do_GET(self):
        if self.path == "/":
            return self.send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        if self.path.startswith("/video/"):
            f = WORK / Path(self.path).name
            if f.is_file():
                return self.send_video(f)
        self.send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        if self.path == "/upload":  # raw body = video bytes, streamed to disk
            vid = f"{uuid.uuid4().hex}.mp4"
            with open(WORK / vid, "wb") as f:
                left = n
                while left:
                    chunk = self.rfile.read(min(CHUNK, left))
                    if not chunk:
                        break
                    f.write(chunk)
                    left -= len(chunk)
            return self.send(200, {"id": vid})
        d = json.loads(self.rfile.read(n) or b"{}")
        src = WORK / Path(str(d.get("id", ""))).name
        if self.path in ("/export", "/preview"):
            try:
                if not src.is_file():
                    return self.send(400, {"error": "video tidak ditemukan, upload ulang"})
                if self.path == "/preview":
                    return self.send(200, {"id": make_preview(src).name})
                if not 0 <= d["start"] < d["end"]:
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
