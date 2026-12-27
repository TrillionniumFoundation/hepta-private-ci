"""Exact finite n lower bounds from the published E6 threshold counts. No model execution."""
from fractions import Fraction as Q
from functools import lru_cache
from hashlib import sha256
from math import comb,factorial
import json
from pathlib import Path
import sys

REVISION = "731ae66ebe30e5b4591a149c1204d91d143eb571"
FILES = {
    "115": [
        "research/wsp_continuation_20261226_29b5/structural_bounds/LAYER_CAKE_MODEL_BOUND.public.json",
        "ab7659fd97352844de02408a3aa0ffc254c04a7441f4e343b1b786f8c15b33f1"
    ],
    "116": [
        "research/wsp_continuation_20261226_29b5/structural_bounds/STRUCTURAL_MODEL_BOUND.public.json",
        "a819d3b0eefc1cfaf9496e11777174bbab5220608b486216cc7591275a3accdc"
    ]
}
N = 512
DEN = 1<<36
ARMS = ("fosd_direct","fosd_adam")
COHORTS = ("iid","ood")
SCALE = 1<<18
THRESHOLDS = [4*SCALE>>j for j in range(21)]


def guard(ok,msg):
    if not ok:
        raise ValueError(msg)


def source(root,i):
    file,pin = FILES[str(i)]
    data = (Path(root)/file).read_bytes()
    guard(sha256(data).hexdigest()==pin,"source")
    return json.loads(data)


