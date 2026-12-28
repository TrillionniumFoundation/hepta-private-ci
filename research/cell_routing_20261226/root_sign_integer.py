"""Integer cross-check of every grid endpoint. No Decimal, study code or NumPy."""
from collections import Counter
from fractions import Fraction as Q
import json
from pathlib import Path
from hashlib import sha256

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / "wsp_continuation_20261226_29b5" / "root_terminal_32768"
S = 10**9


def must(ok):
    if not ok:
        raise ValueError("integer witness mismatch")


def displaced(p,m,n,mean):
    # Begin at the left endpoint in every negative slot. Then allocate the
    # missing sum to the rightmost positive slots before filling negative ones.
    shifted = n*mean+2*m
    q,r = divmod(shifted,2)
    must(0<=q<=m+p and shifted<=2*(m+p))
    pairs = Counter({Q(0):n-m-p})
    if q<p:
        pairs[Q(2)]+=q
        pairs[r]+=1
        pairs[Q(0)]+=p-1-q
        pairs[Q(-2)]+=m
    else:
        k = q-p
        pairs[Q(2)]+=p
        pairs[Q(0)]+=k
        pairs[Q(-2)]+=m-k
        if r:
            pairs[Q(-2)]-=1
            pairs[r-2]+=1
    must(min(pairs.values())>=0 and sum(pairs.values())==n and
         sum(x*count for x,count in pairs.items())==n*mean)
    return +pairs


def passes(bag,j):
    # The denominator of each factor does not depend on the bet.
    products = [1]*7
    denominator = 1
    for x,count in bag.items():
        base = (2*S+j)*x.denominator
        denominator *= pow(16*base,count)
        increment = S*x.numerator-j*x.denominator
        for i,b in enumerate((1,2,4,8,12,14,15)):
            products[i] *= pow(16*base+b*increment,count)
    return sum(products)>=70000*denominator


def verify():
    record = json.loads((HERE/"root_sign_bounds.json").read_bytes())
    raw = (PARENT/"STATISTICS.public.json").read_bytes()
    must(sha256(raw).hexdigest()=="b48097b623cdc5a3d7cb9615b15623e15817dd926cd83b153435d7f1e907bda4")
    source = json.loads(raw)
    must(record["scale"]==S and len(record["rows"])==4)
    verified = 0
    for item in source["quality"]:
        name = item["proposal"]
        result = record["rows"][name]
        minima = []
        for law in ("learned","independent"):
            mean = Q(item["empirical_OOD_mean"][law])
            d = item["sign_counts"][law]
            v = result["laws"][law]
            bag = displaced(d["positive"],d["negative"],32768,mean)
            must(v["signs"]==d and Q(v["mean"])==mean and
                 {Q(x):k for x,k in v["atoms"]} == bag)
            lo = v["pass_units"]
            must(v["next_fail_units"]==lo+1 and passes(bag,lo) and not passes(bag,lo+1))
            verified+=2
            minima.append(Q(lo,S))
        d = min(minima)
        expected = None if d<=0 else {"ood":d, "iid":Q(0), "half_mix":d/2,
            "tv_open":d/4, "contamination_open":d/(d+2), "half_mix_fee_in_loss_open":d*2/5}
        stored = result["positive_certificate"]
        must(expected==(None if stored is None else {k:Q(x) for k,x in stored.items()}))
    must(verified==16)
    return verified


if __name__=="__main__":
    print("exact endpoint checks", verify())
