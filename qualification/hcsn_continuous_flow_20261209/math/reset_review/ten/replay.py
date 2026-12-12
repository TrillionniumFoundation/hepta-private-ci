"""Reproduce archived weights and independently replay the original physics."""
from . import run as m
import numpy as np, time, json, sys, tempfile, hashlib
from pathlib import Path
def score(x,y,p,mode,L,u=None,bits=0):
    w=time.perf_counter()
    t=time.process_time()
    loss,f,_,_,var=m.evaluate(x,y,p,mode,L,u,bits=bits)
    cpu=time.process_time()-t
    elapsed=time.perf_counter()-w
    a=f.argmax(1).astype('u1')
    return a,dict(correct=int((a==y.argmax(1)).sum()),count=len(x),ce=loss,conditional_variance=var,
       cpu=cpu,wall=elapsed,hash=hashlib.sha256(a.tobytes()).hexdigest(),ties=int(((f==f.max(1,keepdims=True)).sum(1)>1).sum()))
def check(x,y,L):
    rng=np.random.default_rng(307543)
    u=rng.random((len(x),16,4,4))
    p=m.initialize(147)
    dirs=rng.normal(size=(5,m.P))
    dirs/=np.linalg.norm(dirs,axis=1,keepdims=True)
    out={}
    for mode in m.modes:
        loss,f,g,h,_=m.evaluate(x,y,p,mode,L,u,grad=True)
        stats={}
        for eps in (.0001,.00001):
            d=np.array([(m.evaluate(x,y,p+v*eps,mode,L,u)[0]-m.evaluate(x,y,p-v*eps,mode,L,u)[0])/(2.*eps) for v in dirs])
            stats[str(eps)]=m.mx(d-dirs@g)
        assert max(stats.values())<1.e-7
        if mode in m.MIX:
            l0,f0,g0,h0,_=m.evaluate(x,y,p,mode,L,u,grad=True,direct=True)
            stats.update(direct_loss=abs(l0-loss),direct_feature=m.mx(h0-h),direct_output=m.mx(f0-f),direct_gradient=m.mx(g0-g))
            assert m.mx(h0-h)<1.e-6 and m.mx(g0-g)<1.e-6
        out[mode]=stats
    return out
def main(data,out):
    manifest=m.pin()
    raw,y,s=m.raw_data(data/'inputs')
    X=np.c_[raw.astype(float)/50.-1.,np.ones(len(y))]
    Y=np.eye(10)[y]
    assert list(np.bincount(s))==[5995,1499,3498]
    h=m.here
    files=[h/'WEIGHTS.npz',h/'run.py',h/'paths.c',Path(m.old.__file__),h/'PROTOCOL.md',Path(__file__)]
    hashes={str(f.relative_to(m.base)):m.sha(f) for f in files}
    assert m.sha(files[0])=='d5cb93e611136602f22ed528ccc9f82e6eaad9cf42423f12e5062b98ecb1c24b'
    old=np.load(files[0])
    x,a=X[s==0],Y[s==0]
    rows={}
    learned={}
    with tempfile.TemporaryDirectory() as d:
        L=m.Lookup(Path(d))
        stats=check(x[:23],a[:23],L)
        for key in old.files:
            seed,mode=key.split('_',1)
            seed=int(seed)
            t=time.perf_counter()
            c=time.process_time()
            p,extra=m.train(seed,mode,x,a,L)
            cpu=time.process_time()-c
            wall=time.perf_counter()-t
            error=m.mx(p-old[key])
            print(key,error,cpu,flush=True)
            rows[key]=dict(config=extra,cpu=cpu,wall=wall,max_error=error,l2_error=float(np.linalg.norm(p-old[key])))
            learned[key]=p
        for key,p in learned.items():
            seed,mode=key.split('_',1)
            seed=int(seed)
            r=rows[key]
            for i,name in enumerate(('train','calibration','public')):
                x,a=X[s==i],Y[s==i]
                u=None if not m.MIX.get(mode,0) else np.random.default_rng(seed+22000+i).random((len(x),16,4,4))
                pred,r[name]=score(x,a,old[key],mode,L,u)
                new,v=score(x,a,p,mode,L,u)
                r[name].update(retrained_flips=int((pred!=new).sum()),retrained_correct=v['correct'],retrained_ce=v['ce'])
            if mode in m.MIX:
                for k in (8,12):
                    q,r[str(k)]=score(x,a,old[key],mode,L,u,k)
                    r[str(k)]['flips']=int((q!=pred).sum())
                if u is not None:
                    long=np.random.default_rng(seed+22002).random((len(x),16,32,4))
                    _,r['paths32']=score(x,a,old[key],mode,L,long)
                    _,r['mean']=score(x,a,old[key],mode,L)
                    r['paths32']['shared_prefix']=False
        report=dict(hashes=hashes,manifest=manifest,build=L.build,setup=L.setup,table_bytes=L.data.nbytes,
         draws=L.draws,tails=L.tails,check=stats,rows=rows)
        with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
