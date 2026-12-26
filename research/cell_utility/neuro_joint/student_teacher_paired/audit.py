"""Integer verification of a two-sided fixed-budget bound for each source."""
from fractions import Fraction as Q
from hashlib import sha256
from math import factorial
from pathlib import Path
import json

HERE=Path(__file__).parent
UNIT=9830400
MAX_LEFT=458
MAX_GAIN=50832
B=MAX_LEFT*MAX_GAIN
COUNT=1572864
G=10**12


def check(value):
    if not value:
        raise ArithmeticError("mismatched pair evidence")


def floor(x):
    return x.numerator*G//x.denominator


def bounds(total,second,n):
    check(isinstance(total,int) and isinstance(second,int) and n>0)
    check(second*n>=total*total and 0<=second<=B*B*n)
    mean=Q(total,n*UNIT)
    penalty=Q(second,2*B*UNIT*n)+Q(14*B,UNIT*n)
    return dict(mean=str(mean),error=str(penalty),low=floor(mean-penalty),high=-floor(-mean-penalty))


def reconcile(rows):
    check(len(rows)==256)
    total=second=count=changed=0
    positive=negative=same=0
    for rec in rows:
        h=rec["changed"]
        check(0<=h<=6144 and rec["up"]+rec["down"]+rec["unchanged"]==6144)
        check(0<=rec["up"]+rec["down"]<=h)
        check(abs(rec["total"])<=B*h and rec["total"]**2<=h*rec["square"]<=B**2*h**2)
        check(0<=rec["square"]<=B**2*(rec["up"]+rec["down"]))
        positive+=rec["up"]
        negative+=rec["down"]
        same+=rec["unchanged"]
        changed+=h
        total+=rec["total"]
        second+=rec["square"]
        count+=6144
    check(count==COUNT and positive+negative+same==count)
    den=2*B*count*UNIT
    center=2*B*total
    width=second+28*B**2
    low=(center-width)*G//den
    high=-((-(center+width)*G)//den)
    check(low*den<=(center-width)*G<(low+1)*den)
    check((high-1)*den<(center+width)*G<=high*den)
    return dict(count=count,changed=changed,total=total,square=second,low=low,high=high,
                up=positive,down=negative,unchanged=same)


def run():
    selection=(HERE/"selection.json").read_bytes()
    results=(HERE/"results.json").read_bytes()
    planned=json.loads(selection)
    observed=json.loads(results)
    check(observed["selection"]==sha256(selection).hexdigest())
    check(sha256((HERE/"seed.txt").read_bytes()).hexdigest()==planned["entropy"])
    check(all(sha256((HERE/path).read_bytes()).hexdigest()==x for path,x in planned["files"].items()))
    check(observed["unit"]==UNIT and observed["amplitude"]==B)
    check(sum(Q(7**n,factorial(n)) for n in range(25))>1024)
    grid={}
    for tag in ("independent","sizes"):
        raw=observed["records"][tag]
        batches=raw["batches"]
        reference=planned["records"][tag]
        check(len(reference["batches"])==len(batches))
        for current,old in zip(batches,reference["batches"],strict=True):
            check(current["changed"]==old["changed"] and current["decision"]==old["choices"])
        summary=reconcile(batches)
        check(summary["count"]==reference["total"] and summary["changed"]==reference["changed"])
        check(all(raw["evidence"][bound]==summary[bound] for bound in ("low","high")))
        check(raw["evidence"]==bounds(summary["total"],summary["square"],COUNT))
        grid[tag]=summary
    return dict(grid=G,unit=UNIT,amplitude=B,sample=sha256(results).hexdigest(),
                joint=str(Q(1)-Q(4,1024)),including_good=str(Q(19,20)-Q(4,1024)),records=grid)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
