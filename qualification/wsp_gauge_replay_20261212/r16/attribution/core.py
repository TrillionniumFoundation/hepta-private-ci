"""Exploratory T -> F readout and independently enumerated Walsh basis. No model selection."""
import os
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
import hashlib,csv,json
from pathlib import Path
from types import SimpleNamespace as S
from itertools import combinations,product
import numpy as np
D=Path(__file__).resolve().parent
DST=D/'results';DST.mkdir(exist_ok=True)
DEV=Path(os.environ.get('ATTR_DEVICE',D.parent/'device'))
SRC=Path(os.environ.get('ATTR_PATH',D.parent/'path'/'results'))
T_FILE=Path(os.environ.get('ATTR_T','/mnt/data/R13/control/sample.npz'))
PINS={T_FILE:'d48d8d4ebb8eb3ef9a4af42a21b100d02a4b030c57580d836215d797ecea935a',
      DEV/'new.npz':'1bc69f7c57198431b5fece813609f05d97ec54c895f57cf65a3c0481fa678e87',
      DEV/'settlements.npz':'707a50ee0f092a9b00eeb0610e5553ba7c4b6f53fba68dd608e42874889c46d3',
      SRC/'predictions.npz':'bceecf0fc8447c3949136f24f0f5fc07e652c158e1abde00c7404a6eb69e7186',
      SRC/'F_forecasts.csv':'162e2915e84a50677ce7eab9833f21eafcb09b0749ab9faeff559fc15c5351c8'}
DAY=86400000;G=15/16;FEE=.1;LAGS=(1,250,1000);DEC=np.datetime64('2026-12-01').astype(int)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(name,rows):
    with (DST/(name+'.csv')).open('w',newline='')as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def js(name,r):
    (DST/(name+'.json')).write_text(json.dumps(r,sort_keys=True,indent=2,allow_nan=False,default=lambda x:x.tolist())+'\n')
def avg(x):
    ok=np.isfinite(x)
    return x[ok].mean() if ok.any() else None
def odds(f):
    e,o=f;return np.c_[e,o],np.c_[e,-o]
