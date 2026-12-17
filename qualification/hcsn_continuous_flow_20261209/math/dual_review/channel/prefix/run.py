"""Pack and replay a bit-plane stream that stops only on a shared certificate or cap."""
from pathlib import Path
import os
os.sched_setaffinity(0,{0})
from fractions import Fraction
import hashlib,itertools,tempfile,ctypes,subprocess,json,sys
import numpy as np
from scipy.spatial.distance import pdist,cdist
from threadpoolctl import threadpool_info
from ..run import (base,data,Lean,Relay,unit,encode,standardized,targets,grouped,digest,
                   x0,alpha,affine_emit)
here=Path(__file__).resolve().parent
Q=1<<28
S=1<<26
P=24
FULL=1<<P
N=480

def decoder(temp):
    so=temp/'decode.so'
    subprocess.run(['cc','-O3','-std=c99','-fPIC','-shared',str(here/'unpack.c'),'-o',str(so)],check=True)
    lib=ctypes.CDLL(str(so))
    byte=np.ctypeslib.ndpointer(dtype=np.uint8,flags='C_CONTIGUOUS')
    i64=np.ctypeslib.ndpointer(dtype=np.int64,flags='C_CONTIGUOUS')
    lib.stream.argtypes=[byte,ctypes.c_int64,i64,i64,ctypes.c_int64,byte,byte,byte,ctypes.c_int]
    lib.stream.restype=ctypes.c_int64
    return lib

def lattice(W,e):
    # Floor the exact coefficients corresponding to the binary64 model constants.
    a=np.zeros((10,10,10),dtype=np.int64)
    b=np.zeros((10,10),dtype=np.int64)
    r=Fraction(float(e))
    t=[[Fraction(float(v)) for v in row] for row in W]
    for i in range(10):
        for j in range(10):
            d=[row[i]-row[j] for row in t]
            a[i,j]=[(S*(1-r)*v).__floor__() for v in d]
            b[i,j]=(S*r*sum(d)).__floor__()
    safety=int(np.max(abs(b)+abs(a).sum(2)))*Q
    assert safety<2**63-1
    return a,b,safety

def predictor(a,b,L,H):
    g=L@np.maximum(a,0).reshape(100,10).T+H@np.minimum(a,0).reshape(100,10).T
    f=g.reshape(-1,10,10)+b*Q
    f[:,np.arange(10),np.arange(10)]=2**63-1
    worst=f.min(2)
    return worst.argmax(1),worst.max(1)>0

def forward(z,err,delta,mode,m,low,e,C,a,b,noise):
    u=np.clip(z+err*noise,0.,1.)
    full=np.minimum(np.floor(u*FULL).astype(np.int64),FULL-1)
    pred=np.zeros(len(z),int)
    cert=np.zeros(len(z),bool)
    depth=np.zeros(len(z),int)
    for p in range(1,P+1):
        idx=np.flatnonzero(~cert)
        if not len(idx):break
        h=full[idx]>>(P-p)
        r=Q>>p
        L=np.maximum(h*r-delta,0)
        H=np.minimum((h+1)*r+delta,Q)
        if mode!='scaled':
            if mode=='range':
                l=m.decode(low+(m.B1-low)*(L/Q))
                v=m.decode(low+(m.B1-low)*(H/Q))
            else:
                cp=np.maximum(C,0).T
                cn=np.minimum(C,0).T
                left=2*L/Q-1.
                right=2*H/Q-1.
                l=e**((1.-np.maximum(-1.,left@cp+right@cn))/2)
                v=e**((1.-np.minimum(1.,right@cp+left@cn))/2)
            L=np.clip(np.floor(Q*(l-e)/(1.-e))-1,0,Q).astype(np.int64)
            H=np.clip(np.ceil(Q*(v-e)/(1.-e))+1,0,Q).astype(np.int64)
        pred[idx],cert[idx]=predictor(a,b,L,H)
        depth[idx]=p
    return full,pred,cert,depth

def check_c(lib,a,b,delta,full,pred,cert,depth):
    planes=(full[:,None,:]>>np.arange(P-1,-1,-1)[None,:,None])&1
    chosen=planes[np.arange(P)[None,:]<depth[:,None]]
    frame=np.packbits(chosen.reshape(-1),bitorder='big')
    lengths,classes,ok=np.empty((3,len(full)),dtype=np.uint8)
    bits=lib.stream(frame,8*len(frame),a,b,delta,lengths,classes,ok,len(full))
    assert np.array_equal(classes,pred) and np.array_equal(ok,cert)
    assert np.array_equal(lengths,depth) and bits==10*depth.sum()
    return frame

