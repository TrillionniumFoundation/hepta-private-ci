"""Physical 8 by 16 transition field next to the resident ReDial counter bank."""
from copy import copy
from itertools import combinations
from pathlib import Path
from hashlib import sha256
import sys,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import redial_serve as r
from redial_serve import h,f,need,SOURCE,UNIT
KEY='blocks.0.out.weight'
ROWS=np.array([303,713,163,853,665,924,298,718,64,952,360,656,75,941,440,576])
COLS=np.arange(141,149)
FIELD=np.ix_(ROWS,COLS)
def keys():
    x=np.zeros((8,32),dtype='<f4')
    for j in range(8):
        x[j,[j+5,j+8]]=-1/np.sqrt(2.)
    return x
def domain(m):
    null=np.zeros((33,32),dtype='<f4')
    for i,pair in enumerate(list(combinations(range(16,31),2))[72:]):
        null[i,list(pair)]=-1/np.sqrt(2.)
    timed=np.zeros((4,32),dtype='<f4')
    for i in range(4):
        timed[i,8+2*i:10+2*i]=-1/np.sqrt(2.)
    protected=f.protected(m)
    groups=(protected[:1017],protected[1017:-32],protected[-32:],f.codes(),timed,
            h.m.codes(2048)[1017:].astype('<f4'),null,r.tags())
    need([len(x) for x in groups]==[1017,129,32,72,4,1031,33,64],'protected set')
    return groups
def digest(m,groups):
    total=sha256()
    for group in groups:
        for i in range(0,len(group),128):
            y=h.m.dense_history(m.w,m.cfg,group[i:i+128,None])[:,0]
            need(y.dtype==np.dtype('<f4') and y.shape[1]==1024,'latent')
            total.update(np.ascontiguousarray(y))
    return total.hexdigest()
def gain(m):
    return np.float32(f.scale(m)*UNIT/f.UNIT)
def carve(m):
    child=copy(m)
    child.w=dict(m.w)
    def new(k):
        name='blocks.0.'+k
        child.w[name]=m.w[name].copy()
        return child.w[name]
    w,b,d=map(new,['gate.weight','gate.bias','drive.bias'])
    out=m.w[KEY]
    need(not np.any(out[:,COLS]) and not np.any(out[ROWS]),'busy')
    for name in ('drive','gate','time'):
        for attr in ('weight','bias'):
            need(not np.any(m.w['blocks.0.'+name+'.'+attr][COLS]),'occupied')
    p=m.w['input_projection.weight'].astype(float)
    x=keys().astype(float)
    w[COLS]=76*np.sqrt(1/64+m.cfg.rms_eps)*(x@np.linalg.solve(p.T@p,p.T))
    b[COLS]=-64.
    d[COLS]=.55
    for a in (w,b,d):a.flags.writeable=False
    y=np.vstack((*domain(m),x))@p.T
    z=y/np.sqrt((y*y).mean(1,keepdims=True)+m.cfg.rms_eps)
    g=z@w[COLS].astype(float).T+b[COLS]
    hot=g[-8:]
    old=g[:-8]
    gap=abs(y[:-8,ROWS]).min()
    mix=z[-8:]@w[:141].astype(float).T+b[:141]
    later=z[-8:]@m.w['blocks.1.gate.weight'][7:].astype(float).T+m.w['blocks.1.gate.bias'][7:]
    scale=m.cfg.effective_residual_scale
    leak=6.2*float(gain(m))*15*scale*np.exp(old+.1).sum(1).max()
    bounds=dict(old=old.max(),hot=hot.diagonal().min(),cold=hot[~np.eye(8,dtype=bool)].max(),
        low=g.min(),minimum=gap,early=mix.max(),later=later.max(),leak=leak,ratio=leak/(2**-37))
    return child,bounds
def read(m):
    c=keys()
    latent=h.m.dense_history(m.w,m.cfg,c[:,None])[:,0]
    v=(latent[:,ROWS].astype(float)-c.astype(float)@m.w['input_projection.weight'][ROWS].astype(float).T)/UNIT
    decoded=np.rint(v)
    err=float(abs(v-decoded).max())
    need(err<.25 and 0<=decoded.min() and decoded.max()<=15,'unclear transition')
    return decoded.astype('i8').tolist(),err
def install(parent,words):
    need(type(words) is list and len(words)==8 and all(type(v) is list and len(v)==16
        and all(type(x) is int and 0<=x<=15 for x in v) for v in words),'rows')
    m=copy(parent)
    m.w=dict(parent.w)
    out=m.w[KEY]=parent.w[KEY].copy()
    out[FIELD]=np.asarray(words,dtype='<f4').T*gain(m)
    out.flags.writeable=False
    seen,err=read(m)
    need(seen==words,'wrong transition')
    return m,err
def patch(m,action,state,old,new):
    need(all(type(i) is int for i in (action,state,old,new)) and 0<=action<8 and
         0<=state<16 and 0<=old<16 and 0<=new<16 and old!=new,'arguments')
    before=read(m)[0]
    need(before[action][state]==old,'precondition')
    child=copy(m)
    child.w=dict(m.w)
    out=child.w[KEY]=m.w[KEY].copy()
    out[ROWS[state],COLS[action]]=np.float32(new)*gain(m)
    out.flags.writeable=False
    before[action][state]=new
    need(read(child)[0]==before and np.count_nonzero(out.view('<u4')!=m.w[KEY].view('<u4'))==1,'patch')
    return child
def probe(path):
    np.seterr(over='raise',invalid='raise')
    m,act=r.bind(path)
    child,b=carve(m)
    groups=domain(m)
    baseline=digest(m,groups)
    result=[]
    for words in [np.zeros((8,16),int),np.full((8,16),15),np.arange(128).reshape(8,16)%16]:
        y,err=install(child,words.tolist())
        result.append(dict(error=err,protected=digest(y,groups)==baseline,
                           action=y.actions()==act,child=y.digest()))
    SOURCE.check()
    return dict(bounds=b,baseline=baseline,rows=sum(map(len,groups)),results=result)
if __name__=='__main__':
    print(json.dumps(probe(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
