"""Same teacher, stronger certified coding of the original raw Fisher coordinates."""
import os
os.sched_setaffinity(0,{0})
from pathlib import Path
import subprocess,ctypes,itertools,hashlib,tempfile,json,sys
import numpy as np
from threadpoolctl import threadpool_info
from scipy.spatial.distance import cdist,pdist
from ..prefix.run import P,Q,FULL,N
from ..run import base,data,Lean,unit,encode,standardized,targets,grouped,digest

here=Path(__file__).resolve().parent

def reader(temp):
    so=temp/'read.so'
    subprocess.run(['cc','-O3','-std=c99','-fPIC','-shared',str(here/'read.c'),'-o',str(so),'-lm'],check=True)
    lib=ctypes.CDLL(str(so))
    v=np.ctypeslib.ndpointer(dtype=np.uint8,flags='C_CONTIGUOUS')
    f=np.ctypeslib.ndpointer(dtype=float,flags='C_CONTIGUOUS')
    lib.unpack.argtypes=[v,ctypes.c_int64,f,f,ctypes.c_double,ctypes.c_int64,v,v,v,ctypes.c_int]
    lib.unpack.restype=ctypes.c_int64
    return lib

def predict(c,t,C,W,gamma,mode):
    k=np.exp(gamma*(c@C.T-1.))
    y=(k@W).argmax(1)
    d=(W.T[y,None,:]-W.T[None,:,:])*k[:,None,:]
    v=gamma*(t@abs(C).T)
    if mode=='chord':
        f=np.where(d<0.,d*np.cosh(v)[:,None,:],d).sum(2)
        g=gamma*np.where(d<0.,d*(np.sinh(v)/v)[:,None,:],d)@C
    else:
        f=d.sum(2)+(np.minimum(d,0.)*(np.expm1(v)-v)[:,None,:]).sum(2)
        g=gamma*d@C
    gap=f-(abs(g)*t[:,None,:]).sum(2)
    gap[np.arange(len(y)),y]=np.inf
    return y,gap.min(1)

def forward(full,delta,C,W,gamma,mode,z,exact):
    cert=np.zeros(N,dtype=bool)
    pred=np.zeros(N,dtype=int)
    depth=np.zeros(N,dtype=int)
    slack=np.inf
    for p in range(1,P+1):
        idx=np.flatnonzero(~cert)
        if not len(idx):break
        h=full[idx]>>(P-p)
        l=np.maximum(h*(Q>>p)-delta,0)
        r=np.minimum((h+1)*(Q>>p)+delta,Q)
        c=(l+r)/Q-1.
        t=(r-l)/Q
        assert np.all(abs(z[idx]-c)<=t+1.e-14)
        y,lower=predict(c,t,C,W,gamma,mode)
        pred[idx]=y
        cert[idx]=lower>1.e-8
        depth[idx]=p
        real=exact[idx,y,None]-exact[idx]
        real[np.arange(len(idx)),y]=np.inf
        gap=real.min(1)-lower
        slack=min(slack,gap.min())
        assert np.all(gap>-1.e-10)
    return pred,depth,cert,float(slack)

def unpack(lib,full,delta,C,W,gamma,pred,depth,cert):
    bits=(full[:,None,:]>>np.arange(P-1,-1,-1)[None,:,None])&1
    emitted=bits[np.arange(P)[None,:]<depth[:,None]]
    payload=np.packbits(emitted.reshape(-1),bitorder='big')
    l,y,q=np.empty((3,N),np.uint8)
    n=lib.unpack(payload,len(payload)*8,np.ascontiguousarray(C),np.ascontiguousarray(W),gamma,delta,l,y,q,N)
    assert n==depth.sum()*10
    assert np.array_equal(l,depth) and np.array_equal(y,pred) and np.array_equal(q,cert)
    return payload

def run(path,lib):
    source=here/'SOURCE_MANIFEST.json'
    cfg=json.loads(source.read_bytes())
    for f,h in cfg['files'].items():assert digest(base/f)==h,f
    assert os.sched_getaffinity(0)=={0} and all(t['num_threads']==1 for t in threadpool_info())
    raw,y,g=data(path,cfg)
    Z=raw.reshape(len(raw),-1)
    cell=Lean()
    expected=json.loads((here.parent/'prefix/RESULT.json').read_bytes())['teacher']
    out=dict(manifest=digest(source),teacher=expected,studies={},c_replayed_rows=0)
    original=hashlib.sha256()
    for fold,idx in enumerate(itertools.combinations(range(8),4)):
        mask=np.isin(g,idx)
        t=y[mask]
        X,U=standardized(Z[mask],Z[~mask])
        A=encode(X,t)[1]
        H=unit(X@A)
        z=unit(U@A)
        C=unit(grouped(H,t))
        gamma=.5/np.median(pdist(H,'cosine'))
        K=np.exp(-gamma*cdist(H,C,'cosine'))
        G=np.exp(-gamma*cdist(C,C,'cosine'))
        W=np.linalg.solve(K.T@K/N+.001*G,K.T@targets(cell,t)/N)
        exact=np.exp(-gamma*cdist(z,C,'cosine'))@W
        top=exact.argmax(1)
        original.update(top.astype('u1').tobytes())
        noise=np.random.default_rng(417030+fold).uniform(-1.,1.,(N,96))[:,:10]
        for err in (0.,3.8e-7,.001,.01):
            delta=int(np.ceil(Q*err))+1
            full=np.minimum(np.floor(FULL*np.clip((z+1.)/2+err*noise,0.,1.)).astype(np.int64),FULL-1)
            for mode in ('taylor','chord'):
                pred,depth,cert,slack=forward(full,delta,C,W,gamma,mode,z,exact)
                assert np.array_equal(pred[cert],top[cert])
                row=out['studies'].setdefault(f'{mode}_{err:g}',dict(histogram=np.zeros(P,int),changed=[],correct=[],
                    uncertified=[],bits=[],min_gap_slack=1.e9,predictions=hashlib.sha256()))
                if mode=='chord':
                    frame=unpack(lib,full,delta,C,W,gamma,pred,depth,cert)
                    row.setdefault('packed_hash',hashlib.sha256()).update(frame.tobytes())
                    row.setdefault('packed_bytes',[]).append(len(frame))
                    out['c_replayed_rows']+=N
                row['predictions'].update(pred.astype('u1').tobytes())
                row['histogram']+=np.bincount(depth,minlength=P+1)[1:]
                row['bits'].append(int(10*depth.sum()))
                row['changed'].append(int((pred!=top).sum()))
                row['correct'].append(int((pred==y[~mask]).sum()))
                row['uncertified'].append(int((~cert).sum()))
                row['min_gap_slack']=min(row['min_gap_slack'],slack)
        if fold%10==0:print(fold,flush=True)
    assert original.hexdigest()==expected
    for row in out['studies'].values():
        row['mean_bits']=sum(row['bits'])/(70*N)
        row['max_bits']=10*max(i+1 for i,v in enumerate(row['histogram']) if v)
        row['histogram']=row['histogram'].tolist()
        for k in ('packed_hash','predictions'):
            if k in row:row[k]=row[k].hexdigest()
    return out

if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=here) as tmp:r=run(Path(sys.argv[1]),reader(Path(tmp)))
    with Path(sys.argv[2]).open('x') as f:json.dump(r,f,separators=(',',':'),allow_nan=False)
