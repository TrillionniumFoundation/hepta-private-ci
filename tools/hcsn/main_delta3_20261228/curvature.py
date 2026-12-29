"""Rational directional checks on already observed HIA PRED histories."""
from dataclasses import dataclass
from fractions import Fraction as F
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
TICK=ROOT/'research/hcsn_owner_tick_20261228'
TRAJ=ROOT/'research/hcsn_owner_hia_20261228/TRAJECTORY.jsonl'
Q=1<<24
GRID=1<<96


def need(c,msg):
    if not c:
        raise ValueError(msg)


def floor(x):
    return F(math.floor(x*GRID),GRID)


@dataclass(frozen=True)
class Interval:
    lo: F
    hi: F

    def __post_init__(self):
        need(self.lo<=self.hi, 'empty')

    def __add__(self,other):
        o=box(other)
        return Interval(self.lo+o.lo,self.hi+o.hi)

    __radd__=__add__

    def __neg__(self):
        return Interval(-self.hi,-self.lo)

    def __sub__(self,other):
        return self+(-other)

    def __mul__(self,other):
        o=box(other)
        v=[a*b for a in (self.lo,self.hi) for b in (o.lo,o.hi)]
        return Interval(floor(min(v)),-floor(-max(v)))

    __rmul__=__mul__

    def reciprocal(self):
        need(self.lo>0,'positive denominator')
        return Interval(floor(1/self.hi),-floor(-1/self.lo))

    def sign(self):
        return 1 if self.lo>0 else -1 if self.hi<0 else 0

    def display(self):
        # Outward rounding for reporting. All decisions use exact fractions.
        return [math.nextafter(float(self.lo),-math.inf),math.nextafter(float(self.hi),math.inf)]


def box(v):
    return v if isinstance(v,Interval) else Interval(F(v),F(v))


def bounded_exp(u):
    need(0<=u<=2,'loss')
    s=t=F(1)
    for j in range(1,41):
        t=t*u/j
        s+=t
    return Interval(floor(s),-floor(-(s+t*u/41/(1-u/42))))


def root_mean(weights):
    # atanh((m-1)/(m+1)) = log(m)/2. The geometric tail is nonnegative.
    m=sum(weights)*F(1,len(weights))
    z=(m-1)*(m+1).reciprocal()
    need(0<=z.lo<=z.hi<1,'atanh')
    z2=z*z
    term=z
    total=box(0)
    for j in range(96):
        total+=term*F(1,2*j+1)
        term*=z2
    tail=term.hi/(193*(1-z2.hi))
    return total+Interval(0,-floor(-tail))


def endpoint(p,y,d):
    w=[bounded_exp(2*(v-label)**2) for v,label in zip(p,y)]
    den=sum(w).reciprocal()
    def mean(a):
        return sum(u*b for u,b in zip(w,a))*den
    x=[2*(v-label)*u for v,label,u in zip(p,y,d)]
    h=[2*u*u for u in d]
    dx=mean(x)
    ddx=mean(h)+2*(mean([v*v for v in x])-dx*dx)
    return root_mean(w),dx,ddx,x,h


def verdict(a,b,y):
    need(len(a)==len(b)==len(y)>0 and set(y)<={0,1} and all(0<=p<=1 for p in a+b),'panel')
    d=[v-u for u,v in zip(a,b)]
    c0,t0,h0,x,u=endpoint(a,y,d)
    c1,t1,h1,z,_=endpoint(b,y,d)
    change=c1-c0
    width=max(x+z)-min(x+z)
    up=max(u)-min(u)
    err=(6*width*up/4+width**3)/6
    second=t0+F(1,2)*h0
    enclosure=second+Interval(-err,err)
    # Check overlapping enclosures. Neither requires the other to be the tighter one.
    need(change.lo<=enclosure.hi and change.hi>=enclosure.lo,'Taylor envelope')
    monotone=-1 if t1.hi<0 else 1 if t0.lo>0 else 0
    if monotone:
        need(monotone==change.sign(),'convexity')
    brier=sum((p-label)**2-(q-label)**2 for p,q,label in zip(b,a,y))/len(a)
    return dict(actual=change.display(), first=t0.display(), second=second.display(),
                right_slope=t1.display(), curvature=h0.display(), absolute_tail=float(err),
                enclosure=enclosure.display(), brier=float(brier), direction=change.sign(),
                slope=t0.sign(), quadratic=second.sign(), certified=enclosure.sign(),
                monotone=monotone, interior_turn=t0.hi<0 and t1.lo>0,
                adopted=brier<0 and change.hi<0)


