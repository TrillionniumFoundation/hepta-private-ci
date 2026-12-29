"""A-only certificate for an unavoidable tie, including unobserved expert masks."""
from fractions import Fraction
from itertools import product
from pathlib import Path
import hashlib,json,sys

UNIT=1<<20


def require(condition):
    if not condition:
        raise ValueError("unverified")


def wire(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"))+"\n").encode()


def pin(x):
    return hashlib.sha256(wire(x)).hexdigest()


def exact(e,d):
    a=[Fraction(d-1,d)**i for i in e]
    t=[x*UNIT/sum(a) for x in a]
    z=list(map(int,t))
    for i in sorted(range(len(t)),key=lambda i:(z[i]-t[i],i))[:UNIT-sum(z)]:
        z[i]+=1
    return z


def ternary(w,mask):
    return int(sum(x for j,x in enumerate(w) if mask>>j&1)*2>UNIT)


def table(weights):
    a,b=weights
    inner=lambda m: sum(ternary(v,m)<<j for j,v in enumerate(a))
    return bytes(ternary(b,inner(m)) for m in range(256))


def certificate(fetch):
    prior=None
    h=[0]*3
    records=[]
    for g in range(1,9):
        z=fetch(g)
        require(z["g"]==g and z["prior"]==pin(prior))
        left,right=[z["models"][k] for k in ("carry","reset_rate")]
        e,a=left["counts"]
        f,b=right["counts"]
        require(e==f and len(e)==8 and len(a)==len(b)==3)
        require(all(t>=0 and type(t) is int for t in e+a+b))
        require(a==[t+s for t,s in zip(h,b,strict=True)])
        roots=[exact(e,d) for d in (64,8,2)]
        for model,x in ((left,a),(right,b)):
            top=exact(x,8)
            require(model["weights"]==[roots,top])
            require(max(x)-min(x)<=5 and 2*max(top)<UNIT)
            require([ternary(top,m) for m in range(8)]==[int(m.bit_count()>=2) for m in range(8)])
        v=table(left["weights"])
        require(v==table(right["weights"]))
        bits="".join(str(v[m]) for m in bytes.fromhex(z["bank"]["masks"])[136:])
        require(len(bits)==6720 and pin(bits)==z["actions"]["carry"]==z["actions"]["reset_rate"])
        records.append([g,a,b,*[max(r["weights"][1]) for r in (left,right)],sum(v),pin(bits)])
        prior,h=z,a
    require(2*(1+2*Fraction(7,8)**5)**-1+Fraction(2,UNIT)<1)
    require(max(exact([0,6,6],8))*2>UNIT)
    return dict(generations=records,matched=8*256,coverage=8*6720,smallest_spread_allowing_majority_owner=6,
                counterexample=exact([0,6,6],8),strict_win_possible=False)


def read(g):
    return json.loads(Path(f"reg125_g{g}.json").read_bytes())


if __name__=="__main__":
    sys.stdout.buffer.write(wire(certificate(read)))
