"""Generate fixed-price interval maps from the four public integer laws."""
from hashlib import sha256
import json
from math import log
from pathlib import Path
import sys
from fractions import Fraction as Q
import numpy as np

from . import mixtures as m
from ..student_teacher_balance import verify as v

HERE=m.HERE
c=m.c
check=m.check
DIM=((8,8),(4,16),(5,14),(6,12),(7,10),(8,9),(9,8),(10,7),(12,6),(14,5),(16,4))
RANGE=2141
FILES=("PLAN.md","mixtures.py","design.py","test_design.py",
       "../student_teacher_balance/verify.py","../student_teacher_joint/check.py",
       "../student_teacher_separate/fit.json","../student_teacher_round/polish.json",
       "../student_teacher_ratio/fit.json","../student_teacher_duo/selection.json",
       "../student_teacher_decide/laws.json")


def size(m,n,bits):
    return 8+12*(m+n-2)+bits*m*n


def encode(x,y,score,bits):
    a,b=len(x)+1,len(y)+1
    check(4<=a<=16 and 4<=b<=16 and 13<=bits<=16 and len(score)==a*b)
    word=(a-1)+16*(b-1)
    pos=8
    for axis in (x,y):
        check(axis==sorted(set(axis)) and 1<=axis[0]<=axis[-1]<RANGE)
        for z in axis:
            word|=(z-1)<<pos
            pos+=12
    for z in score:
        check(abs(z)<1<<(bits-1))
        word|=(z%(1<<bits))<<pos
        pos+=bits
    check(pos==size(a,b,bits)<=1136)
    return word.to_bytes(142,"little")


def initial(table,parts):
    # Keep the two clipped integer endpoints as separate symbols.
    weights=[sum(row) for row in table[1:-1]]
    total=sum(weights)
    idx=0
    running=0
    out=[1]
    for j in range(1,parts-2):
        while running*(parts-2)<total*j:
            running+=weights[idx]
            idx+=1
        out.append(idx+1)
    out.append(RANGE-1)
    check(len(out)+1==parts and len(set(out))==len(out))
    return out


def bins(prefix,cuts):
    return np.diff(prefix[[0,*cuts,RANGE]],axis=0)


def dual(coeff):
    mats=np.zeros((2,4,4))
    for z,rate in enumerate((.75,.95)):
        for j,(i,k) in enumerate(m.PAIRS):
            mats[z,i,k]=coeff[z][j]/m.W*(rate if m.GOOD[j] else 1-rate)
    check(np.allclose(mats.sum(axis=(1,2)),1))
    return mats


def move(prefix,first,other,mats,theta,reverse):
    # Holding the current mixture and all other boundaries fixed, minimize
    # the contribution of the two adjacent rows over all interior cuts.
    x=first[:]
    y=bins(prefix,other)
    left,right=(prefix@a@y.T for a in mats)
    cumulative=prefix.sum(axis=1)
    def measure(i,j):
        p=np.maximum(left[j]-left[i],0.)
        q=np.maximum(right[j]-right[i],0.)
        return np.sum(p**(1-theta)*q**theta,axis=1)
    for at in (reversed(range(len(x))) if reverse else range(len(x))):
        lo=x[at-1] if at else 0
        hi=x[at+1] if at+1<len(x) else RANGE
        choices=np.arange(lo+1,hi)
        mask=(cumulative[choices]-cumulative[lo]>1e-14)&(cumulative[hi]-cumulative[choices]>1e-14)
        choices=choices[mask]
        if len(choices):
            cost=measure(lo,choices)+measure(choices,hi)
            best=int(np.argmin(cost))
            i=np.array([x[at]])
            if cost[best]+1e-15<(measure(lo,i)+measure(i,hi))[0]:
                x[at]=int(choices[best])
    return x


def refine(prefix,x,y,theta):
    hist=[]
    best=None
    start=None
    seen=set()
    for step in range(9):
        key=(tuple(x),tuple(y))
        if key in seen:
            break
        seen.add(key)
        laws=m.rows(bins(prefix,x),bins(prefix,y))
        trial=m.search(laws,theta,start)
        start=np.array(trial["choices"]).reshape(-1)/m.W
        hist.append([trial["affinity_units"],trial["status"]])
        current=(trial["affinity_units"],step,x,y,trial["choices"])
        if best is None or current[:2]<best[:2]:
            best=current
        if not step:
            first=current
        mats=dual(trial["choices"])
        x=move(prefix,x,y,mats,theta,step%2)
        y=move(prefix,y,x,mats.transpose(0,2,1),theta,step%2)
    return first,best,hist


def distributions(table,x,y):
    def profile(edges):
        return [[sum(v[j] for v in table[a:b]) for a,b in zip([0,*edges],[*edges,RANGE],strict=True)] for j in range(4)]
    rows,cols=profile(x),profile(y)
    check(all(sum(q)==c.T for q in rows+cols))
    out={}
    for label,(i,j),event in zip(m.KEYS,m.PAIRS,m.GOOD,strict=True):
        out[label]=(bool(event),[a*b for a in rows[i] for b in cols[j]])
    return out


