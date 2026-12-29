"""Check independent extremizers and re-enclose 20 mixture values using decimal intervals."""
from collections import Counter
from decimal import Context,Decimal,ROUND_CEILING,ROUND_FLOOR
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json
import sys


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def fill(mean,s,n):
    # Start at the vector of per-coordinate minima. Move the largest entry
    # with space first. No calculation of the maximum negative mass.
    if s is None:
        limits = [(0,1)]*n
    else:
        limits = ([(0,2)]*s["positive"]+[(-2,0)]*s["negative"]+
                  [(0,0)]*s["zero"])
    residual = mean*n-sum(lo for lo,_ in limits)
    result = Counter()
    for lo,hi in limits:
        d = min(residual,hi-lo)
        result[lo+d] += 1
        residual -= d
        check(0<=d<=hi-lo,"range")
    check(len(limits)==n and residual==0,"total")
    return dict(result)


def enclosure(atoms,u,grid,lower,scale,rounding):
    c = Context(prec=78,rounding=rounding,Emin=-999999,Emax=999999)
    value = Decimal(0)
    for bet in grid:
        product = Decimal(1)
        for x,count in atoms.items():
            r = 1+bet*(x-u)/(u-lower)
            step = c.divide(Decimal(r.numerator),Decimal(r.denominator))
            while count:
                if count%2:
                    product = c.multiply(product,step)
                count //= 2
                if count:
                    step = c.multiply(step,step)
        value = c.add(value,product)
    return int(c.divide(c.multiply(value,Decimal(scale)),Decimal(len(grid))))


def verify(data,raw):
    check(sha256(raw).hexdigest()=="b48097b623cdc5a3d7cb9615b15623e15817dd926cd83b153435d7f1e907bda4",
          "source")
    stats = json.loads(raw)
    n = stats["count"]
    signs = {row["proposal"]:row["sign_counts"] for row in stats["quality"]}
    check(n==data["n"] and data["grid"]==10**8 and data["e_scale"]==10**12 and
          data["threshold"]==10**4 and not data["production_eligible"] and
          data["new_worlds"]==data["new_training"]==data["original_216_passed"]==0,"scope")
    got = set()
    report = data["coordinates"]
    for obs in stats["coordinates"]:
        name,law = obs["coordinate"],obs["law"]
        x = report[name][law]
        s = None if name=="tail" else signs[name][law]
        mean = F(obs["empirical_mean"])
        check(x["signs"]==s and mean==F(x["mean"]),"summary")
        shape = fill(mean,s,n)
        check([[str(k),m] for k,m in sorted(shape.items())]==x["limiting_atoms"],"shape")
        a = 0 if s is None else -2
        bets = tuple(map(F,obs["bet_fractions"]))
        left,right = F(x["lower"]),F(x["next"])
        check(left*10**8%1==0 and right-left==F(1,10**8) and a<left<right<(1 if s is None else 2),
              "grid")
        for i,u in enumerate((left,right)):
            p,q = (enclosure(shape,u,bets,a,10**12,c) for c in (ROUND_FLOOR,ROUND_CEILING))
            check(p==q==x["e_scaled"][i] and (p>=10**16)==(i==0),"crossing")
        got.add((name,law))
    check(got=={(k,l) for k,v in report.items() for l in v} and len(got)==10,"coverage")
    lower = {k:min(F(x["lower"]) for x in v.values()) for k,v in report.items()}
    check(data["min_by_law"]=={k:str(x) for k,x in lower.items()} and
          data["equal_mean"]=={k:str(x/2) for k,x in lower.items() if x>0 and k in signs},"floors")
    return dict(coordinates=len(got),crossing_values=2*len(got),precision=78,
                scaled_agree=True,source_count=n)


if __name__=="__main__":
    here = Path(__file__).resolve().parent
    root = Path(sys.argv[1]) if len(sys.argv)>1 else here.parent/"wsp_continuation_20261226_29b5"/"root_terminal_32768"
    print(json.dumps(verify(json.loads((here/"root_envelope.json").read_bytes()),
                            (root/"STATISTICS.public.json").read_bytes()),sort_keys=True))
