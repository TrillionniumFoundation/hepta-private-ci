"""Single-boundary transmission, bounded analog errors and quantized decision certificates."""
from pathlib import Path
import os
os.sched_setaffinity(0,{0})
import json,itertools,hashlib,sys
import numpy as np
from threadpoolctl import threadpool_info
from scipy.spatial.distance import pdist,cdist
from hidden_solve.cross.run import standardized,encode,targets
from hidden_solve.radial.run import grouped
from hidden_solve.audio.run import data
from hidden_solve.run import digest
from hidden_solve.deep.run import mx
from hidden_solve.deploy import Lean
from ..relay.run import Relay,alpha,x0,hi,lo

here=Path(__file__).resolve().parent
base=here.parent.parent
N=480
modes=('zero','span','range','scaled','kernel','sphere','fisher','raw96')
bits=(0,2,3,4,6,8,10,12,16)

def unit(x):
    norm=np.linalg.norm(x,axis=1,keepdims=True)
    assert norm.min()>1.e-10
    return x/norm

def affine_emit(m,x):
    # Exact closed-form substitution, then check both original physical probes.
    B=m.B0+(m.B1-m.B0)*np.exp(-alpha*(x-x0))
    c=np.log(B/m.b)
    j,l,_,_=m.geometry(c)
    q=m.normalized(B)
    G=1.5*np.exp(alpha*(c-hi))-.5*l
    gain=j/(q*G)
    pa=np.exp(-alpha*(x-x0))*l
    pb=m.probe(x-c,'pair')[0]
    residual=j+gain*(.5*pa-1.5*pb)
    discrepancy=mx(residual)
    assert np.min(x-c)>0 and gain.min()>0 and discrepancy<1.e-10
    return B,discrepancy,gain.min(),gain.max()

def transport(z,noise,radius,p):
    assert z.min()>-1.e-11 and z.max()<1+1.e-11
    w=np.clip(z+noise*radius,0.,1.)
    code=None
    if p:
        n=2**p
        code=np.minimum(np.floor(n*w),n-1).astype(np.uint16)
        w=(code+.5)/n
        radius+=.5/n
    l=np.maximum(0.,w-radius)
    h=np.minimum(1.,w+radius)
    assert np.min(z-l)>-1.e-11 and np.min(h-z)>-1.e-11
    return w,l,h,code

def code_floor(code,teacher):
    _,idx=np.unique(code,axis=0,return_inverse=True)
    table=np.bincount(idx.reshape(-1)*10+teacher,minlength=10*(int(idx.max())+1)).reshape(-1,10)
    return int(len(code)-table.max(1).sum())

def certify(pred,W,l,h):
    # For all class pairs get exact minimum over the enclosing axis-aligned box.
    delta=W.T[:,None,:]-W.T[None,:,:]
    lower=l@np.maximum(delta,0).reshape(100,10).T + h@np.minimum(delta,0).reshape(100,10).T
    lower=lower.reshape(-1,10,10)[np.arange(len(pred)),pred]
    lower[np.arange(len(pred)),pred]=np.inf
    return lower.min(1)>1.e-10

