"""Runtime and frozen table locations."""
from pathlib import Path
import hashlib
import json
import sys

D = Path(__file__).resolve().parent
E = D.parent.parent / "engine"
WORK = E.parent / "work"
SCRATCH = WORK / "entry_hia31"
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
    data = json.dumps(content, sort_keys=True, allow_nan=False, separators=(",",":"))+"\n"
    p = D / name
    if p.exists():
        check(p.read_text()==data, name)
    else:
        with p.open("x") as fp:
            fp.write(data)
    print(name, sha(data.encode()), flush=True)


check(np.__version__=="2.3.5")

PREVIOUS = E/"joint_renewal_hia"
REVIEW = "379e910fe4c1c798ca67ca1bbd91a4afe1c4ef4559d24cb1b730de568f1e7394"
PLAN = "19adc28a11f48494b6aec26d73e9e46b97a563b367961c5946927bfd9b8ac1ef"


def bind():
    manifest = PREVIOUS/"REVIEW.sha256"
    pinned(manifest,REVIEW)
    for line in manifest.read_text().splitlines():
        digest,name = line.split("  ")
        p = PREVIOUS/name
        check(p.parent==PREVIOUS and not p.is_symlink())
        pinned(p,digest)
    pinned(E/"joint_entry_hia/PLAN_ZH.md",PLAN)


bind()
sys.path.insert(0,str(PREVIOUS))
from age_oracle import Bridge,exact_step,dot
check(Path(sys.modules["age_oracle"].__file__).resolve()==PREVIOUS/"age_oracle.py")