def old(n,k,j):
    if not k:
        return Q(0)
    return Q(k,3*n*(1<<((10+j+k-1)//k)))


def fits(n,k,h,d,alpha):
    """Compare P_binomial(h/d)(X>=k) <= alpha by the lower-tail complement."""
    guard(0<=k<=n and 0<=h<=d and d>0 and 0<alpha<1,"tail")
    if k==0:
        return False
    # Sum_{i<k} C(n,i)*h^i*(d-h)^(k-1-i), in Horner order.
    q = d-h
    v = power = 1
    for i in range(1,k):
        power*=h
        v = v*q+comb(n,i)*power
    space = d**n
    tail = space-q**(n-k+1)*v
    return tail*alpha.denominator<=space*alpha.numerator


@lru_cache(maxsize=None)
def invert(n,k,j):
    if k==0:
        return Q(0),Q(0)
    alpha = Q(1,800<<j)
    left,right = 0,DEN
    while left+1<right:
        mid = (left+right)//2
        if fits(n,k,mid,DEN,alpha):
            left = mid
        else:
            right = mid
    guard(fits(n,k,left,DEN,alpha) and not fits(n,k,right,DEN,alpha),"bracket")
    point = max(Q(left,DEN),old(n,k,j))
    guard(fits(n,k,point.numerator,point.denominator,alpha),"conservative")
    return point,Q(right,DEN)


def layers(probabilities):
    guard(len(probabilities)==21 and all(0<=p<=1 for p in probabilities),"counts")
    previous = Q(0)
    value = Q(0)
    measure = {}
    for tau,p in zip(THRESHOLDS,probabilities,strict=True):
        if p>previous:
            measure[tau] = p-previous
        previous = max(previous,p)
    measure[0] = 1-previous
    guard(sum(measure.values())==1,"probability")
    for t,p in zip(THRESHOLDS,probabilities,strict=True):
        guard(sum(w for x,w in measure.items() if x>=t)>=p,"tail")
    value = sum(Q(t,SCALE)*p for t,p in measure.items())
    bounds = THRESHOLDS+[0]
    area = sum(max(probabilities[:i+1])*Q(bounds[i]-bounds[i+1],SCALE) for i in range(21))
    guard(area==value,"layer integral")
    return value


def distinct(values):
    # Elementary symmetric functions, with zero observations omitted from the polynomial.
    coeff = [1]
    for x in values:
        guard(type(x) is int and x>=0,"nonnegative observation")
        if x==0:
            continue
        coeff.append(0)
        for j in range(len(coeff)-1,0,-1):
            coeff[j]+=x*coeff[j-1]
    return coeff


def beta(n,j):
    return Q(factorial(2*j)*factorial(2*(n-j)),4**n*factorial(j)*factorial(n-j)*factorial(n))


def wealth_polynomial(values):
    n = len(values)
    coeff = distinct(values)
    return [c*beta(n,j) for j,c in enumerate(coeff)]


def reject(poly,h,d,scale,level):
    guard(h>0 and d>0 and scale>0,"wealth scale")
    z = Q(d,h*scale)
    v = Q(0)
    for c in reversed(poly):
        v = c+z*v
    return v>=level


def wealth(values,scale):
    guard(len(values)==N and max(values)<=4*scale,"observation")
    poly = wealth_polynomial(values)
    if len(poly)==1:
        return Q(0)
    left,right = 0,4*DEN
    while left+1<right:
        h = (left+right)//2
        if reject(poly,h,DEN,scale,3000):
            left = h
        else:
            right = h
    guard((left==0 or reject(poly,left,DEN,scale,3000)) and not reject(poly,right,DEN,scale,3000),
          "wealth bracket")
    return Q(left,DEN)


def quantized(counts):
    last = 0
    values = []
    for t,k in zip(THRESHOLDS,counts,strict=True):
        guard(type(k) is int and last<=k<=N,"nested counts")
        values.extend([t]*(k-last))
        last = k
    values.extend([0]*(N-last))
    guard(all(sum(x>=t for x in values)==k for t,k in zip(THRESHOLDS,counts,strict=True)),"histogram")
    return values


def part(rows,prior):
    counts = []
    initial = []
    lower,upper = [],[]
    for j,row in enumerate(sorted(rows,key=lambda r:r["j"])):
        n,k = row["n"],row["successes"]
        guard(n==N and row["j"]==j and Q(row["threshold"])==Q(THRESHOLDS[j],SCALE) and
              Q(row["alpha_coordinate"])==Q(1,800<<j) and row["A"]==10+j,"threshold")
        p = old(n,k,j)
        guard(Q(row["event_probability_lower"])==p and
              Q(row["expected_task_calls_saved_lower"])==p*Q(THRESHOLDS[j],SCALE),"original bound")
        counts.append(k)
        initial.append(p)
        lo,hi = invert(n,k,j)
        lower.append(lo)
        upper.append(hi)
    a,b,c = map(layers,(initial,lower,upper))
    guard(a==Q(prior["integrated_calls_saved_lower"]) and a<=b<=c<=b+Q(4,DEN),"original area")
    values = quantized(counts)
    alternate = wealth(values,SCALE)
    return dict(counts=counts,original=a,lower=lower,upper=upper,calls=b,right=c,
                j=b/100,quantized_mean=Q(sum(values),N*SCALE),bet=alternate),values


def calculate(root):
    src = source(root,116)
    area = source(root,115)
    guard(len(src["all_computed_bounds"])==84 and not area["original_42_gates_revised"] and
          not src["all_world_implementation_proof_completed"] and not area["deployment_eligible"],"scope")
    budget = Q(src["combined_four_analysis_error_upper"])
    guard(budget==Q(area["combined_four_analysis_error_upper"]) and budget+Q(1,500)<Q(1,20),"ledger")
    report = {}
    def take(table,arm,cohort):
        return [r for r in table if r["cohort"]==cohort and r["candidate"]==arm]
    for arm in ARMS:
        cases = {}
        marginals = []
        for group in COHORTS:
            rows = take(src["all_computed_bounds"],arm,group)
            base, = take(area["cohort_bounds"],arm,group)
            cases[group],v = part(rows,base)
            marginals.append(v)
        pooled = {k:(cases["iid"][k]+cases["ood"][k])/2 for k in
                  ("original","calls","right","j","quantized_mean","bet")}
        joined = [a+b for a,b in zip(*marginals,strict=True)]
        pooled["worst_pair_bet"] = wealth(joined,2*SCALE)
        base, = take(area["pooled_bounds"],arm,"pooled")
        guard(pooled["original"]==Q(base["integrated_calls_saved_lower"]),"original pooled")
        pooled["factor"] = pooled["calls"]/pooled["original"]
        cases["pooled"] = pooled
        report[arm] = cases
    return dict(revision=REVISION,step=Q(1,DEN),counts=84,structural_budget=Q(1,100),
                original_joint=budget,nominal_with_extra=budget+Q(1,500),methods=report,
                conditional_only=True,new_worlds=0,changed_original_gates=False)


def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),default=str)


if __name__=="__main__":
    print(canonical(calculate(sys.argv[1])))
