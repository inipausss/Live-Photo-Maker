# LiveFrame Maker

Editor kecil untuk mengubah video jadi **Live Photo**: potong durasi, pilih frame cover, lalu export sepasang file (`.jpg` + `.mov`) yang dikenali Apple Photos.

Jalan **lokal** di Mac kamu. Bukan app yang di-install, jadi tidak kena pesan *Security Policy* dan tidak perlu restart.

## Cara kerja

1. Web UI lokal (`index.html`) untuk atur start, end, dan frame cover.
2. `ffmpeg` memotong video ke `.mov` dan mengambil frame cover sebagai `.jpg`.
3. [`makelive`](https://github.com/RhetTbull/makelive) menulis Content Identifier yang sama ke foto dan video, supaya Photos membacanya sebagai Live Photo.

## Install (sekali saja)

Butuh macOS dan Python 3.9+.

```bash
brew install ffmpeg
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Pakai

```bash
python3 app.py
```

Browser terbuka di `http://127.0.0.1:8765`. Pilih video, atur slider, klik **Export Live Photo**.

Hasil ada di `~/Pictures/LivePhotos/`. Seret **kedua file sekaligus** ke Photos, atau AirDrop keduanya ke iPhone.

## Catatan

- Durasi Live Photo biasanya ±3 detik. Default editor 3 detik, tapi bisa kamu ubah.
- Frame cover otomatis dibatasi di dalam potongan.
- Seluruh video dimuat ke RAM saat diunggah, jadi cocok untuk klip pendek.
- Port bisa diganti: `PORT=9000 python3 app.py`.
- Folder output ditulis langsung di `app.py` (`OUT`), ubah di sana kalau perlu.

## Status tes

Server, ffmpeg, dan tampilan web sudah dites di Linux (Chrome headless) dengan `makelive` di-stub. Bagian pairing `makelive` belum dites di Mac sungguhan.
