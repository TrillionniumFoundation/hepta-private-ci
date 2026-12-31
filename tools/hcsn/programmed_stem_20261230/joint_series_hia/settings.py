"""Runtime and frozen table locations."""
from pathlib import Path
import hashlib
import json
import sys

D = Path(__file__).resolve().parent
E = D.parent.parent / "engine"
WORK = E.parent / "work"
SCRATCH = WORK / "joint_series_hia"
sys.path[:0] = [str(E/"joint_fact_memory"),str(WORK/"np")]
import numpy as np

def check(condition, detail="invariant"):
    if not condition:
        raise ValueError(detail)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def pinned(p, expected):
    check(sha(p.read_bytes()) == expected, p.name)


def save(name, content):
    data = json.dumps(content, sort_keys=True, allow_nan=False, indent=1)+"\n"
    p = D / name
    if p.exists():
        check(p.read_text()==data, name)
    else:
        with p.open("x") as fp:
            fp.write(data)
    print(name, sha(data.encode()), flush=True)


check(np.__version__=="2.3.5")
