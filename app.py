import os
from urllib.parse import urlparse
from flask import Flask, jsonify, render_template, request
import yt_dlp

app = Flask(__name__)


@app.get("/")
def home():
    return render_template("index.html")


@app.post("/api/extract")
def extract():
    data = request.get_json(silent=True) or {}
    page_url = (data.get("url") or "").strip()
    referer_override = (data.get("referer") or "").strip()

    if not page_url.startswith(("http://", "https://")):
        return jsonify({"error": "Please enter a valid http:// or https:// URL."}), 400

    parsed = urlparse(page_url)
    default_referer = f"{parsed.scheme}://{parsed.netloc}/" if parsed.netloc else ""

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Referer": referer_override or default_referer,
    }

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "http_headers": headers,
    }

    cookie_path = os.environ.get("YTDLP_COOKIES")
    if cookie_path and os.path.exists(cookie_path):
        ydl_opts["cookiefile"] = cookie_path

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(page_url, download=False)
    except Exception as exc:
        return jsonify({"error": f"Extraction failed: {exc}"}), 400

    page_dur = info.get("duration") or 0
    formats = []

    for f in info.get("formats") or []:
        stream_url = f.get("url") or ""
        ext = (f.get("ext") or "").lower()
        proto = (f.get("protocol") or "").lower()
        vcodec = f.get("vcodec") or "none"
        acodec = f.get("acodec") or "none"

        if not stream_url.startswith("http") or vcodec == "none":
            continue

        if ext in ("mp4", "webm", "m3u8", "m3u8_native") or "m3u8" in proto:
            formats.append({
                "duration": f.get("duration") or page_dur or 0,
                "height": f.get("height") or 0,
                "ext": ext or "m3u8",
                "audio": "A+V" if acodec != "none" else "V-only",
                "note": f.get("format_note") or "",
                "url": stream_url,
            })

    formats.sort(
        key=lambda x: (x["duration"], x["audio"] == "A+V", x["height"]),
        reverse=True,
    )

    max_dur = max((x["duration"] for x in formats), default=0)
    short_warning = bool(formats and 0 < max_dur <= 75)

    return jsonify({
        "title": info.get("title", "Untitled"),
        "formats": formats[:20],
        "short_warning": short_warning,
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
