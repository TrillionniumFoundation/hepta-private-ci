"""Retrospective dual-control readout compiler. No checkpoint edits in place."""
import os
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):os.environ[key]="1"
from pathlib import Path
from types import SimpleNamespace as B
from itertools import product,combinations
import hashlib, json, gzip, csv
import numpy as np
D=Path(__file__).resolve().parent
O=D/'results'; O.mkdir(exist_ok=True)
ROOT=Path(os.environ.get('DATA_ROOT','/mnt/data'))
DATA=ROOT/'R13/control/sample.npz'
WEIGHTS=ROOT/'R14/interaction/weights.npz'
AN=ROOT/'WSP12/hold/inputs.gz'
PINS={DATA:'d48d8d4ebb8eb3ef9a4af42a21b100d02a4b030c57580d836215d797ecea935a',
      WEIGHTS:'a2112950d60333061e7d3c7757c40fe1b6eb3906acdab43d75d6e07657d6012e',
      AN:'d612f4517814a0f435da977f2cb675b2f95849d57dd0b75be860d02310755deb'}
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def hashes():
    for p,h in PINS.items(): assert sha(p)==h,p
def save(name,rows):
    with (O/name).open('w',newline='')as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def js(name,rec):
    (O/name).write_text(json.dumps(rec,sort_keys=True,indent=2,allow_nan=False,default=lambda v:v.tolist())+'\n')
def get(name):return json.loads((O/name).read_text())
DAY=86400000; CLOCK=900000; G=15/16; LAGS=(1,250,1000); FEES=(0.,.1,.25,.5)
TEST='NDYWXZ'; ALL='T'+TEST
def parent():
    with np.load(WEIGHTS,allow_pickle=False)as d:
        return {k[5:]:d[k]for k in d.keys()if k.startswith('edit_')}
