"""Exhaustive paired resampling of six observed package blocks. No inference or fitting."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from math import ceil,log,sqrt
from pathlib import Path
import json

HERE=Path(__file__).resolve().parent
def require(value,why):
    if not value:
        raise ValueError(why)

def read(name,expected):
    b=(HERE/name).read_bytes()
    require(sha256(b).hexdigest()==expected,name)
    return json.loads(b)

def pp(x):
    return round(100*float(x),6)

def quantiles(x):
    # Empirical quantile = smallest value whose empirical CDF reaches q.
    n=sum(x.values())
    result=[]
    for q in [F(1,40),F(39,40)]:
        acc=0
        for a,k in sorted(x.items()):
            acc+=k
            if acc>=q*n:
                result.append(pp(a))
                break
    return result

def main():
    p=read("projection.json","6333a81bf548883eac2aa8ae48b64137b728c72b8c6fe56f7d464a18ef4e9f3b")
    report=read("report.json","c6a1e8b3bb72085bc497aac7ed9a55c37038b962f82b8126f4c8712cf5d4a26b")
    require(p["pairs"][0]==["quadratic3","lexical3"],"endpoint")
    require(p["later"]["arm_hits"]["candidate"]==373 and p["later"]["arm_hits"]["expert2"]==385,"original labels")
    packages=defaultdict(Counter)
    for g,label,n,cells in p["later"]["files"]:
        a,b,c,d=cells[0]
        require(n==a+b+c+d,"paired rows")
        packages[g].update(dict(f=1,n=n,a=a,b=b,c=c,d=d))
    require(sorted(packages)==list(range(6)),"six active packages")
    xs=[packages[i] for i in range(6)]
    sums=sum(xs,Counter())
    require([sums[k] for k in "fnabcd"]==[85,546,406,16,23,101],"paired census")
    for k,x in enumerate(xs):
        q=report["phase63"]["by_source"][str(k)]
        require([q[m] for m in ("groups","rows","both_correct","left_only","right_only","both_wrong")]
                ==[x[m] for m in "fnabcd"],"source tie-out")
    m=len(xs)
    gain=[x["b"]-x["c"] for x in xs]
    rows=[x["n"] for x in xs]
    rate=[F(d,n) for d,n in zip(gain,rows,strict=True)]
    require(str(sum(rate)/m)==report["phase63"]["fixed_primary_by_crate"]["equal_group_fraction"],"macro")
    equal=Counter()
    size=Counter()
    for draw in product(range(m),repeat=m):
        equal[sum(rate[i] for i in draw)/m]+=1
        size[F(sum(gain[i] for i in draw),sum(rows[i] for i in draw))]+=1
    require(sum(equal.values())==sum(size.values())==m**m==46656,"exact resampling")
    design=[]
    for k in (1,3,6):
        # Illustrative independent-group requirement for one fixed window.
        alpha=.05/k
        design.append(dict(contrasts=k,alpha_per_contrast=alpha,
            half_width_at_20_pp=pp(sqrt(2*log(1/alpha)/20)),
            min_groups_for_radius_5pp=ceil(2*log(1/alpha)/.05**2)))
    print(json.dumps(dict(package_draws=m**m,equal_package_pp=quantiles(equal),
        by_row_pp=quantiles(size),independent_population_interval=False,
        planning_only=design,decision="NO_UPDATE"),sort_keys=True,indent=2))

if __name__=="__main__":
    main()
