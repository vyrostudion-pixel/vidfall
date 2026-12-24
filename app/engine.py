"""Download engine: everything that talks to yt-dlp. Knows nothing about HTTP."""

import re
import shutil
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse

import yt_dlp
from yt_dlp.utils import DownloadCancelled

from paths import OUTPUT_DIR, TEMP_DIR

AUDIO_FORMATS = ("mp3", "m4a")

# After resolution: prefer H.264 + stereo AAC, which play on practically every device.
SORT_TAIL = ["fps", "vcodec:h264", "channels:2", "acodec:m4a", "proto"]

ERRORS = [
    ("private video", "This video is private and can't be downloaded."),
    ("confirm your age", "This video is age-restricted and needs a sign-in."),
    ("not a bot", "YouTube asked to confirm you're not a bot. Try again later, or turn off your VPN if it's on."),
    ("members-only", "This video is for channel members only."),
    ("not available in your country", "This video isn't available in your country."),
    ("drm", "This video is protected (DRM) and can't be downloaded."),
    ("video unavailable", "This video doesn't exist or was removed."),
    ("video is unavailable", "This video doesn't exist or was removed."),
    ("unsupported url", "This site or link isn't supported."),
    ("getaddrinfo", "No internet connection."),
    ("timed out", "The connection timed out. Try again."),
    ("no space left", "Not enough disk space."),
    ("http error 403", "The site refused the download. Close Go Downloader and open it again so it can update itself."),
]


class UserError(Exception):
    """An error whose message can be shown to the user as is."""


class _SilentLogger:
    def debug(self, msg): pass
    def info(self, msg): pass
    def warning(self, msg): pass
    def error(self, msg): pass


def friendly_error(exc):
    if isinstance(exc, UserError):
        return str(exc)
    text = str(exc)
    for needle, message in ERRORS:
        if needle in text.lower():
            return message
    return "Something went wrong: " + text.removeprefix("ERROR: ")[:250]


def check_url(url):
    url = (url or "").strip()
    if url and "://" not in url:
        url = "https://" + url
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or "." not in (parsed.hostname or ""):
        raise UserError("That isn't a valid link. Copy the full link and try again.")
    return url


def _options(sort, **extra):
    return {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "color": "no_color",
        "logger": _SilentLogger(),
        "noplaylist": True,
        "playlist_items": "1",
        "format_sort": sort,
        "socket_timeout": 20,
        **extra,
    }


def _extract(ydl, url):
    info = ydl.extract_info(url, download=False)
    if info and info.get("_type") == "playlist":
        entries = [e for e in info.get("entries") or [] if e]
        if (info.get("extractor") or "").startswith("youtube") or not entries:
            raise UserError("That's a playlist or channel link. Open a single video and copy its link.")
        info = entries[0]
    if not info:
        raise UserError("No video found at this link.")
    if info.get("live_status") in ("is_live", "is_upcoming"):
        raise UserError("This is a live stream. Wait until it ends, then download it.")
    return info


def _size(fmt, duration):
    size = fmt.get("filesize") or fmt.get("filesize_approx")
    if not size and fmt.get("tbr") and duration:
        size = fmt["tbr"] * 125 * duration
    return int(size or 0)


def _resolution(fmt):
    """Smaller side, so that vertical videos are named like horizontal ones."""
    sides = [s for s in (fmt.get("width"), fmt.get("height")) if s]
    return min(sides) if sides else 0


def get_info(url):
    url = check_url(url)
    with yt_dlp.YoutubeDL(_options(["res", *SORT_TAIL])) as ydl:
        info = _extract(ydl, url)

    duration = info.get("duration")
    # yt-dlp sorts worst to best, so the last match is the one it will download.
    formats = info.get("formats") or [info]
    audio = [f for f in formats if f.get("vcodec") == "none" and f.get("acodec") != "none"]
    audio_size = _size(audio[-1], duration) if audio else 0

    qualities = {}
    for fmt in formats:
        res = _resolution(fmt)
        if fmt.get("vcodec") == "none" or not res:
            continue
        named = re.match(r"(\d+)p", fmt.get("format_note") or "")
        size = _size(fmt, duration)
        if size and fmt.get("acodec") == "none":
            size += audio_size
        qualities[res] = {
            "res": res,
            "label": f"{named.group(1) if named else res}p",
            "fps": round(fmt.get("fps") or 0),
            "size": size,
        }

    thumb = info.get("thumbnail") or ""
    return {
        "url": url,
        "title": info.get("title") or "Untitled",
        "channel": info.get("channel") or info.get("uploader") or "",
        "duration": duration,
        "thumbnail": thumb if thumb.startswith("http") else "",
        "qualities": [qualities[r] for r in sorted(qualities, reverse=True)],
        "audio_size": audio_size,
    }