def run_fold(raw,query,y,cell,m,fold):
    X,Q=standardized(raw,query)
    A=encode(X,y)[1]
    H=unit(X@A)
    z=unit(Q@A)
    C=unit(grouped(H,y))
    gamma=.5/np.median(pdist(H,'cosine'))
    k0=np.exp(-2*gamma)
    p=1.-k0
    singular=np.linalg.svd(C,compute_uv=False)
    assert singular[9]<singular[0]*1.e-10 and singular[8]>singular[0]*1.e-10
    inverse=np.linalg.pinv(C,rcond=1.e-10)
    d=gamma*cdist(z,C,'cosine')
    teacher=np.exp(-d)
    K=np.exp(-gamma*cdist(H,C,'cosine'))
    G=np.exp(-gamma*cdist(C,C,'cosine'))
    T=targets(cell,y)
    W=np.linalg.solve(K.T@K/N+.001*G,K.T@T/N)
    scores=teacher@W
    top=scores.argmax(1)
    gap=scores.max(1,keepdims=True)-scores
    denom=p*np.abs(W.T[top,None,:]-W.T[None,:,:]).sum(2)
    gap[np.arange(N),top]=np.inf
    denom[np.arange(N),top]=1.
    radii=(gap/denom).min(1)
    span=m.B1-m.B0
    obs=x0+d/alpha
    B,err,_=m.emit(obs,'pair')
    L=m.emit(np.array([x0+2*gamma/alpha]),'pair')[0][0]
    light,check,low,high=affine_emit(m,obs)
    zero=raw.min(0)
    width=raw.max(0)-zero
    rawz=(query-zero)/width
    reports={'gamma':float(gamma),'kmin':float(k0),'condition':float(singular[0]/singular[8]),
             'scaled_residual':float(check),'original_residual':float(err),
             'gain_min':float(low),'gain_max':float(high),
             'raw_clip':int(((rawz<0.)|(rawz>1.)).sum()),
             'raw_clip_rows':int(((rawz<0.)|(rawz>1.)).any(1).sum()),
             'radius_min':float(radii.min()),'radius_median':float(np.median(radii)),
             'range_width':float(m.B1-L),'scaled_width':float(p*span)}
    rng=np.random.Generator(np.random.PCG64(417030+fold))
    eta=rng.uniform(-1.,1.,size=(len(query),96))
    signals={
        'zero':(B,0.,m.B1),'span':(B,m.B0,span),'range':(B,L,m.B1-L),
        'scaled':(light,m.B0+span*k0,span*p),'kernel':(teacher,k0,p),
        'sphere':(light,m.B0+span*k0,span*p),'fisher':(z,-1.,2.),
        'raw96':(np.clip(rawz,0.,1.),0.,1.)}
    def kernel(h):
        return np.exp(-gamma*(1.-unit(h)@C.T))
    def receiver(mode,center,left,right,off,scale):
        center=off+scale*center
        if mode=='raw96':
            xx=(center*width+zero-raw.mean(0))/raw.std(0)
            return kernel(xx@A),None,None
        left=off+scale*left
        right=off+scale*right
        if mode=='fisher':
            cp=np.maximum(C,0).T
            cn=np.minimum(C,0).T
            lower=np.maximum(-1.,left@cp+right@cn)
            upper=np.minimum(1.,right@cp+left@cn)
            return kernel(center),np.exp(-gamma*(1.-lower)),np.exp(-gamma*(1.-upper))
        if mode in ('scaled','sphere'):
            h=m.normalized(center)
            if mode=='sphere':h=kernel((1.+np.log(h)/gamma)@inverse.T)
            return h,m.normalized(left),m.normalized(right)
        if mode=='kernel':return center,left,right
        return tuple(m.decode(np.clip(v,L,m.B1)) for v in (center,left,right))
    rows={}
    cases=[('norm',0.,b) for b in bits]
    cases+=[('norm',r,b) for r in (.001,.01) for b in (0,4,8)]
    cases+=[('money',r,b) for r in (.001,.01) for b in (0,8)]
    for unitname,r,b in cases:
        name=f'{unitname}_{int(r*1000)}_{b}'
        rows[name]={}
        prior=None
        for method in modes:
            if unitname=='money' and method not in ('span','range','scaled'):continue
            values,offset,scale=signals[method]
            radius=r/scale if unitname=='money' else r
            draw=eta[:,:values.shape[1]]
            center,left,right,code=transport((values-offset)/scale,draw,radius,b)
            h,l,u=receiver(method,center,left,right,offset,scale)
            pred=(h@W).argmax(1)
            if method=='scaled':prior=(code,pred)
            if method=='kernel':
                assert not b or np.array_equal(code,prior[0])
                assert np.array_equal(pred,prior[1])
            flips=int((pred!=top).sum())
            floor=code_floor(code,top) if b and r==0 else None
            if floor is not None:assert floor<=flips
            err=mx(h-teacher)
            cert=None
            if l is not None:
                assert (teacher-l).min()>-1.e-10 and (u-teacher).min()>-1.e-10
                tst=certify(pred,W,l,u)
                assert np.array_equal(pred[tst],top[tst])
                cert=int(tst.sum())
            if method in ('scaled','kernel'):
                assert err<=(radius+(.5/2**b if b else 0.))*p+1.e-10
            rows[name][method]=(pred,flips,cert,err,floor)
    return top,reports,rows

def run(path):
    cfg=json.loads((here/'SOURCE_MANIFEST.json').read_bytes())
    for p,h in cfg['files'].items():assert digest(base/p)==h,p
    assert os.sched_getaffinity(0)=={0} and all(t['num_threads']==1 for t in threadpool_info())
    raw,y,g=data(path,cfg)
    Z=raw.reshape(len(raw),-1)
    cell=Lean()
    m=Relay(cell)
    prior=json.loads((here.parent/'relay/RESULT.json').read_bytes())['studies']['flat_fisher']['models']['teacher']
    summary=dict(manifest=digest(here/'SOURCE_MANIFEST.json'),teacher=prior,folds=[],results={})
    ht=hashlib.sha256()
    for fold,indices in enumerate(itertools.combinations(range(8),4)):
        fit=np.isin(g,indices)
        teacher,stats,rows=run_fold(Z[fit],Z[~fit],y[fit],cell,m,fold)
        ht.update(teacher.astype('u1').tobytes())
        test=y[~fit]
        assert (teacher==test).sum()==prior['counts'][fold]
        summary['folds'].append(stats)
        for name,methods in rows.items():
            pool=summary['results'].setdefault(name,{})
            for method,(pred,f,c,e,d) in methods.items():
                if method not in pool:
                    pool[method]=dict(hash=hashlib.sha256(),counts=[],flips=[],certified=[] if c is not None else None,
                                      groups=np.zeros(8,dtype=int),max_error=0.,collision_floor=0 if d is not None else None)
                o=pool[method]
                o['hash'].update(pred.astype('u1').tobytes())
                ok=pred==test
                o['groups']+=np.bincount(g[~fit][ok],minlength=8)
                o['counts'].append(int(ok.sum()))
                o['flips'].append(f)
                if c is not None:o['certified'].append(c)
                o['max_error']=max(o['max_error'],float(e))
                if d is not None:o['collision_floor']+=d
        if fold%10==0:print('fold',fold,flush=True)
    assert ht.hexdigest()==prior['winner_hash']
    for pool in summary['results'].values():
        for item in pool.values():
            item['hash']=item['hash'].hexdigest()
            item['groups']=item['groups'].tolist()
            item['accuracy']=sum(item['counts'])/(70*N)
    return summary

if __name__=='__main__':
    output=run(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('x') as f:json.dump(output,f,allow_nan=False,separators=(',',':'))

