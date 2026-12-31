"""Sequential full-width execution. No semantic tables or label access in execute()."""
from pathlib import Path
import json,sys,tempfile
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from geometry import D,h,Layout,HEADS,C,ETA,bank,sources,sig
def read_manifest(storage,g,work):
    path=work/'joint'/g.key
    ref=json.loads((D/('WRITE_'+g.key+'.json')).read_bytes())
    assert h((path/'manifest.json').read_bytes())==ref['manifest']
    r=storage.CheckpointReader(path,cache_chunks=2)
    assert r.manifest['metadata']==ref['metadata'] and r.manifest['counts']==ref['counts']
    return r
def tensor(r,key):
    spec=r.tensors[key]
    x=r.read_slice(key,0,spec['numel']).reshape(spec['shape'])
    assert x.dtype==np.float32 and h(x.tobytes())==spec['payload_sha256']
    return x
def execute(r,g,addresses,erase=False,fetch=tensor):
    used=set()
    x=g.pairs(addresses);n=len(addresses)
    def linear(x,key):
        assert key not in used
        used.add(key)
        return x@fetch(r,key+'.weight').T+fetch(r,key+'.bias')
    y=linear(x,'input_projection')
    records=[]
    for i in range(g.L):
        t=f'blocks.{i}.'
        z=y/np.sqrt((y*y).mean(1,keepdims=True)+1e-6)
        d=linear(z,t+'drive')
        time=.05+.95*sig(linear(z,t+'time'))
        mix=sig(linear(z,t+'gate'))
        mask=addresses//g.W!=i
        leak=float(mix[n:][mask].max(initial=0))
        on=float(mix[n:][~mask].max(initial=0))
        b=a=np.full((n,g.W),.5,dtype='<f4')
        for group in (slice(0,n),slice(n,None)):
            if erase:b=a=np.full((n,g.W),.5,dtype='<f4')
            b,a=bank.step(d[group],time[group],b,a)
            assert min(b.min(),a.min())>=0 and max(b.max(),a.max())<=1.
            mix[group]*=6*(b-.375)
        records.append([leak,on,float(abs(d[n:]).max()),float(abs(time[n:]-.35).max())])
        y+=np.float32(1/np.sqrt(g.L))*linear(mix,t+'out')
        assert y.dtype==np.float32 and np.isfinite(y).all()
        del d,time,z,mix,a,b
    z=np.hstack([linear(y,'heads.'+k) for k in HEADS])
    assert len(used)*2==len(r if isinstance(r,dict) else r.tensors) and np.isfinite(z).all()
    return z[n:],np.asarray(records)
def probes(g):
    # Each type-source combination exactly once. The question varies by both coordinates.
    base=np.arange(g.numtypes*g.N)
    return base*128+(23*(base//g.N)+67*(base%g.N)+3)%128
def check(storage,g,work):
    ix=probes(g)
    with read_manifest(storage,g,work) as r:
        y,logs=execute(r,g,ix)
        assert y.shape==(len(ix),C)
    with (work/'joint'/('probe'+g.key+'.f32')).open('xb') as f:f.write(y.tobytes())
    from logic import compile_field
    t,info=compile_field(g,work)
    assert info==json.loads((D/'FIELDS.json').read_bytes())[g.key]
    valid=ix<g.I
    legal=y[valid];other=y[~valid]
    labels=t.reshape(-1,C)[ix[valid]]
    report=dict(size=g.size,ids=h(ix.astype('<i4').tobytes()),scores=h(y.tobytes()),total=len(ix),
      bits=labels.size,legal=len(legal),illegal=len(other),wrong=int(((legal>0)!=labels).sum()),
      min_score=float(abs(legal).min()),illegal_max=float(abs(other).max()),
      stats=['off_gate','on_gate','query_drive','dt_error'],peaks=logs.max(0).tolist())
    print(json.dumps(report,indent=1,sort_keys=True),flush=True)
    assert not report['wrong'] and report['min_score']>.90 and report['illegal_max']<.01
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    work=Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as td:
        prog,storage=sources(work/'base',Path(td))
        check(storage,Layout(sys.argv[2]),work)
