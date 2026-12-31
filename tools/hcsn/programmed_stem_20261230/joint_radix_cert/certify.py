from pathlib import Path
import sys,hashlib,json
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E/"joint_export"),str(E/"joint_portable"),str(E.parent/"work"/"np")]

from fractions import Fraction as Q
from codec import F,EQ,LAM,X,arithmetic,check,np,Profile
from bounded import Bounded
from exhaust import invariant,extend,unpack,tables

def frac(x):return Q(float(x))

def exp_interval(t):
    check(0<=t<2)
    term=Q(1);total=term
    for k in range(1,24):
        term=term*t/k
        total+=term
    err=term*t/24/(1-t/25)
    return 1/(total+err),1/total

def constants(p,r):
    u=Q(1,2**24)
    if p.key=="bounded":
        t=p.t[None,:]
        eq,lam=p.eq,p.lam
        c=p.write(np.zeros(2,F),np.zeros(2,F),np.arange(2))[1][None,:]
        w=np.exp(-lam*t)
    else:
        w,c=tables(p,64)
        t=p.times(np.arange(-64,65,dtype="i4")[:,None])
        eq,lam=EQ,LAM
    err=Q(0);base=Q(0)
    for j in range(len(t)):
        for bit in range(2):
            h=frac(lam[bit])*frac(t[j,bit])
            for v in exp_interval(h):
                err=max(err,abs(frac(w[j,bit])-v),abs(frac(c[j,bit])-(1-v)*frac(eq[bit])))
            if j==len(t)//2:
                for v in exp_interval(h*p.steps):base=max(base,abs(v/r-1))
    check(err<6*u and base<Q(1,10**6))
    return dict(rows=2*len(t),coefficient_absolute_upper=float(err),nominal_ratio_error_upper=float(base))

def budget(p,r):
    # Uniform all-history sufficient bounds, rounded toward smaller integers.
    u=Q(1,2**24)
    eq=p.eq if p.key=="bounded" else EQ
    Dspan=frac(eq[1])-frac(eq[0])
    margin=(Q(1,2)-r)*r**7
    cap=(1-r)*Dspan*(margin-14*u)-15*p.steps*u
    check(cap>0)
    theta_limit=cap/(Q(53,100)*r+cap)
    theta_cert=Q(int(theta_limit*10**6),10**6)
    # per substep, nominal clock mismatch included separately
    dt_cert=(theta_cert-Q(2,10**6))/(Q(31,25)*p.steps)
    check(0<dt_cert and theta_cert<theta_limit)
    theta=Q(1,20000)
    per_event=Q(1,10**6)
    terminal=Dspan*(margin-14*u)-(15*p.steps*u+per_event+Q(53,100)*r*theta/(1-theta))/(1-r)
    check(terminal>0)
    return dict(r=float(r),margin=float(margin),nominal_absolute=float(margin*Dspan),
          hazard_micro_units=int(theta_cert*10**6),duration_micro_units=int(dt_cert*10**6),
          combined={"hazard":float(theta),"per_event":float(per_event),
                    "terminal_nano_units":int(terminal*10**9)},conditions=constants(p,r))

def witness(p,radius):
    tab=tables(p,radius)
    root=invariant(p,tab)
    low,high=(np.array([a],F) for a,bits in root)
    for _ in range(8):low,high=extend(p,tab,low,high)
    words=np.arange(256,dtype='u4')
    left=p.decode(low,8)
    bad=(left!=words)|(p.decode(high,8)!=words)
    i=int(np.flatnonzero(bad)[0]);side=int(left[i]==i)
    seq=root[side][1]+unpack(i,8)
    x=np.full(8,.5,F)
    a=b=x
    choices=[]
    w,c=tab
    for bit in seq:
        for _ in range(p.steps):
            values=w[:,bit]*a[0]+c[:,bit]
            pick=int(values.argmax() if side else values.argmin())
            offset=pick-radius
            b,a=arithmetic.step(np.full_like(x,X[bit]),np.full_like(x,p.times(offset)[bit]),b,a)
            check((a==values[pick]).all(),"realized extremum")
            choices.append(offset)
    wrong=int(p.decode(a,8)[0])
    check(wrong!=i and a[0]==(low,high)[side][i])
    return dict(radius=radius,inputs=seq,offsets=choices,ready=float(a[0]),expected=i,observed=wrong)

def run():
    base=json.loads((D/"EXHAUST.json").read_text())["profiles"]
    results={}
    for k in ("sty","three","robust","robust3","bounded"):
        p=Bounded() if k=="bounded" else Profile(k)
        r=Q(117,256) if k=="bounded" else Q(7,16) if p.robust else Q(1,3)
        obj=budget(p,r)
        if k!="bounded":obj["first_discrete_failure"]=witness(p,base[k]["jitter"]["safe_through"]+1)
        results[k]=obj
    return results
if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":"),allow_nan=False))