def path(base,child,history):
    need(base.shape==child.shape==(1025,) and base.dtype==child.dtype==np.dtype('<f4'),'format')
    # Exact dyadic interpolation followed by F32 rounding and Q24 even-tie rounding.
    need(np.array_equal(base[:-1]*np.float32(.5),child[:-1]) and base[-1]==.5
         and 0<child[-1]<1 and abs(base[:-1]).max()<1/128,'exponents')
    numer=np.arange(33,dtype='int64')[:,None]
    v=(base.astype(float)*(32-numer)+child.astype(float)*numer)/32
    packed=v.astype('<f4')
    need(np.array_equal(packed[[0,32]],np.stack([base,child])),'endpoints')
    q=np.rint(packed.astype(float)*Q).astype('<i8')
    # Each term is at most 8*Q * Q/128, summed over 1024 plus bias.
    h=np.array([r['h'] for r in history],dtype='<i8')
    need(h.shape==(len(history),1024) and int(abs(h).max())<=8*Q,'hidden')
    accum=q[:,:-1]@h.T + q[:,[-1]]*Q
    pred=np.sign(accum)*(abs(accum)//Q)
    p=np.array([r['parent'][8] for r in history])
    c=np.array([r['candidate_q24'] for r in history])
    need(np.array_equal(pred[0],p) and np.array_equal(pred[-1],c),'history')
    num=abs(32*pred-(32-numer)*p-numer*c)
    # Componentwise triangle bound in common units of 1/(32*Q^2).
    coeff=abs(32*q-(32-numer)*q[0]-numer*q[-1])
    upper=coeff[:,:-1]@abs(h).T + coeff[:,[-1]]*Q+64*Q
    need(np.all(num*Q<=upper),'interpolation')
    need(np.all(0<=pred) and np.all(pred<=Q),'clipping')
    return dict(forecasts=num.size, deviation=float(num.max()/(32*Q)),
                bound=float(upper.max()/(32*Q*Q)), violations=int(np.sum(num*Q>upper)),
                direction_reversals=int(np.sum(np.diff(pred,axis=0)*(c-p)<0)),
                rows=sha256(packed.tobytes()).hexdigest(),
                scores=sha256(pred.astype('<i8').tobytes()).hexdigest())


def run(factors,patches):
    with np.load(factors,allow_pickle=False) as f:
        base=np.r_[f['heads.PRED.weight'][0],f['heads.PRED.bias'][0]]
    catalog=json.loads((TICK/'native.json').read_bytes())['results'][0]['rows']
    rows=[json.loads(x) for x in TRAJ.read_text().splitlines()]
    plans=json.loads((TICK/'panel.json').read_bytes())
    results=[]
    for panel in plans:
        if 'y' not in panel or not panel['y']:
            continue
        name=panel['repo']
        y=panel['y']
        s=sum(y[:4])
        raw=(patches/f'0.1B.s{s}.f32').read_bytes()
        digest=sha256(raw).hexdigest()
        need(digest==catalog[s]['patch'],'native patch')
        r=[z for z in rows if z['repo']==name]
        need([z['input_number'] for z in r]==list(range(1,17)) and
             all(z['patch']==digest for z in r[3:]),'ordering')
        item=dict(repo=name, first_successes=s)
        for phase,i,j in (('qualification',3,7),('subsequent',8,15)):
            seq=r[i:j]
            parent=[F(o['parent'][8],Q) for o in seq]
            child=[F(o['candidate_q24'],Q) for o in seq]
            result=verdict(parent,child,y[i+1:j+1])
            result['physical']=path(base,np.frombuffer(raw,'<f4'),seq)
            item[phase]=result
        item['adopted']=r[8]['generation']==2 and r[8]['active']==r[8]['proposed']
        need(item['adopted']==item['qualification']['adopted'],'frozen choice')
        results.append(item)
    need(len(results)==11,'panel size')
    summary={}
    for phase in ('qualification','subsequent'):
        d=[z[phase] for z in results]
        summary[phase]=dict(negative=sum(z['direction']==-1 for z in d),
            positive=sum(z['direction']==1 for z in d),
            slope_agrees=sum(z['slope']==z['direction']!=0 for z in d),
            quadratic_agrees=sum(z['quadratic']==z['direction']!=0 for z in d),
            certified=sum(z['certified']!=0 for z in d),
            monotone=sum(z['monotone']!=0 for z in d),
            interior_turn=sum(z['interior_turn'] for z in d),
            grid=sum(z['physical']['forecasts'] for z in d),
            reversals=sum(z['physical']['direction_reversals'] for z in d),
            max_deviation=max(z['physical']['deviation'] for z in d),
            max_bound=max(z['physical']['bound'] for z in d))
    return dict(trajectory=sha256(TRAJ.read_bytes()).hexdigest(),summary=summary,results=results)


if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2))
