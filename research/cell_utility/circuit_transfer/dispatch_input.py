"""Recover phase-separated, public-only per-device input payloads."""
import base64
import json
from pathlib import Path
import sys
import zlib

import dispatch_worker as w


def split(source,target):
    target.mkdir(exist_ok=True)
    for slot in range(4):
        text = (source/f"input{slot}").read_text("ascii").strip()
        orig = json.loads(zlib.decompress(base64.b64decode(text,validate=True)))
        for phase in ("learn","serve"):
            items = [a for a in orig if (a[0][2]==0)==(phase=="learn")]
            blob = base64.b64encode(zlib.compress(w.wire(items),9))
            w.check(w.receive(blob,slot,phase)==items)
            (target/(phase+str(slot))).write_bytes(blob)


if __name__=="__main__":
    split(*map(Path,sys.argv[1:]))
