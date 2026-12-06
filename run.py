"""Run the prototype.

    python3 run.py

Opens http://127.0.0.1:8011 in the browser. Python 3.9 or newer; nothing to install.
"""
from __future__ import annotations

import argparse
import sys
import threading
import webbrowser

if sys.version_info < (3, 9):
    sys.exit("Python 3.9 or newer is needed. You have " + sys.version.split()[0] + ".")

from delivo.server import serve  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="Delivo order-drop card: prototype server")
    ap.add_argument("--port", type=int, default=8011)
    ap.add_argument("--no-browser", action="store_true", help="do not open a browser tab")
    args = ap.parse_args()

    print("Loading the data pack (about 3 seconds)…", flush=True)
    try:
        httpd = serve(args.port)
    except OSError as err:
        sys.exit(f"Port {args.port} is busy ({err}). Try: python3 run.py --port 8012")
    url = f"http://127.0.0.1:{args.port}"
    print(f"Ready: {url}\nStop with Ctrl+C.", flush=True)
    if not args.no_browser:
        threading.Timer(0.4, webbrowser.open, args=(url,)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
