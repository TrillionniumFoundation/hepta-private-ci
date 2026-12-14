"""Transmit original supervised coordinates as true stationary dual boundaries."""
from pathlib import Path
import os
os.sched_setaffinity(0,{0})
import itertools,tempfile,json,sys,hashlib
import numpy as np
from scipy.spatial.distance import pdist,cdist
from threadpoolctl import threadpool_info
from ..run import (base,Relay,alpha,x0,hi,lo,Lean)

from ..run import (data,unit,encode,standardized,grouped,targets,digest,mx,transport)
from ..audit import Monetary
from ..fisher.run import reader,unpack,forward
from ..prefix.run import Q,FULL,N

here=Path(__file__).resolve().parent
RHOS=(.5,.25,.125)

def shape(q,rho):
    t=1./rho-1.
    return np.where(q<=rho,(q/rho)*np.exp(-t),np.exp((q-1.)/rho))

def emit(z,m,rho):
    t=1./rho-1.
    x=x0+t*(1.-z)/(2.*alpha)
    q=rho+(1.-rho)*(.5+.5*z)
    B=m.B0+(m.B1-m.B0)*q
    c=np.log(B/m.b)
    y=m.normalized(B)
    j,l,jp,_=m.geometry(c)
    G=1.5*np.exp(alpha*(c-hi))-.5*l
    gain=j/(G*shape(y,rho))
    A=l*np.exp(-alpha*(x-x0))
    R=m.probe(x-c,'pair')[0]
    err=mx(j+gain*(.5*A-1.5*R))
    assert err<1.e-10 and gain.min()>0 and (x-c).min()>0
    return B,x,err,gain.min(),gain.max()

def independent(x,o):
    a=np.full_like(x,lo)
    b=np.full_like(x,hi)
    def risk(d):return (6*np.exp(-1.5*d)-1.5*np.exp(-6*d))/4.5
    for _ in range(46):
        c=(a+b)/2
        q=(o.b*np.exp(c)-o.B0)/(o.B1-o.B0)
        j,l=o.coords(c)
        p=np.where(q<.5,2*q/np.e,np.exp(2.*(q-1.)))
        scale=j/((1.5*np.exp(1.5*(c+.004))-.5*l)*p)
        A=l*np.exp(-1.5*(x-.036))
        R=(12./7*risk(x-c+np.log(2.)/1.5)-3./28*risk(x-c))*np.exp(.06)
        res=j+scale*(A-3.*R)/2.
        a=np.where(res<=0.,c,a)
        b=np.where(res>=0.,c,b)
    return o.b*np.exp((a+b)/2)

