"""Public reader for label-free R16 decision inputs. No settlement dependencies."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
from types import SimpleNamespace as B
from itertools import product,combinations
import numpy as np
from scipy.special import gammaincc
import json,csv,hashlib
D=Path(__file__).resolve().parent;O=D/'results';O.mkdir(exist_ok=True)
ROOT=Path(os.getenv('PATH_INPUT',D.parent/'device'))
DAY=86400000;G=15/16;LAGS=(1,250,1000);FEES=(0.,.10,.25,.50)
PINS={'inputs.npz':'9574c7a2c5bb5fa691196e09184f1b4d80b6f05f251b6d9c6871c83d3e7f47ce','states.npz':'dc0468bbe6d94e68b87ae55eb1ef15141ffc5750ab39041ccda8bc674efe0fc2'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def js(n,r):(O/n).write_text(json.dumps(r,indent=2,sort_keys=True,allow_nan=False,default=lambda x:x.tolist())+'\n')
def get(n):return json.loads((O/n).read_text())
def save(n,rows):
    with (O/n).open('w',newline='')as f:w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def patterns(j):
    return np.array([a for a in product([0,1,-1],repeat=4-j)if sum(map(abs,a))<=2],'i1')
def invert(j):
    a=patterns(j);h={tuple(v):i for i,v in enumerate(a)}
    return np.array([h[tuple(-v)]for v in a])
def barrier(P,ms,height):
    # Relative integer levels. Price here is bid+ask in 1/200000 units.
    u=P[:,0];a=(P-u[:,None])*20000;den=height*u
    total=np.zeros(len(P),int);signed=total.copy();first=total.copy();repeat=total.copy()
    hit=np.zeros(len(P),float);center=np.zeros(len(P),bool);last=np.zeros(len(P))
    for i in range(1,24):
        v=a[:,i]
        s=(v>=den).astype(int)-(v<=-den).astype(int)
        new=(first==0)&(s!=0);first[new]=s[new]
        hit[new]=(ms[new,i]-ms[new,0])/(-ms[new,0])
        center|=(first!=0)&(s==0);repeat[center&(first==s)]=1
        gap=v-signed*den;charge=np.sign(gap)*(abs(gap)//den)
        signed+=charge;total+=abs(charge);last[charge!=0]=ms[charge!=0,i]/1000.
    reset=total>abs(signed)
    even=np.column_stack([first!=0,hit,total,reset,center,repeat,last,abs(signed)])
    odd=np.column_stack([first,signed,(a[:,-1]-signed*den)/den,first*reset,first*hit])
    trace=np.column_stack([first,total,signed,repeat,reset])
    return even,odd,trace
def load(k):
    assert k in ('B','C','F')
    for f,h in PINS.items():assert sha(ROOT/f)==h
    with np.load(ROOT/'inputs.npz',allow_pickle=False)as raw,np.load(ROOT/'states.npz',allow_pickle=False)as db:
        order=json.loads(str(raw['order']))
        use=np.repeat([part==k for day,h,part in order],4)
        idx=raw['ix'];m=use[idx]
        tape=np.concatenate([raw['first'][m,None,:],raw['delta'][m]],axis=1).cumsum(1)
        x=B(**{q:db[k+'_'+q]for q in ('t','ix','age','cost','code','state','post','due_mid','fresh')})
        assert np.array_equal(x.ix,use.cumsum()[idx[m]]-1)and np.array_equal(x.t[x.ix]-x.age,raw['anchor'][m])
    x.k=k;x.j=x.ix%4;x.hr=len(x.t)//4;x.mark=x.t[x.ix];x.n=len(x.mark)
    x.h=x.t[::4]//DAY;x.days=np.unique(x.h);x.day=x.mark//DAY
    assert (x.t.reshape(-1,4)//DAY==x.h[:,None]).all()and np.all(np.diff(x.t.reshape(-1,4),axis=1)==900000)
    assert (x.fresh.reshape(-1,4)==x.fresh[::4,None]).all()
    ms=tape[:,:,0];P=tape[:,:,1:].sum(2);end=P[:,-1]
    assert np.array_equal(x.due_mid,end)and (ms[:,-1]==0).all()
    dt=np.diff(ms,axis=1)/1000;assert dt.min()>=10 and dt.max()<=30
    spread=(tape[:,:,2]-tape[:,:,1])*2e4/P
    assert np.max(abs(spread[:,-1]-x.cost))<1e-10
    z=(P-end[:,None])*1.e4/end[:,None];dy=np.diff(z,axis=1)
    beta=9+150*np.sum(dy**2/dt,axis=1);a=13.5
    low=gammaincc(a,beta/3);high=gammaincc(a,beta/27)
    assert np.allclose(np.c_[low,high-low,1-high],x.post,atol=1e-12,rtol=1e-10)
    groups={};theta=x.mark%DAY/DAY*2*np.pi
    groups['clock']=(np.c_[np.cos(theta),np.sin(theta),np.sin(theta*2),np.cos(theta*2),
                               np.cos(np.pi*x.j/2),np.sin(np.pi*x.j/2)],None)
    groups['liquidity']=(np.c_[np.log1p(x.age),np.log1p(x.cost),np.log1p(spread.mean(1)),
                     np.log1p(spread.max(1)),np.log1p(spread.std(1)),dt.mean(1),dt.std(1),
                     np.mean(dy==0,1),spread[:,-1]-spread[:,0]],None)
    groups['belief']=(np.c_[x.post[:,0],np.log1p(x.post[:,2]*1.e6),np.log(beta/(a-1)),
                         np.sqrt(beta/(a-1)),np.mean(abs(dy),1),np.sum(abs(dy)>1,1)],None)
    groups['trend']=(np.c_[np.ptp(z,1),np.mean(np.sign(dy[:,:-1])*np.sign(dy[:,1:]),1)],
                    np.c_[-z[:,0],-z[:,-2],-z[:,-4],-z[:,-9],-z.mean(1),np.mean(np.sign(dy),1),
                          -z[:,-4]+z[:,0]*3/23,z.max(1)+z.min(1)])
    ev=[];od=[]
    for barrier_units in (1,2,4):
        e,o,trace=barrier(P,ms,barrier_units);ev.append(e);od.append(o)
        if barrier_units==2:assert np.array_equal(trace,x.state[:,1:6])
    groups['barrier']=(np.column_stack(ev),np.column_stack(od))
    x.groups=groups;x.features=(sum(a.shape[1]for a,b in groups.values()),sum(b.shape[1]for a,b in groups.values()if b is not None))
    x.raw=tape
    return x
def design(x,drop=''):
    even=np.column_stack([e for n,(e,o)in x.groups.items()if n!=drop])
    odd=np.column_stack([o for n,(e,o)in x.groups.items()if n!=drop and o is not None])
    return np.c_[even,odd],np.c_[even,-odd]
def plan():
    units={k:load(k)for k in 'BCF'};seen=set()
    for x in units.values():
        hours=set(x.t//3600000);assert not seen&hours;seen.update(hours)
    for a,b in [('B','C'),('C','F')]:
        x,y=units[a],units[b]
        assert x.mark.max()+311000<np.min(y.mark-y.age+y.raw[:,0,0])
    return units
if __name__=='__main__':
    for k,x in plan().items():print(k,x.hr,x.n,x.features,x.days.tolist())
