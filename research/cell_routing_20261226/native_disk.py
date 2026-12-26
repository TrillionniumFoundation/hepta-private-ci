"""Reconstitute the compact process reports from the agreed panels and observed timings."""
from hashlib import sha256
import json
from pathlib import Path

ORDER = ("trials","n","confusion","accepted","credited","revoked","change","retained",
         "bytes","trace","head","dataset")
MEDIA = [("tmpfs",1), ("tmpfs",2), ("ext4",1), ("ext4",1)]


def check(baseline, runs):
    if sha256(baseline).hexdigest() != runs["baseline"]:
        raise ValueError("changed reference")
    public = json.loads(baseline)
    if [(r["medium"], r["device"]) for r in runs["runs"]] != MEDIA:
        raise ValueError("order")
    for j,r in enumerate(runs["runs"]):
        raw = {}
        for d, elapsed in zip(("airline","retail"),r["ns"],strict=True):
            rec = public[d]
            if type(elapsed) is not int or elapsed <= 0 or (j<2 and elapsed != rec["ns"][j]):
                raise ValueError("timing")
            panels = []
            for p in rec["panels"]:
                if set(p) != set(ORDER):
                    raise ValueError("payload")
                out = {k:p[k] for k in ORDER}
                out["bytes"] = {k:p["bytes"][k] for k in ("journal","witness","control")}
                panels.append(out)
            raw[d] = dict(ns=elapsed,panels=panels,decisions=rec["decisions"])
        body = json.dumps(raw,separators=(",",":")).encode()
        if sha256(body).hexdigest() != r["raw_sha256"]:
            raise ValueError("non-timing drift")
    return len(runs["runs"])


if __name__=="__main__":
    here = Path(__file__).resolve().parent
    print(check((here/"native_life.json").read_bytes(),json.loads((here/"native_disk.json").read_bytes())))