def analyze(path,lib):
    cfg=json.loads((here/'SOURCE_MANIFEST.json').read_bytes())
    for f,h in cfg['files'].items():assert digest(base/f)==h,f
    assert os.sched_getaffinity(0)=={0} and all(t['num_threads']==1 for t in threadpool_info())
    r=json.loads((here.parent/'RESULT.json').read_bytes())
    prefix=json.loads((here.parent/'fisher/RESULT.json').read_bytes())
    cell=Lean()
    m=Relay(cell)
    o=Monetary()
    raw,y,g=data(path,cfg)
    Z=raw.reshape(len(raw),-1)
    teacher=hashlib.sha256()
    out=dict(manifest=digest(here/'SOURCE_MANIFEST.json'),spans={},tests={},c_replayed=0,bisected=0,
             max_bisection=0.,matched_fixed_hashes=0,matched_prefix_hashes=0)
    for rho in (*RHOS,1./128):
        t=1./rho-1.
        den=np.float32(rho)
        j,l,_,_=m.geometry(np.log((m.B0+rho*(m.B1-m.B0))/m.b))
        G=1.5*np.exp(alpha*(np.log((m.B0+rho*(m.B1-m.B0))/m.b)-hi))-.5*l
        endpoint=float(j/G*np.exp(t))
        with np.errstate(under='ignore',divide='ignore',over='ignore'):
            endpoint32=np.float32(j/G)/np.exp(np.float32(-t))
        out['spans'][str(rho)]=dict(width=(1.-rho)*(m.B1-m.B0),endpoint_gain=endpoint,
            endpoint_exp32=float(np.exp(np.float32(-t))),endpoint_gain32_finite=bool(np.isfinite(endpoint32)))
        if rho in RHOS:
            grid=np.linspace(-1.,1.,1001)
            _,_,res,a,b=emit(grid,m,rho)
            out['spans'][str(rho)].update(max_residual=res,min_gain=float(a),max_gain=float(b),
                                         max_signal=0.,effective_24bit_differences=0)
    for fold,index in enumerate(itertools.combinations(range(8),4)):
        mask=np.isin(g,index)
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
        teacher.update(top.astype('u1').tobytes())
        eta=np.random.default_rng(417030+fold).uniform(-1.,1.,(N,96))[:,:10]
        for rho in RHOS:
            cfg=out['spans'][str(rho)]
            B,x,err,min_gain,max_gain=emit(z,m,rho)
            if rho==.5:
                other=independent(x,o)
                out['max_bisection']=max(out['max_bisection'],float(mx(B-other)))
                out['bisected']+=int(B.size)
            signal=(B-(m.B0+rho*(m.B1-m.B0)))/cfg['width']
            ideal=(z+1.)/2
            cfg['max_signal']=max(cfg['max_signal'],float(mx(signal-ideal)))
            cfg['max_residual']=max(cfg['max_residual'],float(err))
            cfg['min_gain']=min(cfg['min_gain'],float(min_gain))
            cfg['max_gain']=max(cfg['max_gain'],float(max_gain))
            for unitname,radius in [('norm',0.),('norm',3.8e-7),('norm',.001),('norm',.01),
                                    ('money',.001),('money',.01)]:
                tag=f'{rho:g}_{unitname}_{radius:g}'
                err=radius if unitname=='norm' else radius/cfg['width']
                item=out['tests'].setdefault(tag,dict(fixed={}))
                for bits in (0,2,3,4,6,8,10,12,16):
                    h,_,_,code=transport(signal,eta,err,bits)
                    if bits:
                        refcode=transport(ideal,eta,err,bits)[3]
                        assert np.array_equal(code,refcode)
                    pred=(np.exp(gamma*(unit(2*h-1.)@C.T-1.))@W).argmax(1)
                    row=item['fixed'].setdefault(str(bits),dict(accuracy=0,flips=0,hash=hashlib.sha256()))
                    row['accuracy']+=int((pred==y[~mask]).sum())
                    row['flips']+=int((pred!=top).sum())
                    row['hash'].update(pred.astype('u1').tobytes())
                quant=lambda v:np.minimum(np.floor(FULL*np.clip(v+eta*err,0.,1.)).astype(np.int64),FULL-1)
                full=quant(signal)
                cfg['effective_24bit_differences']+=int((full!=quant(ideal)).sum())
                if rho==.5 or unitname=='money':
                    acc=item.setdefault('stream',dict(correct=0,changed=0,uncertified=0,frame=hashlib.sha256(),
                                           bits=0,maximum=0,packed=0))
                    delta=int(np.ceil(Q*err))+1
                    pred,depth,cert,_=forward(full,delta,C,W,gamma,'chord',z,exact)
                    assert np.array_equal(pred[cert],top[cert])
                    frame=unpack(lib,full,delta,C,W,gamma,pred,depth,cert)
                    out['c_replayed']+=len(top)
                    acc['frame'].update(frame.tobytes())
                    acc['correct']+=int((pred==y[~mask]).sum())
                    acc['changed']+=int((pred!=top).sum())
                    acc['uncertified']+=int((~cert).sum())
                    acc['bits']+=int(10*depth.sum())
                    acc['maximum']=max(acc['maximum'],int(10*depth.max()))
                    acc['packed']+=len(frame)
        if fold%10==0:print(fold,flush=True)
    assert out['max_bisection']<1.e-9 and teacher.hexdigest()==r['teacher']['winner_hash']
    out['teacher']=teacher.hexdigest()
    for key,item in out['tests'].items():
        rho,kind,rad=key.split('_')
        for width,row in item['fixed'].items():
            row['hash']=row['hash'].hexdigest()
            row['correct']=row.pop('accuracy')
            if kind=='norm' and float(rad)!=3.8e-7:
                ref=r['results'].get(f'norm_{int(float(rad)*1000)}_{width}')
                if ref:
                    assert ref['fisher']['hash']==row['hash']
                    out['matched_fixed_hashes']+=1
        if 'stream' in item:
            acc=item['stream']
            acc['frame']=acc['frame'].hexdigest()
            if kind=='norm':
                assert acc['frame']==prefix['studies']['chord_'+rad]['packed_hash']
                out['matched_prefix_hashes']+=1
    return out

if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=here) as tmp:out=analyze(Path(sys.argv[1]),reader(Path(tmp)))
    with Path(sys.argv[2]).open('x') as f:json.dump(out,f,separators=(',',':'),allow_nan=False)