class Jobs:
    def __init__(self, parallel=2):
        self._jobs = {}
        self._lock = threading.Lock()
        self._slots = threading.Semaphore(parallel)

    def start(self, url, kind, res=None, audio_format="mp3", title="", label=""):
        url = check_url(url)
        if kind not in ("video", "audio"):
            raise UserError("Invalid download type.")
        if kind == "audio" and audio_format not in AUDIO_FORMATS:
            raise UserError("Invalid audio format.")
        if res is not None and (type(res) is not int or not 0 < res < 20000):
            raise UserError("Invalid quality.")
        job = {
            "id": uuid.uuid4().hex,
            "title": str(title)[:300] or url,
            "label": str(label)[:40],
            "status": "waiting",
            "percent": 0,
            "speed": 0,
            "eta": None,
            "error": "",
            "file": "",
            "created": time.time(),
            "_cancel": False,
        }
        with self._lock:
            self._jobs[job["id"]] = job
        threading.Thread(
            target=self._run, args=(job, url, kind, res, audio_format), daemon=True
        ).start()
        return job["id"]

    def list(self):
        with self._lock:
            jobs = sorted(self._jobs.values(), key=lambda j: j["created"], reverse=True)
        return [{k: v for k, v in j.items() if not k.startswith("_")} for j in jobs]

    def get(self, job_id):
        return self._jobs.get(job_id)

    def active(self):
        with self._lock:
            return [j for j in self._jobs.values() if j["status"] not in ("done", "error", "cancelled")]

    def stop(self, seconds=4):
        """Cancel everything and give the downloads a moment to let go of their files."""
        for job in self.active():
            job["_cancel"] = True
        end = time.time() + seconds
        while self.active() and time.time() < end:
            time.sleep(0.1)

    def cancel(self, job_id):
        if job := self.get(job_id):
            job["_cancel"] = True

    def _run(self, job, url, kind, res, audio_format):
        temp = TEMP_DIR / job["id"]
        try:
            with self._slots:
                if job["_cancel"]:
                    raise DownloadCancelled()
                job["status"] = "preparing"
                self._download(job, url, kind, res, audio_format, temp)
            job.update(status="done", percent=100, speed=0, eta=None)
        except DownloadCancelled:
            job.update(status="cancelled", speed=0, eta=None)
        except Exception as exc:
            job.update(status="error", error=friendly_error(exc), speed=0, eta=None)
        finally:
            shutil.rmtree(temp, ignore_errors=True)

    def _download(self, job, url, kind, res, audio_format, temp):
        done_bytes = {}
        expected = 0

        def on_progress(d):
            if job["_cancel"]:
                raise DownloadCancelled()
            # Video and audio arrive as two files; report them as one bar.
            done_bytes[d.get("filename")] = d.get("downloaded_bytes") or 0
            done = sum(done_bytes.values())
            total = expected or d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            if total:
                job["percent"] = max(job["percent"], min(99, round(done * 100 / total, 1)))
            job["status"] = "downloading"
            job["speed"] = d.get("speed") or 0
            job["eta"] = max(0, (total - done) / job["speed"]) if job["speed"] and total else None

        def on_postprocess(d):
            if job["_cancel"]:
                raise DownloadCancelled()
            job.update(status="processing", speed=0, eta=None)

        # The id keeps two videos that share a title from being taken for one file.
        name = "%(title).120B [%(id)s]"
        if kind == "audio":
            sort = ["channels:2", "acodec:m4a", "proto"]
            extra = {
                "format": "ba/b",
                "outtmpl": name + ".%(ext)s",
                "postprocessors": [
                    {"key": "FFmpegExtractAudio", "preferredcodec": audio_format,
                     "preferredquality": "192"},
                    {"key": "FFmpegMetadata"},
                ],
            }
        else:
            sort = [f"res:{res}" if res else "res", *SORT_TAIL]
            suffix = f" {res}p" if res else ""
            extra = {
                "format": "bv*+ba/b",
                "outtmpl": name + suffix + ".%(ext)s",
                "merge_output_format": "mp4",
                "postprocessors": [{"key": "FFmpegMetadata"}],
            }

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        options = _options(
            sort,
            paths={"home": str(OUTPUT_DIR), "temp": str(temp)},
            windowsfilenames=True,
            retries=5,
            fragment_retries=5,
            concurrent_fragment_downloads=4,
            progress_hooks=[on_progress],
            postprocessor_hooks=[on_postprocess],
            post_hooks=[lambda path: job.update(file=path)],
            **extra,
        )
        with yt_dlp.YoutubeDL(options) as ydl:
            info = _extract(ydl, url)
            job["title"] = info.get("title") or job["title"]
            sizes = [_size(f, info.get("duration")) for f in info.get("requested_formats") or [info]]
            expected = sum(sizes) if all(sizes) else 0
            ydl.process_info(info)
        if not job["file"] or not Path(job["file"]).is_file():
            raise UserError("The download finished but the file is missing. Try again.")
