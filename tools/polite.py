"""The one way the tools download from AniiDex.

AniiDex's owner allowed scraping the site for this guide on two terms (email, Sep 2026):
  - player profile pages are excluded,
  - keep the request rate low.
So every AniiDex request goes through get(): profile-looking URLs are refused outright, and requests are
spaced at least GAP seconds apart, one at a time. Files already downloaded are never fetched again.
"""
import json
import re
import subprocess
import threading
import time
from pathlib import Path

GAP = 1.5  # seconds between AniiDex requests
UA = "Mozilla/5.0 (AniiGuide fan project; low-rate, with the owner's permission)"
PROFILE = re.compile(r"aniidex\.com/(?:[a-z]{2}/)?(?:players?|profiles?|users?|u|trainers?|accounts?)(?:/|$)", re.I)
_lock = threading.Lock()
_last = [0.0]
MISS = Path(__file__).resolve().parent / "cache" / "missing.json"  # urls that answered "not there", retried after RETRY_DAYS
RETRY_DAYS = 3


def _missing():
    try:
        return json.loads(MISS.read_text())
    except (OSError, ValueError):
        return {}


def is_aniidex(url):
    return "aniidex.com" in url


def get(url, dest, extra=(), min_size=400):
    """Download url to dest (cached). Returns True when dest exists afterwards."""
    dest = Path(dest)
    if dest.exists() and dest.stat().st_size >= min_size:
        return True
    if PROFILE.search(url):
        raise ValueError(f"refusing an AniiDex player profile page: {url}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if time.time() - _missing().get(url, 0) < RETRY_DAYS * 86400:
        return False  # asked recently and it was not there: do not ask again every run
    with _lock:  # one request at a time, spaced out
        if is_aniidex(url):
            wait = _last[0] + GAP - time.time()
            if wait > 0:
                time.sleep(wait)
        subprocess.run(["curl", "-s", "-f", "-L", "-g", "-A", UA, *extra, "-o", str(dest), url])
        if is_aniidex(url):
            _last[0] = time.time()
    ok = dest.exists() and dest.stat().st_size >= min_size  # small files (tiny JS chunks) pass min_size=1
    if not ok and dest.exists():
        dest.unlink()
    if not ok and is_aniidex(url):
        with _lock:
            m = _missing()
            m[url] = time.time()
            MISS.write_text(json.dumps(m))
    return ok
