"""Go Downloader: opens the app window.

`--serve PORT` runs without a window, for testing a build.
"""

import os
import shutil
import sys
import threading
import time

import paths

os.environ["PATH"] = str(paths.TOOLS_DIR) + os.pathsep + os.environ.get("PATH", "")

import server  # noqa: E402  (needs PATH above)


def clean_temp():
    """Remove leftovers of copies that were closed or crashed more than a day ago."""
    if paths.TEMP_ROOT.is_dir():
        for folder in paths.TEMP_ROOT.iterdir():
            if time.time() - folder.stat().st_mtime > 86400:
                shutil.rmtree(folder, ignore_errors=True)


def message(text):
    if paths.WINDOWS:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, "Go Downloader", 0x40)


def allow_right_click(window):
    """pywebview hides the right-click menu, which many people use to paste."""
    if not paths.WINDOWS:
        return
    try:
        from System import Action
        form = window.native

        def enable():
            form.browser.webview.CoreWebView2.Settings.AreDefaultContextMenusEnabled = True

        form.Invoke(Action(enable))
    except Exception:
        pass  # Ctrl+V still works.


def open_window(url):
    import webview

    if paths.WINDOWS:
        from webview.platforms import winforms
        if not winforms.is_chromium:
            message("Go Downloader needs Microsoft Edge WebView2.\n\n"
                    "Get it free from Microsoft, then open Go Downloader again:\n"
                    "https://go.microsoft.com/fwlink/p/?LinkId=2124703")
            return

    window = webview.create_window(
        "Go Downloader", url, width=1060, height=900, min_size=(400, 560),
        background_color="#070919",
        localization={"global.quitConfirmation": "A download is still running. Close and cancel it?"},
    )

    def on_closing():
        window.confirm_close = server.backend.busy()

    window.events.closing += on_closing
    window.events.loaded += lambda: allow_right_click(window)
    webview.start()


def main():
    clean_temp()
    if "--serve" in sys.argv:
        server.start(int(sys.argv[sys.argv.index("--serve") + 1]))
        threading.Event().wait()
    open_window(server.start())
    if server.backend.jobs:
        server.backend.jobs.stop()
    shutil.rmtree(paths.TEMP_DIR, ignore_errors=True)
    os._exit(0)


if __name__ == "__main__":
    main()
