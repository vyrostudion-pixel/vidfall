"""Keeps yt-dlp current. Sites change often, so a copy frozen inside the app would soon break.

yt-dlp and its helper yt-dlp-ejs are plain Python, so a newer version is just a folder
that goes first on sys.path. The packaged copy is the fallback.
"""

import hashlib
import importlib
import io
import json
import re
import shutil
import ssl
import sys
import urllib.request
import uuid
import zipfile

import certifi

import paths

TIMEOUT = 6


def _key(version):
    return tuple(int(n) for n in re.findall(r"\d+", version))


def _fetch(url):
    context = ssl.create_default_context(cafile=certifi.where())
    with urllib.request.urlopen(url, timeout=TIMEOUT, context=context) as response:
        return response.read()


def _release(package, version=None):
    middle = f"{package}/{version}" if version else package
    return json.loads(_fetch(f"https://pypi.org/pypi/{middle}/json"))


def _unpack(release, target):
    """Download a release's wheel, check it against PyPI's SHA-256, and unpack it."""
    wheel = next(f for f in release["urls"] if f["filename"].endswith("-none-any.whl"))
    data = _fetch(wheel["url"])
    if hashlib.sha256(data).hexdigest() != wheel["digests"]["sha256"]:
        raise ValueError("checksum mismatch")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        archive.extractall(target)


def _version_in(folder):
    try:
        text = (folder / "yt_dlp" / "version.py").read_text("utf-8")
        return re.search(r"__version__ = '([^']+)'", text).group(1)
    except (OSError, AttributeError):
        return "0"


def _downloaded():
    if not paths.ENGINES_DIR.is_dir():
        return []
    folders = [f for f in paths.ENGINES_DIR.iterdir() if f.name[0].isdigit() and _version_in(f) != "0"]
    return sorted(folders, key=lambda f: _key(f.name), reverse=True)


def download_newer():
    current = max([_version_in(paths.BUNDLED_ENGINE), *(f.name for f in _downloaded())], key=_key)
    release = _release("yt-dlp")
    info = release["info"]
    needs = re.search(r">=\s*(\d+)\.(\d+)", info.get("requires_python") or "")
    if _key(info["version"]) <= _key(current):
        return
    if needs and sys.version_info[:2] < tuple(map(int, needs.groups())):
        return
    helper = next(
        m.group(1) for r in info["requires_dist"] or []
        if (m := re.match(r"yt-dlp-ejs==([\w.]+)", r))
    )
    partial = paths.ENGINES_DIR / f"partial-{uuid.uuid4().hex}"
    try:
        _unpack(release, partial)
        _unpack(_release("yt-dlp-ejs", helper), partial)
        partial.rename(paths.ENGINES_DIR / info["version"])
    finally:
        shutil.rmtree(partial, ignore_errors=True)


def load():
    """Import the newest working yt-dlp. Older downloads are removed."""
    bundled_key = _key(_version_in(paths.BUNDLED_ENGINE))
    chosen = None
    for folder in _downloaded():
        if chosen or _key(folder.name) <= bundled_key:
            shutil.rmtree(folder, ignore_errors=True)
            continue
        sys.path.insert(0, str(folder))
        try:
            importlib.import_module("yt_dlp")
            importlib.import_module("yt_dlp_ejs")
            chosen = folder
        except Exception:
            sys.path.remove(str(folder))
            for name in [m for m in sys.modules if m.split(".")[0] in ("yt_dlp", "yt_dlp_ejs")]:
                del sys.modules[name]
            shutil.rmtree(folder, ignore_errors=True)
    if not chosen and paths.BUNDLED_ENGINE.is_dir():
        sys.path.insert(0, str(paths.BUNDLED_ENGINE))


def prepare():
    try:
        paths.ENGINES_DIR.mkdir(parents=True, exist_ok=True)
        download_newer()
    except Exception:
        pass  # Offline, or PyPI is unreachable: use the version we have.
    load()
