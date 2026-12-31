"""Full dense coverage. Run each address as a fresh pair. Keep a checked, resumable file per type."""
from pathlib import Path
import os,sys,tempfile,json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from dense import D,h,tensor,read_manifest,execute,Layout,sources,C,probes

def stage(work,key,store):
    g=Layout(key)
    folder=work/'joint'
    out=folder/('sweep'+key)
    out.mkdir(exist_ok=True)
    ref=json.loads((D/('WRITE_'+g.key+'.json')).read_bytes())
    z=(folder/('project'+g.key+'.f32')).read_bytes()
    assert h(z)==json.loads((D/('PROJECT_'+g.key+'.json')).read_bytes())['score']
    compare=np.frombuffer(z,'<f4').reshape(g.numtypes,g.W,C)
    values={};cache={}
    with read_manifest(store,g,work) as r:
        for name,spec in r.tensors.items():
            b=spec['payload_sha256']
            if b not in cache:
                a=tensor(r,name);a.flags.writeable=False
                cache[b]=a
            values[name]=cache[b].reshape(spec['shape'])
        assert r.manifest['metadata']['target']==h((compare[:g.L]>0).astype('u1').tobytes())
    print('loaded',g.key,sum(v.nbytes for v in cache.values()),file=sys.stderr,flush=True)
    def get(arr,name):return arr[name]
    def run(idx):
        ids=g.W*idx+np.arange(g.W)
        y,log=execute(values,g,ids,fetch=get)
        assert np.isfinite(y).all()
        return y.tobytes()
    scores=[];entries=[]
    for i in range(g.numtypes):
        p=out/f'{i:02d}.f32';s=out/f'{i:02d}.sha256'
        if p.exists() and s.exists():
            b=p.read_bytes()
            assert s.read_text().strip()==h(b)
        else:
            b=run(i)
            if p.exists():assert p.read_bytes()==b
            else:
                with p.open('xb') as f:f.write(b)
            with s.open('x') as f:f.write(h(b)+'\n')
        v=np.frombuffer(b,'<f4').reshape(g.W,C)
        before=compare[i]
        n=int(((v>0)!=(before>0)).sum()) if i<g.L else 0
        entry=dict(tag=i,high=float(abs(v).max()),low=float(abs(v).min()),
             flips=n,drift=float(abs(before-v).max()),score=h(b))
        entries.append(entry);scores.append(v)
        print(key,i,n,entry['low'],entry['high'],entry['drift'],file=sys.stderr,flush=True)
    y=np.array(scores)
    result=dict(size=g.size,manifest=ref['manifest'],tags=entries,score=h(y.tobytes()),
        legal=g.I,illegal=(g.numtypes-g.L)*g.W,valid_bits=g.I*C,
        decoded=h((y[:g.L]>0).astype('u1').tobytes()),flips=sum(t['flips'] for t in entries),
        legal_min=float(abs(y[:g.L]).min()),illegal_max=float(abs(y[g.L:]).max()),
        drift=float(abs(y-compare).max()))
    print(json.dumps(result,indent=1,sort_keys=True),flush=True)
    assert not result['flips'] and result['decoded']==ref['metadata']['target']
    assert result['legal_min']>.90 and result['illegal_max']<.01
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    work=Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as td:
        _,store=sources(work/'base',Path(td))
        stage(work,sys.argv[2],store)