def worst_bound(W,k,top,e,radius,delta):
    # For a true normalized coordinate y, any feasible same-prefix coordinate is
    # within 2^-p + sensor error + outward-rounded decoder envelope of y.
    v=W.T[top,None,:]-W.T[None,:,:]
    gap=np.einsum('ijk,ik->ij',v,k)
    gap[np.arange(len(k)),top]=np.inf
    denom=np.maximum((1.-e)*np.abs(v).sum(2),1.e-300)
    bound=((gap-11/S-1.e-10)/denom).min(1)-radius-delta/Q-1.e-11
    sufficient=(bound[:,None]>2.**(-np.arange(1,P+1))[None,:])
    worst=np.where(sufficient.any(1),sufficient.argmax(1)+1,P+1)
    return worst

def replay(path,lib):
    src=here/'SOURCE_MANIFEST.json'
    cfg=json.loads(src.read_bytes())
    for p,h in cfg['files'].items():assert digest(base/p)==h,p
    assert os.sched_getaffinity(0)=={0} and all(t['num_threads']==1 for t in threadpool_info())
    raw,y,g=data(path,cfg)
    Z=raw.reshape(len(raw),-1)
    cell=Lean()
    m=Relay(cell)
    expected=json.loads((here.parent/'RESULT.json').read_bytes())['teacher']['winner_hash']
    teacher_hash=hashlib.sha256()
    report=dict(manifest=digest(src),teacher=expected,Q=Q,S=S,max_depth=P,
                max_int64=0,c_replayed_rows=0,studies={})
    for fold,idx in enumerate(itertools.combinations(range(8),4)):
        mask=np.isin(g,idx)
        X,U=standardized(Z[mask],Z[~mask])
        labels=y[mask]
        A=encode(X,labels)[1]
        H=unit(X@A)
        z=unit(U@A)
        C=unit(grouped(H,labels))
        gamma=.5/np.median(pdist(H,'cosine'))
        e=np.exp(-2*gamma)
        K=np.exp(-gamma*cdist(H,C,'cosine'))
        G=np.exp(-gamma*cdist(C,C,'cosine'))
        W=np.linalg.solve(K.T@K/N+.001*G,K.T@targets(cell,labels)/N)
        d=gamma*cdist(z,C,'cosine')
        k=np.exp(-d)
        top=(k@W).argmax(1)
        teacher_hash.update(top.astype('u1').tobytes())
        a,b,safety=lattice(W,e)
        report['max_int64']=max(report['max_int64'],safety)
        obs=x0+d/alpha
        low=m.emit(np.array([x0+2*gamma/alpha]),'pair')[0][0]
        classic=m.emit(obs,'pair')[0]
        B=affine_emit(m,obs)[0]
        span=m.B1-m.B0
        tx={'scaled':(B-m.B0-e*span)/((1.-e)*span),
            'range':(classic-low)/(m.B1-low),'fisher':(z+1.)/2}
        assert np.max(np.abs(tx['scaled']-(k-e)/(1.-e)))<1.e-11
        noise=np.random.default_rng(417030+fold).uniform(-1.,1.,size=(N,96))[:,:10]
        for mode,signal in tx.items():
            for err in (0.,3.8e-7,.001,.01):
                tag=f'{mode}_{err:g}'
                study=report['studies'].setdefault(tag,dict(correct=[],changed=[],uncertified=[],
                    histogram=np.zeros(P,dtype=int),bits=[],predictions=hashlib.sha256()))
                delta=int(np.ceil(err*Q))+1
                full,pred,cert,depth=forward(signal,err,delta,mode,m,low,e,C,a,b,noise)
                assert np.array_equal(pred[cert],top[cert])
                if mode=='scaled':
                    frame=check_c(lib,a,b,delta,full,pred,cert,depth)
                    report['c_replayed_rows']+=N
                    study.setdefault('packed_hash',hashlib.sha256()).update(frame.tobytes())
                    study.setdefault('packed_bytes',[]).append(len(frame))
                    bound=worst_bound(W,k,top,e,err,delta)
                    assert np.all(depth<=bound) and np.all(cert[bound<=P])
                    hist=study.setdefault('worst_bound',np.zeros(P+1,dtype=int))
                    hist+=np.bincount(bound,minlength=P+2)[1:]
                study['correct'].append(int((pred==y[~mask]).sum()))
                study['changed'].append(int((pred!=top).sum()))
                study['uncertified'].append(int((~cert).sum()))
                study['bits'].append(int(10*depth.sum()))
                study['predictions'].update(pred.astype('u1').tobytes())
                study['histogram']+=np.bincount(depth,minlength=P+1)[1:]
        if fold%10==0:print('fold',fold,flush=True)
    assert teacher_hash.hexdigest()==expected
    for study in report['studies'].values():
        for key in ('predictions','packed_hash'):
            if key in study:study[key]=study[key].hexdigest()
        for key in ('histogram','worst_bound'):
            if key in study:study[key]=study[key].tolist()
        study['mean_bits']=sum(study['bits'])/(N*70)
        study['max_bits']=10*max(i+1 for i,v in enumerate(study['histogram']) if v)
    return report

if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=here) as tmp:
        out=replay(Path(sys.argv[1]),decoder(Path(tmp)))
    with Path(sys.argv[2]).open('x') as f:json.dump(out,f,separators=(',',':'),allow_nan=False)
