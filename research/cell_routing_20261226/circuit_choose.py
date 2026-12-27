"""Learn directed view-to-tool connections solely from previously closed training windows."""
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

from four_audit import check_endpoints,replay
from open_decoder import body,require

FOUR = tuple(range(4))
MENU = tuple(m for m in range(1,16) if m.bit_count()<=2)
OPTIONS = tuple(product(MENU,repeat=4))
DENSE = (15,)*4
NONE = (0,)*4
FIXED = (3,)*4


def size(route):
    return sum(v.bit_count() for v in route)


def decision(rows,route):
    return sum((sum(rows[j][k] for j in FOUR if route[k]>>j&1)>0)<<k for k in FOUR)


def bits(rows,targets,windows):
    # One bit per training sample. No target or previous action enters the four source features.
    require(len(rows)==len(targets)==64 and len(windows)==3,"selection panel")
    out = {}
    for k in FOUR:
        for m in MENU:
            out[k,m] = sum((int(sum(row[j][k] for j in FOUR if m>>j&1)>0)==(targets[i]>>k&1))<<i
                           for i,row in enumerate(rows))
    return out


def route_table(rows,targets):
    require(len(rows)==len(targets)==64 and all(type(v) is int and 0<=v<16 for v in targets),"training")
    windows = [sum((targets[i]!=0)<<i for i in range(j,j+16)) for j in (16,32,48)]
    good = bits(rows,targets,windows)
    table = {}
    for route in OPTIONS:
        correctness = good[0,route[0]]&good[1,route[1]]&good[2,route[2]]&good[3,route[3]]
        table[route] = tuple((correctness&mask).bit_count() for mask in windows)
    return tuple(v.bit_count() for v in windows),table


def select(counts,table,shared=False,robust=True):
    n = sum(counts)
    if n==0:
        return dict(route=NONE,window_hits=[0]*3,whole="0",worst="0",transfers=0)
    high = None
    winner = None
    for route,hits in table.items():
        if shared and len(set(route))>1:
            continue
        number = size(route)
        total = sum(hits)
        whole = Fraction(100*total,n)-number
        worst = min([whole]+[Fraction(100*(total-v),n-m)-number
                             for v,m in zip(hits,counts,strict=True) if n>m])
        rank = (worst if robust else whole,whole,-number,tuple(-t for t in route))
        if high is None or rank>high:
            high = rank
            winner = dict(route=route,window_hits=hits,whole=str(whole),worst=str(worst),transfers=number)
    return winner


def choose(rows,targets):
    counts,table = route_table(rows,targets)
    return dict(counts=counts,admitted=sum(counts),
                before=sha256(body([rows,targets])).hexdigest(),
                primary=select(counts,table),shared=select(counts,table,True),
                simple=select(counts,table,False,False))


def panel(frames,results,mode):
    check_endpoints(frames,results)
    all_scores = [replay(p,r,mode)[0] for p,r in zip(frames,results,strict=True)]
    rows = [[[all_scores[i][j][k] for j in FOUR] for i in FOUR] for k in range(64)]
    targets = [s or q for s,q in frames[0]["train"][mode]]
    return rows,targets


def initial(frames,results):
    pairs = {}
    for mode in ("script","single"):
        pairs[mode] = panel(frames,results,mode)
    lock = {mode:choose(*v) for mode,v in pairs.items()}
    # A negative control for withdrawal. Keep old predictions after erasing only the source labels.
    lock["stale"] = choose(pairs["script"][0],pairs["single"][1])
    return lock


if __name__=="__main__":
    inputs,folder,prefix = sys.argv[1:]
    frames = [json.loads((Path(inputs)/f"input_{j}.json").read_bytes()) for j in FOUR]
    results = [json.loads((Path(folder)/f"{prefix}_{j}.json").read_bytes()) for j in FOUR]
    print(body(initial(frames,results)).decode())
