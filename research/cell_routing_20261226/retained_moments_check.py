"""Check every retained subset and show why the result cannot cover all kernels."""
from fractions import Fraction as Q
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SIZES = (16,64,256)
SCALES = ("language","column")
ORDERS = ("tree","reverse","stream")
ERRORS = ("center","scale","weight","residual","prediction")
PLAN = "e03e15cc6b9692349702c12bba2cf3e75dfb6d5b"


def need(test):
    if not test:
        raise ValueError("invalid retained moments record")


def finite(x):
    return math.isfinite(x) and x>=0


def read(name):
    return json.loads((ROOT/name).read_bytes())


def counterexample():
    def result(a,b):
        x = (a,-a,b,-b)
        raw = [sum(v**k for v in x) for k in (0,1,2)]
        phi = [v/(1+v*v) for v in x]
        gram = sum(v*v for v in phi)
        rhs = sum(u*v for u,v in zip(x,phi,strict=True))
        w = rhs/(gram+len(x)*Q(1,1000))
        return raw,gram,rhs,w
    left = result(Q(1),Q(3))
    right = result(Q(9,5),Q(13,5))
    need(left[0]==right[0]==[4,0,20] and left[-1]!=right[-1])
    return dict(moments=[int(v) for v in left[0]],
                left=[str(v) for v in left[1:]],right=[str(v) for v in right[1:]])


def check(data):
    need(data["plan"]==PLAN and data["empty_rejected"] is True)
    need(data["active"] is False and data["settlement"] is False)
    need(data["source"]==sha256((ROOT/"retained_moments.py").read_bytes()).hexdigest())
    need(data["meta"]==read("matched_content.json")["meta"])
    expected = list(product(SIZES,range(1,16),SCALES))
    rows = data["rows"]
    need([(r["n"],r["keep"],r["scheme"]) for r in rows]==expected)
    for e in rows:
        need(e["retained"]==e["n"]*e["keep"].bit_count()//4)
        need(e["hidden"]==256*28*29 and 0<=e["stale_count"]<=e["hidden"])
        need(finite(e["stale_max"]) and (e["stale_max"]>1e-10)==(e["stale_count"]>0))
        need(e["keep"]!=15 or e["stale_max"]==0)
        need(set(e["orders"])==set(ORDERS))
        for d in e["orders"].values():
            need(set(d)==set(ERRORS)|{"beyond"})
            need(all(finite(d[k]) for k in ERRORS))
            need(0<=d["beyond"]<=e["hidden"] and (d["prediction"]>1e-8)==(d["beyond"]>0))
    layout = data["layout"]
    need([(v["n"],v["scheme"]) for v in layout]==list(product(SIZES,SCALES)))
    for v in layout:
        need(v["old_stride"]==[120,30,1] and v["new_stride"]==[116,29,1])
        need(finite(v["old_gap"]) and v["new_gap"]==0)
    exams = [s for e in rows for s in e["orders"].values()]
    wide = {k:max(d[k] for d in exams) for k in ERRORS}
    cases = [e for e in rows if e["keep"]!=15]
    by_size = []
    for n,scheme in product(SIZES,SCALES):
        selected = [e for e in cases if e["n"]==n and e["scheme"]==scheme]
        by_size.append(dict(n=n,scale=scheme,raw_bytes_per_shard=n//4*116*8,
            stale_max=max(e["stale_max"] for e in selected),
            changed=sum(e["stale_count"] for e in selected),
            hidden=sum(e["hidden"] for e in selected),
            worst=max(d["prediction"] for e in selected for d in e["orders"].values())))
    return dict(maxima=wide,comparisons=len(exams),subsets=len(rows),
                hidden_checks=sum(e["hidden"] for e in rows)*len(ORDERS),
                failures=sum(d["beyond"] for d in exams),dropped_cases=len(cases),
                changed=sum(e["stale_count"] for e in cases),
                tested=sum(e["hidden"] for e in cases),
                dense_bytes=8*(1+116+116*116),triangular_bytes=8*(1+116+116*117//2),
                per_size=by_size,counterexample=counterexample(),
                largest_unpacked_gap=max(e["old_gap"] for e in layout))


if __name__=="__main__":
    print(json.dumps(check(read("retained_moments.json")),sort_keys=True,
                     separators=(",",":"),allow_nan=False))
