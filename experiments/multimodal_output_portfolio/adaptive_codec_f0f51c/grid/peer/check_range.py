"""Interrupt public-object reads at multiple boundaries. Require byte equality."""

import io
import json

from resume_range import read_range

URL = "https://zenodo.org/api/records/3625687/files/s3.zip/content"


class Fragment(io.BytesIO):
    status = 206


def trial():
    obj = bytes(range(251)) * 801
    lo, hi = 1045, len(obj) - 90
    opened = []
    delays = []

    def serve(req, timeout):
        span = req.get_header("Range")
        i, j = map(int, span[6:].split("-"))
        if j != hi - 1 or req.full_url != URL or timeout <= 0:
            raise AssertionError("request")
        opened.append(i)
        sizes = [0, 517, 2, 0, 66392, 5129, hi]
        payload = Fragment(obj[i : min(hi, i + sizes[len(opened) - 1])])
        payload.headers = {"Content-Range": f"bytes {i}-{j}/{len(obj)}"}
        return payload

    extent = lo, hi, len(obj)
    got = read_range(URL, extent, open_url=serve, pause=delays.append)
    if (
        got != obj[lo:hi]
        or opened != [lo, lo, lo + 517, lo + 519, lo + 519, lo + 66911, lo + 72040]
        or delays != [2, 1, 1, 2, 1, 1]
    ):
        raise AssertionError("resumption")

    def fail(req, timeout):
        f = Fragment(obj[lo : hi + 1])
        f.headers = {"Content-Range": f"bytes {lo}-{hi - 1}/{len(obj)}"}
        if mode == 0:
            f.status = 200
        elif mode == 1:
            f.headers["Content-Encoding"] = "gzip"
        elif mode == 2:
            f.headers["Content-Range"] = f"bytes {lo-1}-{hi-2}/{len(obj)}"
        return f

    rejected = 0
    for mode in range(4):
        try:
            read_range(URL, extent, open_url=fail)
        except ValueError:
            rejected += 1
    if rejected != 4:
        raise AssertionError("status or length")
    return {"exact_bytes": len(got), "interruptions": len(delays), "rejections": rejected}


if __name__ == "__main__":
    print(json.dumps(trial(), sort_keys=True))
