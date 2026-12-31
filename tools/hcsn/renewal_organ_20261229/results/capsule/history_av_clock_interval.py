"""Tighten the handful of uncertain score intervals without using a model prediction."""
from pathlib import Path
from fractions import Fraction as F
import sys,hashlib,itertools,json,runpy
P=Path(__file__).resolve().parent

def reference():
    f=P/"history_av_clock_poly.py"
    if hashlib.sha256(f.read_bytes()).hexdigest()!="b893c8990b9171b54c198e4c79fe8b6f6f5594e1b7d305acd404e30c495010bc":
        raise ValueError("reference")
    return runpy.run_path(str(f))

REF=reference()
clock=REF["clock"]
need=REF["need"]
np=REF["np"]

def individual(seq,k):
    # Independent recurrence in the original two lanes. Keep coefficients of signed input scale.
    z=[F(0)]*(k+1)
    states=[[z.copy(),z.copy()] for _ in range(2)]
    for init in states:
        for j in range(2):init[j][0]=F(1,2)
    result=[]
    for x in seq:
        cols=[]
        for j in (0,1):
            p,q,a,c,b,g,h,t=REF["coefficients"](j,abs(int(x)))
            ready,bdry=states[j]
            prev=[F(0)]+ready[:-1]
            ready2=[p*r+(q/2)*int(x)*v for r,v in zip(ready,prev)]
            boundary2=[b*u+g*r+(h/2)*int(x)*v for u,r,v in zip(bdry,ready,prev)]
            ready2[0]+=a
            ready2[1]+=c*int(x)/2
            # Constant common boundary bias has no effect on odd coefficients.
            boundary2[1]+=t*int(x)/2
            states[j]=(ready2,boundary2)
            cols.extend([2*sum(row[1::2]) for row in (ready2,boundary2)])
        result.append(-4*cols[0]-F(3,2)*cols[3]-3*cols[2])
    return result

def rounded(x):return max(-16384,min(16384,round(4096*x)))

def exact_interval(s,k,limits):
    delta=REF["tails"](limits,k)
    traces=np.array([[individual(s[:,i,j],k) for j in range(3)] for i in range(4)],object)
    pts=[np.array([rounded(x+sign*e) for trace in traces.reshape(-1,21)
                   for x,e in zip(trace,delta)],np.int64).reshape(4,3,21).transpose(2,0,1) for sign in (-1,0,1)]
    lo,mid,hi=pts
    need(np.array_equal(mid,REF["truncated"](s[None],k,[k])[k][0]))
    v0,a0=(lo.sum(-1)[:,::2]-hi.sum(-1)[:,1::2]).T
    v1,a1=(hi.sum(-1)[:,::2]-lo.sum(-1)[:,1::2]).T
    products=np.stack([u[:-1]*4*v[1:] for u,v in itertools.product((v0,v1),(a0,a1))])
    lower=int(products.min(0).sum())
    upper=int(products.max(0).sum())
    return lower,upper

def classify(x,limits):
    symbols=clock.symbols(x)
    k=3
    half=REF["quantized"](limits,k)
    approximate=REF["truncated"](symbols,k,[k])[k]
    v,a=REF["project"](approximate)
    score=(v*a).sum(-1)
    radius=REF["verify_bound"](v,a,half)
    uncertain=np.flatnonzero(abs(score)<=radius)
    fixed=score.tolist()
    tight=[]
    for i in uncertain:
        for degree in (3,5,7,21):
            lo,hi=exact_interval(symbols[i],degree,limits)
            if lo>0 or hi<0 or lo==hi==0:
                fixed[i]=lo
                tight.append(dict(k=degree,low=lo,high=hi))
                break
    need(len(uncertain)==len(tight))
    # Original outputs enter only after every endpoint has a signed interval.
    ref=REF["direct"](symbols)
    u,b=REF["project"](ref)
    actual=(u*b).sum(-1)
    need(np.array_equal(np.sign(fixed),np.sign(actual)))
    for item,i in zip(tight,uncertain):need(item["low"]<=actual[i]<=item["high"])
    return dict(pairs=len(x),coarse_certified=len(x)-len(tight),refined=tight,
                compare_to_original_exact=True)

def run():
    limits=REF["certificate"]()
    rows=clock.synthetic(REF["HOLD"],512,True)
    return {tag:classify(x,limits) for tag,x in rows.items()}

if __name__=="__main__":clock.emit(Path(sys.argv[1]),run())