def read(k):
    # Schema deliberately excludes labels and settlements.
    src='A' if k in 'ND' else k
    with np.load(DATA,allow_pickle=False)as d:
        t=d[src+'_t'];idx=d[src+'_ix'];days=t//DAY
        keep=(days<20788 if k=='N' else days>=20788 if k=='D' else np.ones(len(t),bool))
        assert np.all(keep.reshape(-1,4)==keep[::4,None])
        sel=keep[idx];ix=keep.cumsum()[idx[sel]]-1
        x=B(**{q:d[src+'_'+q][sel] for q in ('cost','age','code','z','post')})
    x.key=k;x.src=src;x.keep=keep;x.time=t[keep];x.ix=ix;x.mark=x.time[ix];x.anchor=x.mark-x.age
    x.j=ix%4;x.h=x.time[::4]//DAY;x.days=np.unique(x.h);x.n=len(ix);x.hr=len(x.h)
    assert np.all(np.diff(x.time.reshape(-1,4),axis=1)==CLOCK) and np.all(x.h[:,None]==x.time.reshape(-1,4)//DAY)
    assert len(np.unique(x.mark))==x.n and x.age.max()<=5000 and x.age.min()>=0
    return x
def payments(x):
    with np.load(DATA,allow_pickle=False)as d:y=d[x.src+'_pay'][x.keep]
    assert np.all(np.isfinite(y[:,:,0])==np.isfinite(y[:,:,1])) and np.nanmin(y[:,:,1])>=0
    return y
def mids(x):
    # In units of 1/200000. Fail closed if the assumed public quote grid is ambiguous.
    spread=np.arange(1,61);s=20000*spread/x.cost[:,None];unit=np.rint(s).astype(np.int64)
    ok=(unit>=210000)&(unit<=230000)&(abs(unit-s)<1e-4)&((unit-spread)%2==0)
    assert np.all(ok.sum(1)==1)
    return unit[ok],spread[ok.argmax(1)]
def observed_mid():
    with gzip.open(AN,'rt')as f:inp=json.load(f)
    from decimal import Decimal as dec
    quotes={}
    for d in inp['days']:
        for s in d['slots']:
            if not s:continue
            st=s['state'];t,b,a=st['quotes'][-1]
            assert t==0
            b,a=dec(b)*100000,dec(a)*100000
            assert int(b)==b and int(a)==a and b+a==dec(st['reference_mid'])*200000
            quotes[st['anchor_ms']]=(int(a+b),int(a-b))
    checks={}
    for k in 'ND':
        x=read(k);u,p=mids(x);check=np.array([quotes[t] for t in x.anchor])
        assert np.array_equal(check,np.c_[u,p]);checks[k]=len(check)
    return checks
def history(x):
    # Never cross a UTC date or offset. No carry through absent 15-minute states.
    u,_=mids(x);links={t:i for i,t in enumerate(x.mark)}
    raw=np.zeros((x.n,8));dep=np.zeros(x.n,dtype='i4')
    for i,t in enumerate(x.mark):
        for h in range(1,9):
            pre=t-h*CLOCK
            if pre//DAY!=t//DAY or pre not in links:break
            j=links[pre];assert x.anchor[j]<x.anchor[i] and pre% CLOCK==t%CLOCK
            raw[i,h-1]=1e4*(u[i]-u[j])/u[j]
            dep[i]=h
    out=np.column_stack([raw[:,j-1]/(4*np.sqrt(j)) for j in [1,2,4,8]])
    # Signed surprise versus prior half-hour and two-hour averages. Undefined slopes are neutral.
    for h in (2,4,8):
        z=raw[:,0]-(raw[:,h-1]-raw[:,0])/(h-1)
        out=np.c_[out,np.where(dep>=h,z/5,0)]
    return np.clip(out,-4,4),dep
def features(x,w):
    z=x.z-x.z.mean(1,keepdims=True);l=z[:,:3];r=z[:,6:3:-1]
    t=x.mark%DAY/DAY*2*np.pi;h=x.j*np.pi/2
    a=np.c_[.5*(l+r),x.code//2,x.post[:,0],np.log(x.post[:,2].clip(1e-12)),
            x.cost,np.log1p(x.age),np.cos(t),np.sin(t),np.cos(2*t),np.sin(2*t),np.cos(h),np.sin(h)]
    b=np.c_[.5*(r-l),2.*(x.code%2)-1.]
    if x.key=='T':
        assert np.allclose(w['mu'],a.mean(0)) and np.allclose(w['s'],a.std(0).clip(.01)) and np.allclose(w['r'],np.sqrt((b*b).mean(0)).clip(.01))
    a=((a-w['mu'])/w['s']).clip(-4,4);b=b/w['r']
    def tri(v):
        j,k=np.triu_indices(v.shape[1]);return v[:,j]*v[:,k]/np.sqrt(18.)
    x.E=np.c_[a,tri(a),tri(b)]
    x.base=np.c_[b,(b[:,:,None]*a[:,None,:]).reshape(x.n,-1)/np.sqrt(18.)]
    his,x.depth=history(x)
    x.H=np.c_[x.base,his]
    assert x.E.shape==(x.n,129) and x.base.shape==(x.n,60) and x.H.shape==(x.n,67)
    return x
def execute(x,tab):
    # Batch of [policy,observed state,remaining right-1]. Each episode begins with two rights.
    n=len(tab);u=np.zeros((n,4*x.hr,2),dtype='i1');u[:,x.ix]=tab
    r=np.full((n,x.hr),2,dtype='i1');out=np.zeros((n,4*x.hr),dtype='i1')
    for j in range(4):
        a=u[:,j::4];v=np.where(r==2,a[:,:,1],np.where(r==1,a[:,:,0],0))
        out[:,j::4]=v;r-=abs(v)
    assert np.all(r>=0)
    return out
def evaluate(x,w):
    def head(k,F=None):
        if F is None:F=x.E
        return w[k+'_0']+F[:,:len(w[k+'_1'])]@w[k+'_1']
    p=head('gate').clip(.001,.999);a=head('even')-x.cost[:,None]-.1;d=head('odd',x.H)
    B=np.zeros((x.n,2));D=np.zeros((x.n,2))
    for j in range(4):
        use=x.j==j
        b=p*(a+head(str(j)+'_mean'))+(1-p)*head(str(j)+'_hole').clip(-8.,0.)
        delta=p*(d+head(str(j)+'_diff',x.H))
        B[use]=b[use];D[use]=delta[use]
    tab=np.where((p>=.90)&(B+abs(D)>0),np.where(D>=0,1,-1),0).astype('i1')
    return tab,execute(x,tab[None])[0],p[:,0],B,D
def library(w):
    gates={'always':np.r_[1.,np.zeros(129)],'parent':np.r_[w['gate_0'],w['gate_1'][:,0]]}
    def gate(name,k,raw,larger=False,scale=2.):
        v=np.zeros(130);v[1+k]=scale if larger else -scale
        v[0]=.9-v[1+k]*(raw-w['mu'][k])/w['s'][k];gates[name]=v
    for t in (500,1500,3000):gate('age'+str(t),7,np.log1p(t+.5))
    gate('spread2',6,.23);gate('spread3',6,.32);gate('wide',6,.32,True)
    gate('active',4,.5);gate('active90',4,.1);gate('calm',4,.5,True);gate('reset',3,.5,True);gate('unreset',3,.5)
    for t in (.80,.85,.95):
        v=gates['parent'].copy();v[0]+=.9-t;gates['parent'+str(t)]=v
    dirs={}
    for i,n in enumerate(['outer','middle','inner','first']):dirs[n]=np.eye(67)[i]
    for i,n in zip((3,4,6,7),('reset','belief','spread','age')):dirs['first_'+n]=np.eye(67)[4+3*14+i]*np.sqrt(18.)
    for n in ('odd','sign'):dirs['parent_'+n]=np.r_[w[n+'_1'][:,0],np.zeros(7)]
    for i,n in enumerate(['d15','d30','d60','d120','acc30','acc60','acc120']):
        dirs[n]=np.eye(67)[60+i]
        if i<3:dirs[n+'_first']=.75*dirs[n]+.5*dirs['first']
    j=np.arange(4)[:,None];r=np.array([1,2])[None,:]
    tax=(4-j-r).clip(0)/3
    cont={'off':np.zeros((4,2)),'reserve':.75*tax,'reserve2':1.5*tax,
          'last':3.*tax,'one':np.tile([16.,0.],(4,1)),
          'oddslot':np.tile((j%2)*16.,(1,2)),'evenslot':np.tile((1-j%2)*16.,(1,2))}
    # tau+b enters the two continuation advantages written to each slot.
    tau=np.array([0.,.25,.5,.75,1.,1.5,2.])
    a=np.array(list(product(range(len(gates)),range(len(dirs)),(-1,1),range(len(tau)),range(len(cont)))),dtype='i4')
    return B(gn=list(gates),dn=list(dirs),cn=list(cont),gate=np.stack(list(gates.values())),direction=np.stack(list(dirs.values())),
             tau=tau,b=np.stack(list(cont.values())),spec=a,n=len(a))
def policy(L,i):
    g,d,s,t,c=L.spec[i]
    return dict(id=int(i),gate=L.gn[g],direction=L.dn[d],polarity=int(s),threshold=float(L.tau[t]),continuation=L.cn[c])
def compile_weights(w,L,i,wide=None):
    g,d,s,t,c=L.spec[i]
    if wide is None:wide=bool(np.any(L.direction[d,60:]))
    assert wide or not np.any(L.direction[d,60:])
    z={k:v.copy()for k,v in w.items()}
    for k,v in z.items():
        if k not in ('mu','s','r','sign_0','sign_1'):v.fill(0.)
    z['gate_0'][:]=L.gate[g,0];z['gate_1'][:,0]=L.gate[g,1:]
    z['odd_1']=s*L.direction[d,:67 if wide else 60,None]
    for j in range(4):
        z[str(j)+'_mean_0'][:]=.1-L.tau[t]-L.b[c,j]
        z[str(j)+'_hole_0'][:]=-4
        if wide:z[str(j)+'_diff_1']=np.zeros((67,2))
    return z
def batch(x,L,ids=None):
    if ids is None:ids=np.arange(L.n)
    p=(L.gate[:,0,None]+L.gate[:,1:]@x.E.T).clip(.001,.999)
    D=L.direction@x.H.T
    out=np.empty((len(ids),4*x.hr),dtype='i1')
    for i in range(0,len(ids),512):
        h=slice(i,i+512);g,d,s,t,c=L.spec[ids[h]].T
        q=p[g];v=D[d]*s[:,None]
        a=abs(v)-x.cost-L.tau[t,None]
        val=q[:,:,None]*(a[:,:,None]-L.b[c[:,None],x.j])-4*(1-q[:,:,None])
        tab=np.where((q[:,:,None]>=.9)&(val>0),np.where(v[:,:,None]>=0,1,-1),0)
        out[h]=execute(x,tab)
    return out
