"""Builds the app for the computer it runs on: a Windows installer or a Mac .dmg."""

import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

import deno
import imageio_ffmpeg

ROOT = Path(__file__).parent
WINDOWS = sys.platform == "win32"


def run(*command):
    print("+", *command, flush=True)
    subprocess.run([str(c) for c in command], cwd=ROOT, check=True)


def prepare_tools():
    tools = ROOT / "build" / "tools"
    shutil.rmtree(tools, ignore_errors=True)
    tools.mkdir(parents=True)
    suffix = ".exe" if WINDOWS else ""
    for name, source in {"ffmpeg": imageio_ffmpeg.get_ffmpeg_exe(), "deno": deno.find_deno_bin()}.items():
        shutil.copy2(source, tools / (name + suffix))
        (tools / (name + suffix)).chmod(0o755)


def windows_installer():
    candidates = [
        os.environ.get("ISCC"), shutil.which("iscc"),
        r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    ]
    iscc = next((c for c in candidates if c and Path(c).is_file()), None)
    if not iscc:
        sys.exit("Inno Setup is missing: https://jrsoftware.org/isdl.php")
    run(iscc, "/Qp", f"/DVersion={(ROOT / 'VERSION').read_text().strip()}", "installer.iss")


def mac_image():
    chip = "AppleSilicon" if platform.machine() == "arm64" else "Intel"
    stage = ROOT / "build" / "dmg"
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True)
    run("ditto", "dist/Go Downloader.app", stage / "Go Downloader.app")
    (stage / "Applications").symlink_to("/Applications")
    run("hdiutil", "create", "-volname", "Go Downloader", "-srcfolder", stage,
        "-ov", "-format", "UDZO", f"dist/GoDownloader-Mac-{chip}.dmg")


if __name__ == "__main__":
    prepare_tools()
    run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--log-level", "WARN", "GoDownloader.spec")
    windows_installer() if WINDOWS else mac_image()
