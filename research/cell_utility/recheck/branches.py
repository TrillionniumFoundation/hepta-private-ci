"""Snapshot summaries for two ls-remote outputs. Only changed heads appear by name."""
import hashlib
import json
from pathlib import Path
import re
import sys


def heads(rows):
    out = {}
    for line in rows.splitlines():
        value,ref = line.split('\t',1)
        if not ref.startswith("refs/heads/"):
            continue
        name = ref[11:]
        if name in out or not name or re.fullmatch("[0-9a-f]{40}",value) is None:
            raise ValueError('invalid remote branch listing')
        out[name] = value
    if not out.get("main"):
        raise ValueError("main missing")
    return out


def describe(index):
    rows = ''.join(f'{key}\t{index[key]}\n' for key in sorted(index))
    return dict(count=len(index),sha256=hashlib.sha256(rows.encode()).hexdigest())


def changes(before,after):
    return dict(before=describe(before),after=describe(after),
                delta={k:[before.get(k),after.get(k)] for k in sorted(before.keys()|after.keys())
                       if before.get(k)!=after.get(k)})


if __name__=='__main__':
    def read(k,ending):
        return heads(Path(sys.argv[1],k+ending).read_text())
    result = {k:changes(read(k,sys.argv[2]),read(k,sys.argv[3]))
              for k in ("hepta-private-ci","Trillionnium-Chain")}
    print(json.dumps(result,indent=2,sort_keys=True))
