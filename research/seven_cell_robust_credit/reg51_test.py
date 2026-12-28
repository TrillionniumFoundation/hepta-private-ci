"""Compare hull slopes, ties and breakpoints to direct evaluation and the locked deployment arithmetic."""
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path
import random
import sys

from lineage_source import check,digest,wire
from reg51_exact import Profile,partitions,floors
from reg50_score import PEERS,SECONDARY


def direct(rows):
    points={Fraction()}
    for (a,b,i,t),(c,d,j,u) in combinations(rows,2):
        if a!=c:
            z=Fraction(d-b,a-c)
            if z>=0:
                points.add(z)
    weights=sorted(points)
    probes=weights+[(x+y)/2 for x,y in zip(weights,weights[1:])]+[weights[-1]+1]
    profile=Profile(rows,lambda j,t:j)
    for x in probes:
        entries=[(x.numerator*a+x.denominator*b,j) for a,b,j,t in rows]
        v=min(entries)[0]
        hits=[j for z,j in entries if z==v]
        check(profile.read(x)==(min(hits),min(hits),max(hits)))
    check(all(x in points for x in profile.knots))
    return len(probes)


def test():
    rng=random.Random(631260)
    cases=[[(6,0),(3,3),(2,4),(0,6),(3,3),(7,0)],[(3,1),(2,1),(0,1),(0,2)],[(1,0)]*4]
    for i in range(700):
        cases.append([(rng.randrange(8),rng.randrange(13)) for _ in range(1+rng.randrange(16))])
    count=sum(direct([(m,b,i,0) for i,(m,b) in enumerate(v)]) for v in cases)
    half=Profile([(1,0,0,0),(0,1,0,1)],lambda j,t:t)
    zero=Profile([(0,9,0,t) for t in range(1025)],lambda j,t:t)
    check(half.read(Fraction(1))==(1,0,1) and zero.read(Fraction(0))==(0,0,1024))
    check([x for x,p in partitions([half,zero])]==[0,Fraction(1,2),1,2])
    return dict(random_and_ties=len(cases),direct=count)


def run():
    result=test()
    def load(name,expected):
        data=json.loads(Path(name).read_bytes())
        check(digest(data)==expected)
        return data
    lines=load("reg51_exact.json","9ca52f4ea1358beed400aaddc677096d667a04b61c828aba350a96284d233a78")
    frozen=load("reg50_results.json","6f21426444b828b022d3f04cc788433ad1a3f323f51a886efd0abd57d0c5e73c")
    rows=load("reg50_rows.json","6a8a81f0bd42bb12cc3640a1159c5b93a6410e5b3093ed47f29d409573e687fc")
    trial=lines["certificates"]
    result["points"]=sum(x[0] for v in trial.values() for x in v.values())
    result["segments"]=sum(x[1] for v in trial.values() for x in v.values())
    for tag,baseline in (("four","sensitivity"),("six","comparison")):
        result[tag]={}
        for g in ("2","3","4"):
            group=[r for r in rows if (tag=="six" or r["site"] in PEERS) and str(r["g"])==g]
            fixed=frozen[baseline]["stages"][g]
            check(len(group)==(4 if tag=="four" else 6))
            by={}
            for k in SECONDARY:
                actual=[r["loss"][k]-r["loss"]["new"] for r in group]
                check(floors(actual)==min(fixed["delta"][k],fixed["worst"][k])==lines[tag][g]["one"][g][k])
                margins={}
                for r in group:
                    s=r["site"]
                    margins[s]=r["loss"][k]-trial[s+g]["new"][2]
                by[k]={"best":margins,"floor":floors(list(margins.values()))}
            result[tag][g]=by
            check(lines[tag][g]["best"]["fixed"][0]<=min(v["floor"] for v in by.values()))
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