def context(x,which='full'):
    # Only the current observation is used. No reconstructed or future midprices.
    z=x.z-x.z.mean(axis=1,keepdims=True)
    a=z[:,:3];b=z[:,-1:3:-1];t=x.now%DAY*(2*np.pi/DAY)
    clock=np.c_[np.sin(t),np.cos(t),np.sin(2*t),np.cos(2*t),np.eye(4)[x.j]]
    liquid=np.c_[np.log1p(x.cost),np.log1p(x.age)]
    belief=np.c_[x.post[:,0],np.log(np.maximum(x.post[:,2],1e-12))]
    odd=np.empty((x.n,0))
    if which=='clock':return clock,odd
    if which=='liquid':return np.c_[clock,liquid],odd
    if which=='no_z':return np.c_[clock,liquid,belief,x.code//2],2.*(x.code[:,None]%2)-1.
    assert which=='full'
    return np.c_[clock,liquid,belief,x.code//2,.5*(a+b)],np.c_[.5*(b-a),2.*(x.code%2)-1.]
def matrix(t,f,which='full'):
    a,b=odds(context(t,which));c,d=odds(context(f,which))
    train=np.r_[a,b];mu=train.mean(0);s=train.std(0).clip(.01)
    norm=lambda z:((z-mu)/s).clip(-4,4)/np.sqrt(len(mu))
    return S(a=norm(a),b=norm(b),c=norm(c),d=norm(d),mu=mu,s=s)
def solve(X,r,u,Y,R,reg=.03):
    # Fit on T only, interpolate the mean, reflect at both training and inference.
    h=np.r_[X.a[r],X.b[r]];z=np.r_[Y,R]
    assert len(h)==len(z) and len(z)>0
    mu=h.mean(0);m=z.mean(0);v=h-mu;res=z-m
    A=v.T@v+reg*len(v)*np.eye(v.shape[1]);B=v.T@res
    w=np.linalg.solve(A,B);assert abs(A@w-B).max()<2e-10
    return (X.c[u]-mu)@w+m,(X.d[u]-mu)@w+m
def panel(k):
    assert k in ('T','F')
    with np.load(T_FILE if k=='T' else DEV/'new.npz',allow_pickle=False)as data:
        x=S(**{m:data[k+'_'+m]for m in ('t','ix','cost','age','post','z','code')})
    with np.load(T_FILE if k=='T' else DEV/'settlements.npz',allow_pickle=False)as data:
        x.pay=data[k+'_pay'];x.why=data[k+'_missing']if k=='F' and k+'_missing'in data else None
    x.k=k;x.j=x.ix%4;x.now=x.t[x.ix];x.n=len(x.ix);x.day=x.now//DAY
    x.h=x.t[::4]//DAY;x.hr=len(x.h);x.valid=np.zeros(len(x.t),bool);x.valid[x.ix]=True
    x.known=np.isfinite(x.pay[:,:,0]);x.paid=x.known.all(1);x.complete=x.paid[x.ix]
    x.allobs=(x.paid|~x.valid).reshape(-1,4).all(1);x.four=x.paid.reshape(-1,4).all(1)
    assert np.all(np.diff(x.t.reshape(-1,4))==900000)
    assert np.all(np.diff(x.ix)>0)and np.all(x.h[:,None]==x.t.reshape(-1,4)//DAY)
    assert np.array_equal(np.isfinite(x.pay[:,:,1]),x.known)
    assert np.all(~x.known[~x.valid]) and x.pay.shape==(4*x.hr,3,2)
    if x.why is not None:assert np.array_equal(x.known[x.ix],x.why[x.ix]==0)
    x.suffix=np.logical_and.accumulate((x.paid|~x.valid).reshape(-1,4)[:,::-1],1)[:,::-1].reshape(-1)[x.ix]
    assert x.suffix.sum()>=x.allobs[x.ix//4].sum()
    return x
def inputs():
    for p,h in PINS.items():assert sha(p)==h,p.name
    t,f=panel('T'),panel('F')
    assert not np.intersect1d(t.t//3600000,f.t//3600000).size
    assert t.t.max()+311000<f.t.min()-695000
    f.after=f.day>t.h.max();f.hours=f.h>t.h.max()
    assert np.array_equal(f.after,f.hours[f.ix//4])and len(np.unique(f.t))==len(f.t)
    assert np.all(np.diff(f.t)>0)
    return t,f
def strata(f):
    return dict(all_F=np.ones(f.n,bool),after_T=f.after,complete=f.after&f.complete,
                suffix=f.after&f.suffix,hour=f.after&f.allobs[f.ix//4],four=f.after&f.four[f.ix//4],
                complete_nov=f.after&f.complete&(f.day<DEC),complete_dec=f.after&f.complete&(f.day>=DEC))
def ordered(j):return [a for a in product((0,1,-1),repeat=4-j)if sum(map(abs,a))<=2]
def bundles(j):
    index={a:i for i,a in enumerate(ordered(j))}
    for count in (1,2):
        for pos in combinations(range(4-j),count):
            s=np.array(list(product((-1,1),repeat=count)))
            seq=np.zeros((len(s),4-j),'i1');seq[:,pos]=s
            W=np.column_stack([np.ones(len(s)),s]+([s[:,0]*s[:,1]]if count==2 else []))
            assert np.array_equal(W.T@W,np.eye(len(s))*len(s))
            ids=np.array([index[tuple(v)] for v in seq])
            yield S(pos=pos,sign=s,seq=seq,W=W,ids=ids,j=j)
def path(x,b):
    # Assemble only positions where the schedule calls for a trade. Include skipped slots in discount.
    r=np.flatnonzero(x.j==b.j);idx=x.ix[r,None]+np.array(b.pos)
    live=x.valid[idx];known=x.known[idx];miss=live[:,:,None]&~known
    gross=x.pay[idx,:,0];cost=x.pay[idx,:,1]
    y=np.zeros((len(r),len(b.ids),3));next_position=4-b.j
    for i in reversed(range(len(b.pos))):
        k=b.pos[i];disc=G**(next_position-k);next_position=k
        rew=gross[:,i,None,:]*b.sign[None,:,i,None]-cost[:,i,None,:]-FEE
        y=np.where(live[:,i,None,None],np.where(miss[:,i,None,:],-4.,np.clip(rew+disc*y,-4,4)),disc*y)
    y*=G**next_position
    H=~miss.any(1)
    return S(r=r,y=y,live=live,good=H,complete=H.all(1),idx=idx)
def walsh(y,b):
    c=np.einsum('nhg,hd->ndg',y,b.W)/len(b.ids)
    assert np.max(abs(y-np.einsum('ndg,hd->nhg',c,b.W)))<1e-12
    return c
def fit_q(X,a,c):
    Y=a.y.reshape(len(a.r),-1);R=a.y[:,::-1].reshape(Y.shape)
    def train(mask):
        p,q=solve(X,a.r[mask],c.r,Y[mask],R[mask])
        return (.5*(p.reshape(c.y.shape)+q.reshape(c.y.shape)[:,::-1])).clip(-4,4)
    return {'T_constant':np.broadcast_to((.5*(Y+R)).mean(0).reshape(c.y.shape[1:]),c.y.shape),
            'T_direct':train(np.ones(len(Y),bool)),
            'T_paid_constant':np.broadcast_to((.5*(Y+R))[a.complete].mean(0).reshape(c.y.shape[1:]),c.y.shape),
            'T_paid':train(a.complete)}
FACTOR=('T_gate','T_gate_even','T_gate_odd','T_gate_both','O_gate','O_gate_both')
def factor(X,a,c,q):
    # Exploratory response to previously opened losses. Operates before trading.
    # H=all required lagged prices observed, skipped inputs require no settlement.
    H=a.complete
    assert H.all()==False and H.any()
    p0,p1=solve(X,a.r,c.r,H[:,None].astype(float),H[:,None].astype(float))
    pred=np.clip(.5*(p0+p1),0,1)[:,:,None]
    oracle=c.complete[:,None,None].astype(float)
    hole=np.mean(.5*(a.y+a.y[:,::-1])[~H],axis=0)
    paid=q['T_paid_constant'];d=q['T_paid'];even=(d+d[:,::-1])*.5;odd=d-even
    assert abs(H.mean()*paid+(1-H.mean())*hole-q['T_constant']).max()<1e-11
    return {n:(p*v+(1-p)*hole).clip(-4,4)for n,(p,v) in zip(FACTOR,[
         (pred,paid),(pred,even),(pred,paid+odd),(pred,d),(oracle,paid),(oracle,d)],strict=True)}
def archive():
    with np.load(SRC/'predictions.npz',allow_pickle=False)as f:
        names=[n.split('__')[1] for n in f.files if n.startswith('F__')and n.endswith('__q0')]
        assert len(set(names))==len(names)==13
        return {n:{k:f['F__'+n+'__'+k]for k in ('liquidity','trend','outcome','q0','q1','q2','q3','actions')}for n in names}
