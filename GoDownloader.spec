# PyInstaller recipe. Run it through build.py, which prepares build/tools first.
import sys
from importlib.metadata import distributions
from importlib.util import find_spec
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

WINDOWS = sys.platform == "win32"
VERSION = Path("VERSION").read_text().strip()

# yt-dlp is shipped as plain files and can be replaced by newer ones, so PyInstaller cannot
# see what it imports. Include the whole standard library and yt-dlp's optional packages.
UNUSED = {"test", "idlelib", "tkinter", "turtledemo", "turtle", "ensurepip", "lib2to3", "antigravity", "this", "pydoc_data"}
hidden = []
for name in sorted(sys.stdlib_module_names - UNUSED):
    try:
        spec = find_spec(name)
    except (ImportError, ValueError):
        continue
    if spec:
        hidden.append(name)
        if spec.submodule_search_locations:
            hidden += collect_submodules(name, filter=lambda n: ".test" not in n, on_error="ignore")
for name in ("mutagen", "Cryptodome", "websockets", "brotli", "requests", "urllib3", "certifi"):
    hidden += collect_submodules(name, filter=lambda n: "SelfTest" not in n)

datas = [("app/static", "static"), ("THIRD-PARTY.txt", "licenses")]
for package in ("yt_dlp", "yt_dlp_ejs"):
    folder = Path(find_spec(package).origin).parent
    datas += [
        (str(f), str(Path("engine") / package / f.relative_to(folder).parent))
        for f in folder.rglob("*") if f.is_file() and "__pycache__" not in f.parts
    ]
for dist in distributions():
    for f in dist.files or []:
        if ".dist-info" in str(f) and any(w in f.name.upper() for w in ("LICENSE", "COPYING", "NOTICE")):
            datas.append((str(dist.locate_file(f)), f"licenses/{dist.name}"))

a = Analysis(
    ["app/main.py"],
    pathex=["app"],
    binaries=[(str(f), "tools") for f in Path("build/tools").iterdir()],
    datas=datas,
    hiddenimports=hidden,
    excludes=["yt_dlp", "yt_dlp_ejs", "imageio_ffmpeg", "numpy", "PIL", *sorted(UNUSED)],
)
exe = EXE(
    PYZ(a.pure), a.scripts, [], exclude_binaries=True, name="Go Downloader",
    console=False, icon="app/icon.ico" if WINDOWS else "app/icon.png",
)
folder = COLLECT(exe, a.binaries, a.datas, name="Go Downloader")
if not WINDOWS:
    BUNDLE(
        folder, name="Go Downloader.app", icon="app/icon.png", version=VERSION,
        bundle_identifier="app.godownloader.desktop",
        info_plist={"NSHighResolutionCapable": True, "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True}},
    )
