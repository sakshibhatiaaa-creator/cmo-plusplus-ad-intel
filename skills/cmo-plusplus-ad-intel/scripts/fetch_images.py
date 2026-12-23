#!/usr/bin/env python3
"""Download ad images safely on Windows, macOS or Linux. Standard library only.

  fetch_images.py images.json run/img

images.json maps a short name to the image link the scraper returned:
  {"brand-offer": "https://scontent.xx.fbcdn.net/..."}

Only https links on Meta's and LinkedIn's image servers are fetched, redirects
included.
Each file must really be a JPEG, PNG or WebP image, and is capped in size.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request
from urllib.parse import urlsplit

MAX_BYTES, MAX_FILES = 8 * 1024 * 1024, 100
NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,59}")
RESERVED = re.compile(r"(con|prn|aux|nul|com[0-9]|lpt[0-9])")


def allowed(url):
    if not isinstance(url, str) or re.search(r"[\s\x00-\x1f\\]", url):
        return False
    try:
        u = urlsplit(url)
        port = u.port
    except ValueError:
        return False
    host = (u.hostname or "").lower()
    return (u.scheme == "https" and (host.endswith(".fbcdn.net") or host == "media.licdn.com") and port in (None, 443)
            and u.username is None and u.password is None)


def image_type(head):
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


class SameHosts(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl):
            raise urllib.error.URLError("redirect to a host that is not allowed")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print(__doc__)
        return 2
    with open(argv[0], encoding="utf-8") as f:
        items = json.load(f)
    if not isinstance(items, dict) or len(items) > MAX_FILES:
        print("STOP: expected up to %d name: link pairs." % MAX_FILES, file=sys.stderr)
        return 2
    os.makedirs(argv[1], exist_ok=True)
    opener = urllib.request.build_opener(SameHosts())
    failed = 0
    for name, url in items.items():
        try:
            if not NAME.fullmatch(name) or RESERVED.fullmatch(name):
                raise ValueError("bad file name")
            if not allowed(url):
                raise ValueError("link is not on an allowed image server")
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with opener.open(req, timeout=30) as r:
                data = r.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise ValueError("file is too large")
            kind = image_type(data[:16])
            if not kind:
                raise ValueError("not an image (the link may have expired)")
            with open(os.path.join(argv[1], name + "." + kind), "wb") as out:
                out.write(data)
            print("saved   %s.%s" % (name, kind))
        except (ValueError, OSError) as e:
            failed += 1
            print("skipped %r: %s" % (name[:60], e), file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
