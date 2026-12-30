"""Dual obstruction, overwrite distinguishability and rollback entropy for the pinned role clock."""
from fractions import Fraction as F
from math import gcd,lcm
from pathlib import Path
import sys,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'clock_machine'))
sys.path.insert(0,str(HERE.parent))
from hia_theta import ThetaMemory,Q

class Kernel:
    def __init__(self):
        self.mem=ThetaMemory(backend='hia')
        self.T=np.rint(-np.expm1(-.27*self.mem.rates)*Q).astype('u4')
        self.W=self.mem.weights
        assert len(self.T)==27 and np.count_nonzero(self.T==Q)==9
from clock import load
X=Q//2

def advance(a,d,t):
    return (a*(Q-t)+np.asarray(d)[...,None]*X*t)//Q

def steady(a,t):
    return X-np.minimum(np.maximum(0,X-a),(Q-1)//t)

def gain(a,w):
    return np.rint(np.minimum(65536.,(a@w)/128)).astype(int)

# These were discovered via a post-hoc LP. They are proof inputs, never used as model weights.
INDEX=[3912,12418,12628,14114,14395,15924,21331,24565,39379,39661,43754,
       22,10505,14185,17174,26607,33415,45723,50089,52140,55959,58642]

def dual():
    g=load().levels()[10][INDEX].astype('i8')
    assert np.all((g>0)&(g<65536))
    digit=np.asarray([[i//(3**r)%3 for r in reversed(range(10))] for i in INDEX])
    design=np.column_stack((np.ones(len(g),dtype=int),digit==1,digit==2))
    a=[[F(int(u)) for u in row] for row in design.T]
    for pos in range(21):
        i=next(i for i in range(pos,21) if a[i][pos])
        a[i],a[pos]=a[pos],a[i]
        a[pos]=[x/a[pos][pos] for x in a[pos]]
        for j in range(21):
            if j!=pos:a[j]=[x-a[j][pos]*y for x,y in zip(a[j],a[pos],strict=True)]
    u=[row[-1] for row in a]+[F(-1)]
    den=lcm(*(x.denominator for x in u))
    v=[int(x*den) for x in u]
    v=[x//gcd(*v) for x in v]
    assert all(sum(int(f)*x for f,x in zip(row,v,strict=True))==0 for row in design.T)
    defect=abs(sum(x*int(z) for x,z in zip(v,g,strict=True)))
    norm=sum(map(abs,v))
    assert 2*defect>norm
    return dict(address=INDEX,gain=g.tolist(),coefficients=v,absolute_defect=defect,
                norm=norm,lower_tick=defect/norm,additive_coordinates=design.shape[1])

def rollback(k):
    t=[F(int(x),Q) for x in k.T]
    w=[F(float(q)) for q in k.W]
    h=[sum(a*b*(1-b)**i for a,b in zip(w,t)) for i in range(3)]
    total=sum(w)
    odd=(total-h[0]+h[1])/2
    after_zero=(total-h[0]-h[1]+h[2])/2
    assert odd<F(35,100) and after_zero<F(29,100)
    assert after_zero+h[0]/2<F(49,100)
    assert 65536*h[0]-total/128>25000
    addr=np.array([0])
    counts=[1]
    for i,y in enumerate(load().levels()[1:]):
        choices=3*addr[:,None]+np.arange(3)
        v=y[choices]
        assert (v[:,1]>v[:,0]).all() and (v[addr%3==0,2]>v[addr%3==0,1]).all()
        addr=np.r_[choices[:,:2].reshape(-1),choices[addr%3==0,2]]
        counts.append(len(addr))
        if i:assert counts[-1]==2*counts[-2]+counts[-3]
    return dict(H=list(map(float,h)),bound_before_01=float(odd),bound_after_zero=float(after_zero),
                before_clip_1_after_zero=float(after_zero+h[0]/2),
                admissible_counts=counts,rate_bits=float(np.log2(1+np.sqrt(2))))

def set_only(k):
    t=k.T.astype('i8')
    a=advance(np.zeros(27,dtype='i8'),np.arange(3),t)
    impulses=[]
    m=1.
    for lag in range(5000):
        y=gain(a,k.W).tolist()
        if len(set(y))!=3:break
        raw=a@k.W/128
        m=min(m,float(np.min(np.abs(raw-np.floor(raw)-.5))))
        impulses.append(y)
        a=advance(a,0,t)
    assert len(impulses)==1180 and m>1e-8
    calls=0
    def hia(a,d):
        nonlocal calls
        b=np.broadcast_to(np.asarray(d)[...,None]*X,a.shape)
        args=np.broadcast_arrays(a,b,t)
        u=np.array([k.mem._fn(int(x),int(y),int(z)) for x,y,z in zip(*(v.flat for v in args),strict=True)]).reshape(a.shape)
        calls+=u.size
        assert np.array_equal(advance(a,d,t),u)
        return u
    out=[]
    for prefix in (17,18):
        a=np.zeros((3,27),dtype='i8')
        for _ in range(prefix):a=hia(a,2)
        a=hia(a,np.arange(3))
        limit=steady(a,t)
        assert np.array_equal(limit,hia(limit,1))
        b=limit
        for j in [2,0,0]:b=hia(b,j)
        real=[sum(F(float(q))*int(x) for q,x in zip(k.W,row,strict=True))/128 for row in b]
        exact=[round(z) for z in real]
        assert exact==gain(b,k.W).tolist()
        assert exact[18-prefix]<exact[19-prefix]
        out.append(dict(twos=prefix,before_tail=gain(limit,k.W).tolist(),
            final_unrounded=list(map(float,real)),final_gain=exact,
            changed_mode=np.flatnonzero(limit[18-prefix]!=limit[19-prefix]).tolist()))
    assert all(a[0]==0 and 0<a[1]<a[2] for a in impulses)
    return dict(impulse_positions=len(impulses),last_separated=impulses[-1],
                first_collision=y,min_half_gap=m,steady_steps_upper=X,filler=1,tail='200',
                hia_calls=calls,probes=out)

def collision():
    for n,a in enumerate(load().levels()):
        for at in range(n):
            w=3**(n-at-1)
            seen={}
            for i,y in enumerate(a):
                d=i//w%3
                key=(int(y),d)
                for value in range(3):
                    j=i+(value-d)*w
                    if (key,value) in seen:
                        old,z=seen[key,value]
                        if z!=a[j]:
                            return dict(n=n,age_index_zero_based=at,a=old,b=i,old_digit=d,new_digit=value,
                                        shared_gain=int(y),after=[int(z),int(a[j])])
                    seen[key,value]=(i,a[j])
    raise AssertionError('no separation')

def summarize():
    k=Kernel()
    return dict(additive=dual(),pop=rollback(k),edit=set_only(k),same_gain_and_digit=collision())

if __name__=='__main__':print(json.dumps(summarize(),sort_keys=True,indent=1))
