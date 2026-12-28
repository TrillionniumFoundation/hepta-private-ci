"""Verify archived assignments by subsets and factorial rank without enumerating permutations."""
from hashlib import sha256
from pathlib import Path
import sys,json,math
from reg120_test import PINS,replay
from lineage_source import check,wire

Q=1<<24


def best_set(g):
    n=len(g)
    check(1<=n<=4 and all(len(r)==4 and all(type(p) is int and 0<=p<=Q for p in r) for r in g))
    # Masks are positions in the 24-way lexicographic order. As the prefix grows,
    # skip a factorial-size block for every unused, smaller column.
    live={0:(0,1)}
    for i in range(n):
        next_layer={}
        block=math.factorial(3-i)
        for used,(score,mask) in live.items():
            skip=0
            for j in range(n):
                bit=1<<j
                if used&bit:
                    continue
                key=used|bit
                q=score+g[i][j]
                old,ties=next_layer.get(key,(-1,0))
                if q>=old:
                    next_layer[key]=(q,(ties if q==old else 0)|(mask<<skip))
                skip+=block
        live=next_layer
    value,mask=live[(1<<n)-1]
    rank=(mask&-mask).bit_length()-1
    cols=list(range(4))
    decision=[]
    for i in range(n):
        j,rank=divmod(rank,math.factorial(3-i))
        decision.append(cols.pop(j))
    check(rank==0 and sorted(decision)==list(range(n)) and 0<mask<Q)
    return value,mask,tuple(decision)


class Independent:
    def solve(self,group):
        return best_set(group)


def read(name):
    raw=Path("reg120_"+name+".json").read_bytes()
    x=json.loads(raw)
    check(raw==wire(x))
    return x


def audit():
    native=read("test")
    history=replay(Independent())
    check(history==native["history"])
    clock=read("clock")
    check(sorted(PINS)==sorted(clock))
    totals={}
    for tag,item in clock.items():
        check(item["exit"]==0 and item["sha"]==PINS[tag])
        check(item["size"]==Path("reg112_"+tag+".json").stat().st_size)
        check(item["stderr"]==0 and item["within"] and item["cpu_us"]<=30_000_000 and item["rss_kib"]<=1572864)
        h=history["methods"][tag]
        check(item["assignments"]==h["panel_groups"]+h["B_groups"])
        check(h["panel_rows"]==h["published_choices"]==424 and h["B_rows"]==item["b_count"]//4)
        for key,value in h.items():
            totals[key]=totals.get(key,0)+value
    check(totals["B_groups"]+totals["panel_groups"]==native["historical_calls"])
    return dict(transcript=history["transcript"],counts=totals,
                bytes_identical=len(clock),mix_calls=sum(x["native"] for x in clock.values()),
                assignment_calls=native["historical_calls"],cpu_us=sum(x["cpu_us"] for x in clock.values()),
                max_rss_kib=max(x["rss_kib"] for x in clock.values()))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(audit()))
