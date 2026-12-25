"""Single terminal observations of a resettable, fully actuated HX network."""
import os
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
import csv
from pathlib import Path
from itertools import product
from collections import deque
import numpy as np
from moving.kernel import Moving


HERE=Path(__file__).resolve().parent
KAPPA=.001
GAIN=1.7202926345392935
DT=.45
EPS=.03
CENTER=.05
ACT=.25
PROBE=.45
MIN_EDGE=.06


def save(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


class Cell:
    def __init__(self,kappa=KAPPA):
        self.model=Moving(kappa=kappa)
        self.rest=float(self.model.channels(CENTER)[1])
        self.base=self.model.B*(1+kappa*self.model.b*np.exp(CENTER))
        self.slope=self.base-self.model.B

    def local(self,s):
        A,R,*_=self.model.channels(CENTER+s)
        k=1+.25*A/(1+A)
        p=GAIN*(R-self.rest)
        return s-DT*(k*s+p),p

    def terminal(self,w,signals,linear=False):
        """The only measurement is one scalar at the final tick, per trial."""
        s=np.zeros_like(signals[:,0])
        h=np.zeros_like(s)
        for u in signals.swapaxes(0,1):
            phi,r=self.local(s)
            msg=s if linear else np.expm1(s)
            s,h=phi+DT*h+msg@w.T+u,h+DT*EPS*(r-h)
            if not (np.max(abs(s))<12 and np.isfinite(h).all()):
                raise Uncertain('outside the numerical range')
        return self.base+self.slope*np.expm1(s[:,0])


def histories(n,path,amp=ACT,step=PROBE,reference=False):
    """Batch all basis probes and all signed suffixes for one row."""
    depth=len(path)-1
    signs=np.array(list(product((-1.,1.),repeat=depth)))
    u=np.zeros((n+int(reference and depth>0),1<<depth,depth+2,n))
    u[:n,:,0,:]=amp*np.eye(n)[:,None,:]
    for t,node in enumerate(path[:0:-1],1):
        u[:,:,t,node]=step*signs[:,t-1]
    return u.reshape(-1,depth+2,n)


def row_value(observation,path,w,subtract,step=PROBE):
    """Undo one pair of measurements per edge, without looking at any internal state."""
    n=len(w)
    z=np.log1p(observation).reshape(n,-1)
    for i,j in zip(path,path[1:]):
        z=np.log((z[:,1::2]-z[:,::2])/(w[i,j]*2*np.sinh(step)))
    return (z[:,0]-subtract)/np.expm1(ACT)


class Uncertain(Exception):
    pass


def row_interval(box,path,lo,hi,subtract,step=PROBE):
    """Real interval formulas, evaluated numerically for this experiment."""
    n=len(lo)
    low,high=box
    if np.min(low)<=-1:
        raise Uncertain
    a,b=np.log1p(low).reshape(n,-1),np.log1p(high).reshape(n,-1)
    for i,j in zip(path,path[1:]):
        l=a[:,1::2]-b[:,::2]
        r=b[:,1::2]-a[:,::2]
        m,M=lo[i,j]*2*np.sinh(step),hi[i,j]*2*np.sinh(step)
        if M<0:
            l,r,m,M=-r,-l,-M,-m
        if m<=0 or np.min(l)<=0:
            raise Uncertain
        a,b=np.log(l/M),np.log(r/m)
    return (a[:,0]-subtract)/np.expm1(ACT),(b[:,0]-subtract)/np.expm1(ACT)


def ratio_value(center,left,right,n,path,subtract):
    """Path magnitudes and additive offsets cancel under successive paired contrasts."""
    if np.min(left)<=-1:
        raise Uncertain
    z,a,b=[np.log1p(q).reshape(n+1,-1) for q in (center,left,right)]
    for _ in range(len(path)-1):
        dz=z[:,1::2]-z[:,::2]
        l=a[:,1::2]-b[:,::2]
        r=b[:,1::2]-a[:,::2]
        if np.all(r<0):
            l,r=-r,-l
        if np.min(l)<=0:
            raise Uncertain
        z,a,b=np.log(abs(dz)),np.log(l),np.log(r)
    scales=np.expm1(ACT)
    return tuple((v[:-1,0]-offset[-1,0]-subtract)/scales for v,offset in ((z,z),(a,b),(b,a)))


def identify(n,sense,cell,minimum=MIN_EDGE,step=PROBE,reference=False):
    """Discover incoming rows by breadth-first search, using only the oracle."""
    todo=deque([(0,)])
    paths={0:(0,)}
    est=np.full((n,n),np.nan)
    lo=est.copy();hi=est.copy()
    solved=set();trials=0;longest=0
    baseline=float(cell.local(np.asarray(ACT))[0])
    while todo:
        path=todo.popleft()
        j=path[-1]
        u=histories(n,path,step=step,reference=reference)
        center,left,right=sense(u)
        trials+=len(u)
        longest=max(longest,u.shape[1])
        subtract=np.eye(n)[j]*baseline
        try:
            if reference and len(path)>1:
                z,a,b=ratio_value(center,left,right,n,path,subtract)
            else:
                a,b=row_interval((left,right),path,lo,hi,subtract,step)
        except Uncertain:
            continue
        can_zero=(a<=0)&(b>=0)
        can_pos=b>=minimum
        can_neg=a<=-minimum
        choices=can_zero.astype(int)+can_pos+can_neg
        if not np.all(choices==1):
            continue
        a[can_pos]=np.maximum(a[can_pos],minimum)
        b[can_neg]=np.minimum(b[can_neg],-minimum)
        a[can_zero]=0.;b[can_zero]=0.
        lo[j],hi[j]=a,b
        if not reference or len(path)==1:
            z=row_value(center,path,est,subtract,step)
        est[j]=np.clip(z,a,b)
        solved.add(j)
        for k in np.flatnonzero(~can_zero):
            if k not in paths:
                paths[int(k)]=path+(int(k),)
                todo.append(paths[int(k)])
    return dict(solved=sorted(solved),point=est,lower=lo,upper=hi,probes=trials,horizon=longest)


def chain(n):
    w=np.zeros((n,n))
    for i in range(n-1):
        w[i,i+1]=.35*(-1 if i%2 else 1)
    return w


def cyclic():
    # Signed self, backward and lateral edges. The terminal reaches depth three in reverse.
    edges=((0,0,-.09),(0,1,.35),(0,2,-.31),
           (1,2,-.09),(1,3,.29),(1,4,-.23),(2,0,.11),(2,4,.27),
           (2,5,-.33),(3,0,-.08),(3,6,.30),(4,4,-.10),(4,7,-.32),
           (5,1,.15),(5,6,.22),(6,2,.24),(6,7,-.25),(7,0,-.19),(7,3,.11))
    w=np.zeros((8,8))
    for i,j,v in edges:
        w[i,j]=v
    return w


class Oracle:
    """Expose a noisy normalized quote and bounds. Cache clean calls across noise levels."""
    def __init__(self,w,cell):
        self.w=w
        self.cell=cell
        self.memo={}

    def noisy(self,eps,seed):
        rng=np.random.default_rng(seed)
        def sense(signals):
            key=signals.tobytes()
            if key not in self.memo:
                raw=self.cell.terminal(self.w,signals)
                self.memo[key]=(raw-self.cell.base)/self.cell.slope
            center=self.memo[key]+rng.uniform(-eps,eps,len(signals))
            # An empirical numerical allowance in normalized quote units.
            delta=eps+1.e-12
            return center,center-delta,center+delta
        return sense


def graph_cases():
    cell=Cell()
    rows=[]
    for name,w in [('chain3',chain(3)),('chain5',chain(5)),('chain7',chain(7)),('cycle8',cyclic())]:
        n=len(w)
        for step,reference in ((.12,False),(.45,False),(.45,True)):
            oracle=Oracle(w,cell)
            for eps in (0.,1.e-10,1.e-8,1.e-6,1.e-4):
                size=1 if eps==0 else 16
                trials=[];errors=[];bounds=[];completed=[]
                for seed in range(13,13+size):
                    result=identify(n,oracle.noisy(eps,seed),cell,step=step,reference=reference)
                    known=result['solved']
                    a,b=result['lower'][known],result['upper'][known]
                    assert np.all(a<=w[known]) and np.all(w[known]<=b)
                    guess=result['point'][known]
                    np.testing.assert_array_equal(np.sign(w[known]),np.sign(guess))
                    completed.append(len(known))
                    if len(known)==n:
                        errors.append(float(np.max(abs(guess-w))))
                        bounds.append(float(np.max(np.maximum(b-guess,guess-a))))
                    trials.append(result['probes'])
                if eps==0:
                    assert errors and max(errors)<1.e-5
                rows.append(dict(graph=name,n=n,regime='ratio' if reference else 'divide',step=step,noise=eps,
                                 trials=size,complete=len(errors),rows_min=min(completed),rows_max=max(completed),
                                 tests_max=max(trials),max_error=max(errors) if errors else '',
                                 max_radius=max(bounds) if bounds else ''))
    return rows


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=HERE)
    out=p.parse_args().out
    out.mkdir(parents=True,exist_ok=True)
    rows=graph_cases()
    save(out/'graph.csv',rows)
    print('graph cases',len(rows))
