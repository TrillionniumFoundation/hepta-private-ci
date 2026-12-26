"""Evaluate public GRID media on the secondary worker, where PyAV is optional."""

import re
import time
import urllib.error
import urllib.request


def get(url, extent):
    lo, hi, total = extent
    if not re.fullmatch(
        r"https://zenodo\.org/api/records/3625687/files/s[0-9]{1,2}\.zip/content", url
    ):
        raise ValueError("expected GRID speaker recording")
    if not 0 <= lo < hi <= total or hi - lo > 20 * 2**20:
        raise ValueError("range")
    headers = {"Range": f"bytes={lo}-{hi - 1}", "Accept-Encoding": "identity"}
    for i in range(4):
        try:
            with urllib.request.urlopen(
                urllib.request.Request(url, headers=headers), timeout=120
            ) as r:
                if (
                    r.status != 206
                    or r.headers.get("Content-Range") != f"bytes {lo}-{hi - 1}/{total}"
                ):
                    raise ValueError("not an exact member range")
                b = r.read(hi - lo + 1)
                if len(b) != hi - lo:
                    raise OSError("short extent")
                return b
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or i == 3:
                raise
            time.sleep(max(2**i, int(e.headers.get("Retry-After", "10"))))
        except (OSError, TimeoutError):
            if i == 3:
                raise
            time.sleep(2**i)
    raise OSError("unreachable")
