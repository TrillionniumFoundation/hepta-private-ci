"""Use the original A/B results. Compare scalar and vector choices exactly."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import sys

from offspring_core import INPUTS
from offspring_rules import load_table
from order_device import select_all
from replay import HERE,digest,same


def menu(order):
    current=0
    out=[0]
    for j in order[:6]:
        current+=1<<j
        out.append(current)
    return out+[255]


def ordinals(cache):
    rows=[]
    for key in INPUTS:
        bills=[F(r["bill"]) for r in load_table(cache,key,"masks")["candidates"]]
        ranks={q:i for i,q in enumerate(sorted(set(bills)))}
        rows.append([ranks[v] for v in bills])
    return rows


def prepare(cache,file):
    ranks=ordinals(cache)
    file.write_text("RANKS="+json.dumps(ranks,separators=(",",":"))+"\n"+(HERE/"order_device.py").read_text())
    receipt=select_all(ranks,False)
    candidates=[menu(x) for x in permutations(range(8))]
    result=[bytes(min(row,key=order.__getitem__) for row in candidates) for order in ranks]
    same(sha256(b"".join(result)).hexdigest(),receipt["output"],"permutation choices")
    return dict(source=digest(file),result=receipt)


if __name__=="__main__":
    print(json.dumps(prepare(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True,indent=2))
