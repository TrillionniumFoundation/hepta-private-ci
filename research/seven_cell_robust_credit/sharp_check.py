"""Exhaust small universes and test boundary and open-world receipts in the compiled HIA."""
from collections import Counter,defaultdict
from pathlib import Path
import json
from random import Random
import sys

from sharp import FREE,INVALID,Kernel,LOCK,NONE,check,reference,witness
from sense_prepare import HERE,digest,dump,pin


def raw(a,b):
    size = a.bit_count()+b.bit_count()
    return (10000*(size-(a^b).bit_count()))//size if size else 10000


def small(api,stats):
    result = []
    for n in range(8):
        opts = range(1<<n)
        scores = [[raw(a,y) for y in opts] for a in opts]
        for a in opts:
            bins = defaultdict(list)
            for y in opts:
                bins[scores[a][y]].append(y)
            for r,choices in bins.items():
                for b in opts:
                    known = [scores[b][y] for y in choices]
                    pair = api.assess(n,a,b,r)
                    check([t[0] for t in pair]==[min(known),max(known)],"all subsets")
                    stats["triples"] += len(known)
                    stats["bands"] += 1
                    stats["singletons"] += int(min(known)==max(known))
                    stats["gapped"] += int(max(known)-min(known)+1>len(set(known)))
                    if n<=5:
                        for t in pair:
                            witness(n,a,b,t,r)
                            stats["witness"] += 1
            result.append(pin(dump(dict(bins))))
    return pin(dump(result))


def limits(api,stats):
    # For every action size and hit count in a 12-tool menu, enumerate all target sizes.
    for a in range(13):
        for h in range(a+1):
            allowed = defaultdict(list)
            for k in range(h,12-a+h+1):
                allowed[reference(a,k,h)].append(k)
            for r in range(10001):
                observed = api.sizes(12,a,h,r)
                if r in allowed:
                    check(list(range(observed[0],observed[1]+1))==allowed[r],"all sizes")
                else:
                    check(observed is None,"impossible")
                stats["sizes"] += 1
    negative = [
        ("sizes",FREE+1,1,0,0),("sizes",2,3,1,0),("sizes",2,1,2,0),("sizes",1,1,0,10001),
        ("sizes",15,13,0,0),("band",1,1,1,0,1,1),("band",1,1,1,1,1,0),
        ("band",10,2,1,2,5,1),("band",13,13,1,1,1,1),("band",2,1,2,1,3,1),
        ("band",2,1,2,1,1,2),("band",INVALID,INVALID,INVALID,INVALID,INVALID,INVALID),
        ("score",13,1,0),("score",1,FREE+1,0),("score",0,1,1),("score",2,1,2)]
    check(all(api.call(*test)==INVALID for test in negative),"domain")
    check(api.call("sizes",0,0,0,0)==NONE,"inconsistent")
    stats["invalid"] = len(negative)
    for args in [(0,0,0,0),(2,1,1,7),(3,0,2,1),(2,4,1,0),(1,-1,0,5),(FREE+1,0,0,1)]:
        try:
            api.assess(*args)
        except ValueError:
            stats["rejected"] += 1
        else:
            raise ValueError("unrejected receipt")


def large(api,stats):
    rng = Random(120925)
    for n in (13,16,23,80,4096,FREE):
        for _ in range(150):
            a = rng.randrange(4096)
            b = rng.randrange(4096)
            y = rng.randrange(4096)
            k = rng.choice([y.bit_count(),n-12+y.bit_count(),rng.randrange(n-11)+y.bit_count()])
            h = (a&y).bit_count()
            r = reference(a.bit_count(),k,h)
            alternative = reference(b.bit_count(),k,(b&y).bit_count())
            lo,hi = api.assess(n,a,b,r)
            check(lo[0]<=alternative<=hi[0],"true interval")
            for cell in (lo,hi):
                witness(n,a,b,cell,r)
                stats["witness"] += 1
            stats["large"] += 1
    # Rounded zero can mean an overlap with a huge target, even for a subset.
    check(api.interval(FREE,3,1,0)==(0,1) and api.interval(2,3,1,0)==(0,0),"rounding edge")
    check(api.interval(2,1,0,0)==(0,10000) and api.interval(1,1,0,0)==(10000,10000),"unknown outside")
    check(api.interval(FREE,0,0,10000)==(10000,10000),"empty both")
    check(api.interval(12,4095,4095,10000)==(10000,10000),"same")
    stats["edges"] = 6


def test(image):
    api = Kernel(image)
    try:
        stats = Counter()
        proof = small(api,stats)
        limits(api,stats)
        large(api,stats)
        return dict(checks=stats,counts=api.counts,small=proof,kernel=LOCK,
                    code={k:digest(HERE/k) for k in ("sharp.py","sharp_check.py","sharp_cells.hepta",
                                                       "sharp_build.sh","quarter_bare.py")})
    finally:
        api.close()


if __name__=="__main__":
    print(json.dumps(test(Path(sys.argv[1])),sort_keys=True,indent=2))
