"""Post-measurement lower envelope for five fixed codec policies."""
from fractions import Fraction as F
from itertools import combinations
from prefix import encoded
from ..direct_repeated.study import serialize
from .report import read
from .codec import MODES


def ranges(panel,timing,scenario,n):
    cost = {}
    for mode,item in panel["rules"]["state_normal"]["modes"].items():
        size = n*item["warm"]+item["setup"]
        cpu = n*timing["modes"][mode]["combined"]["median_ns"]["cpu"]
        if mode in ("patch","patch_zlib","mixed"):
            if scenario in ("ready","cold"):
                cpu += 4*timing["index"]["median_ns"]["cpu"]
            if scenario=="cold":
                size += panel["database_bytes"]
                cpu += timing["load"]["median_ns"]["cpu"]
        cost[mode] = (size,cpu)
    candidates = {F(0)}
    for (a,c),(b,d) in combinations(cost.values(),2):
        if d!=c:
            speed = F((a-b)*10**9,d-c)
            if speed>0:
                candidates.add(speed)
    cuts = sorted(candidates)
    result = []
    for i,x in enumerate(cuts):
        v = (x+cuts[i+1])/2 if i<len(cuts)-1 else x+1
        choice = min(MODES,key=lambda m:cost[m][0]*10**9+v*cost[m][1])
        if not result or result[-1]["winner"]!=choice:
            result.append(dict(above=x,winner=choice))
    return result


def make():
    payload,timings = read()
    return {d:{s:{n:ranges(panel,timings[d],s,n) for n in (1,10,100)} for s in ("warm","ready","cold")}
            for d,panel in payload.items()}


if __name__=="__main__":
    print(encoded(serialize(make())).decode())