def base(tilt,bits):
    den=1024*100*(1<<(bits-13))
    return 1+Q(2*tilt,den),1+Q(2*(100-tilt),den)


def scores(states,coeff,tilt,bits):
    mat=dual(coeff)
    vec=np.asarray([[x/c.T**2 for x in row] for _,row in states.values()])
    p,q=[a[m.PAIRS[:,0],m.PAIRS[:,1]]@vec for a in mat]
    b1,b2=base(tilt,bits)
    step=log(b1)+log(b2)
    mx=(1<<(bits-1))-1
    estimate=np.rint((np.log(np.maximum(q,1e-250))-np.log(np.maximum(p,1e-250)))/step)
    return np.clip(estimate,-mx,mx).astype(np.int64).tolist()


def certify(states,score,tilt,bits):
    b1,b2=base(tilt,bits)
    plus=v.coefficients(states,score,b1)
    minus=v.coefficients(states,[-z for z in score],b2)
    # Do not assume the maximizer for a one-sided null lies at its mixing cap.
    u=max(Q(plus[0],v.M),Q(plus[0]+3*plus[1],4*v.M))
    w=max(Q(minus[1],v.M),Q(minus[0]+19*minus[1],20*v.M))
    merit=-log(u)/log(b1)-log(w)/log(b2)
    data=dict(plus=plus,minus=minus,bases=list(map(str,(b1,b2))))
    if merit<=0:
        return dict(**data,length=None)
    # Proposal, verified at the stated integer point. A separate audit checks minimality.
    start=max(1,int((log(1024)/log(b1)+log(20)/log(b2)-1)/merit)-2)
    for n in range(start,min(32768,start+64)):
        z=int(np.ceil((n*log(u)+log(1024))/log(b1)))
        a=v.mul(v.power(u,n),v.power(b1,-z))
        b=v.mul(v.power(w,n),v.power(b2,z-1))
        check(a[1]*1024<=v.S<a[0]*b1*1024)
        if b[1]*20<=v.S:
            return dict(**data,length=n,threshold=z,errors=[v.ratio(a),v.ratio(b)])
    return dict(**data,length=None)


def describe(table,tilt,x,y,bits,coeff,original=None):
    states=distributions(table,x,y)
    check(v.T==c.T and v.E==c.E)
    score=scores(states,coeff,tilt,bits) if original is None else original
    body=encode(x,y,score,bits)
    return dict(shape=[len(x)+1,len(y)+1],width=bits,tilt=tilt,packet=body.hex(),
                digest=sha256(body).hexdigest(),proof=certify(states,score,tilt,bits))


def run(raw,packet):
    start=c.tick()
    files=m.identity(FILES)
    table=c.observations(raw,packet)["integer"]
    pmf=np.array([[x/c.T for x in row] for row in table])
    prefix=np.vstack((np.zeros(4),np.cumsum(pmf,axis=0)))
    original=c.read("../student_teacher_round/polish")["chosen"]["model"]["score"]
    fixed=initial(table,8)
    check(fixed==[z+1071 for z in c.read("../student_teacher_separate/fit")["cuts"]])
    trial={"reference":describe(table,50,fixed,fixed,13,None,original)}
    check(trial["reference"]["proof"]["length"]==1649)
    clocks={"prepare":c.clock(start)}
    progress={}
    for a,b in DIM:
        stamp=c.tick()
        width=max(k for k in range(13,17) if size(a,b,k)<=1136)
        for tilt in (50,60):
            first,best,records=refine(prefix,initial(table,a),initial(table,b),tilt/100)
            label=f"{a}x{b}-{tilt}"
            progress[label]=dict(fit=records,chosen=best[1])
            for model,proposal in (("initial",first),("refined",best)):
                _,_,x,y,coeff=proposal
                for bits in sorted({13,width}):
                    key=f"{label}-{model}-{bits}"
                    trial[key]=describe(table,tilt,x,y,bits,coeff)
        clocks[f"{a}x{b}"]=c.clock(stamp)
        print(a,b,len(trial),file=sys.stderr,flush=True)
    def cost(z):
        return trial[z]["proof"]["length"] or 1<<30
    chosen=min(trial,key=lambda z:(cost(z),z))
    check(m.identity(FILES)==files)
    clocks["total"]=c.clock(start)
    return dict(files=files,unit=v.R,moments=v.M,numpy=np.__version__,scipy=m.scipy.__version__,
                proposals=progress,records=trial,chosen=chosen),clocks


if __name__=="__main__":
    report,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as target:
        print(json.dumps(clock,indent=2,sort_keys=True),file=target)
    print(json.dumps(report,sort_keys=True,separators=(",",":")))
