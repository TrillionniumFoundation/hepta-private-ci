"""Read just one split from the pinned ABCD archive. No raw output."""
import gzip
import json
import os
import re
import subprocess as sp

REV = "6b8700ce67c6b37b062dd7a60abc76d7ef832a97"
OID = "c6fecb3aed30309ca3456ed93a0a19c98cade1a4"


def need(ok,why):
    if not ok:
        raise ValueError(why)


def split(which):
    need(which in ("train","test"),"reserved partition")
    git = ["git","--no-lazy-fetch","-C",os.environ["ABC45"]]
    ref = REV+":data/abcd_v1.1.json.gz"
    need(sp.check_output(git+["rev-parse",ref]).strip().decode()==OID,"archive")
    raw = gzip.decompress(sp.check_output(git+["cat-file","blob",ref])).strip()
    need(raw.startswith(b"{") and raw.endswith(b"}"),"container")
    hits = list(re.finditer(rb'(?<!\\)"(train|dev|test)"\s*:\s*(?=\[)',raw))
    keys = [m[1].decode() for m in hits]
    need(len(keys)==3 and set(keys)=={"train","dev","test"},"keys")
    i = keys.index(which)
    lim = hits[i+1].start() if i<2 else len(raw)-1
    data = raw[hits[i].end():lim].strip()
    if i<2:
        need(data.endswith(b","),"separator")
        data = data[:-1].strip()
    need(data.startswith(b"[") and data.endswith(b"]"),"array")
    return json.loads(data)
