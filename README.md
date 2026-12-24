# Go Downloader

A free app for Windows that saves videos to your computer. A Mac version is coming. Paste a link, pick a quality up to 4K or audio only, and download. No ads, no account.

Downloads go straight from the video site to your computer. The app updates its download engine ([yt-dlp](https://github.com/yt-dlp/yt-dlp)) each time it opens.

Only download videos you own, that are free to share, or that you have permission to save. This project is not connected to YouTube or any other video site.

## Build it yourself

You need Python 3.12, and [Inno Setup 6](https://jrsoftware.org/isdl.php) on Windows. The result is in `dist`.

```
python -m pip install -r requirements.txt
python build.py
```

To run it without building: `python app/main.py`

## Release a new version

Change `VERSION`, commit, then push a matching tag such as `v1.0.1`. GitHub builds and tests every version of the app and publishes them only if all of them pass.

## License

[GPL-3.0](LICENSE). Included programs are listed in [THIRD-PARTY.txt](THIRD-PARTY.txt).
