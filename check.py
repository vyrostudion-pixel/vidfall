"""Checks a packaged app that was started with `--serve PORT`."""

import json
import sys
import time
import urllib.request

url = f"http://127.0.0.1:{sys.argv[1]}/api/health"
for attempt in range(60):
    try:
        health = json.load(urllib.request.urlopen(url, timeout=90))
        break
    except OSError as error:
        if hasattr(error, "read"):
            sys.exit(f"FAILED: {error.read().decode()}")
        time.sleep(1)
else:
    sys.exit("FAILED: the app did not start")

print(json.dumps(health, indent=2))
if not (health["mp3"] and health["javascript"] and all("tools" in tool for tool in health["tools"])):
    sys.exit("FAILED: a packaged tool does not work")
print("OK")
