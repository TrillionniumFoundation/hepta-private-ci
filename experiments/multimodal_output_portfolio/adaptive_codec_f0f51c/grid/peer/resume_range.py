"""Restart an interrupted public GRID member at the next unread byte."""

import http.client
import re
import time
import urllib.error
import urllib.request


def read_range(url, extent, *, open_url=urllib.request.urlopen, pause=time.sleep):
    lo, hi, total = extent
    if not re.fullmatch(
        r"https://zenodo\.org/api/records/3625687/files/"
        r"(?:s[0-9]{1,2}|audio_25k|alignments)\.zip/content",
        url,
    ):
        raise ValueError("unexpected source")
    if not 0 <= lo < hi <= total or hi - lo > 24 * 2**20:
        raise ValueError("extent")
    data = bytearray()
    retry = 0
    interruptions = 0
    while lo + len(data) < hi:
        start = lo + len(data)
        req = urllib.request.Request(
            url,
            headers={
                "Range": f"bytes={start}-{hi - 1}",
                "Accept-Encoding": "identity",
            },
        )
        backoff = 0
        try:
            with open_url(req, timeout=100) as r:
                if (
                    r.status != 206
                    or r.headers.get("Content-Range") != f"bytes {start}-{hi-1}/{total}"
                    or r.headers.get("Content-Encoding", "identity") != "identity"
                ):
                    raise ValueError("range or representation changed")
                while lo + len(data) < hi:
                    chunk = r.read1(min(2**16, hi - lo - len(data)))
                    if not chunk:
                        raise OSError("early EOF")
                    data.extend(chunk)
                if r.read(1) or lo + len(data) != hi:
                    raise ValueError("long response")
                return bytes(data)
        except urllib.error.HTTPError as err:
            if err.code not in (429, 500, 502, 503, 504):
                raise
            backoff = int(err.headers.get("Retry-After", "15"))
        except (http.client.IncompleteRead, OSError, TimeoutError):
            pass
        # A stream error after the requested bytes does not certify an exact range.
        if lo + len(data) >= hi:
            raise IOError("unverified end")
        interruptions += 1
        retry = retry + 1 if start == lo + len(data) else 0
        if retry >= 6 or interruptions > 24:
            raise IOError("source interrupted")
        print("resume", len(data), "of", hi - lo, flush=True)
        pause(max(backoff, min(2**retry, 32)))
    raise ArithmeticError("empty extent")
