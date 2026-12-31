"""Contract the actual stored matrices. Per matching layer, omit numerically silent off-tag residuals."""
from pathlib import Path
import sys,tempfile,json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from dense import read_manifest,tensor,probes,Layout,HEADS,C,D,h,sources,sig,bank

def recover(r,g):
    # No compiler, target answers or basis here. Read all four matrices at every layer.
    used=set()
    def get(k):
        assert k not in used
        used.add(k)
        return tensor(r,k)
    projection=get('input_projection.weight')
    bias=get('input_projection.bias')
    reader=np.vstack([get('heads.'+k+'.weight') for k in HEADS])
    offset=np.hstack([get('heads.'+k+'.bias') for k in HEADS])
    src=g.source.astype('<f4')@projection.T+bias
    def norm(x):return x/np.sqrt(np.mean(x*x,1,keepdims=True)+1e-6)
    src=norm(src)
    outputs=[];traces=[];raw=[]
    for i in range(g.numtypes):
        query=g.pairs(i*g.W+np.arange(128))[128:]@projection.T+bias
        base=query@reader.T+offset
        raw.append(float(abs(base).max()))
        if i>=g.L:
            outputs.append(np.broadcast_to(base,(g.N,128,C)).copy())
            continue
        z=norm(query)
        key=f'blocks.{i}.'
        def reduced(part,tag=False):
            a=get(key+part+'.weight')
            b=get(key+part+'.bias')
            # Check equality of every repeated group in F32 before folding it.
            shapes=(g.N,128,-1)
            for v in (a,b):
                w=v.reshape(shapes)
                assert np.all(w==(w[:1] if tag else w[:,:1]))
            return (a[:128],b[:128]) if tag else (a[::128].copy(),b[::128].copy())
        d,db=reduced('drive')
        t,tb=reduced('time')
        gate,gb=reduced('gate',True)
        out=get(key+'out.weight');ob=get(key+'out.bias')
        assert not ob.any() and not db.any()
        b=a=np.full((g.N,g.N),.5,'<f4')
        b,a=bank.step(src@d.T,.05+.95*sig(src@t.T+tb),b,a)
        drive=z@d.T
        times=.05+.95*sig(z@t.T+tb)
        b,a=bank.step(drive[None],times[None],b[:,None,:],a[:,None,:])
        u=6*(b-.375)
        gate=sig(z@gate.T+gb)
        # Fold the real projection first, then evaluate all N*128 addresses.
        kernel=(reader.astype('f8')@out.astype('f8')).reshape(C,g.N,128)/np.sqrt(g.L)
        zscore=np.einsum('iqs,qj,csj->iqc',u.astype('f8'),gate.astype('f8'),kernel,optimize=True)
        outputs.append(np.asarray(zscore+base[None],dtype='<f4'))
        traces.append([float(abs(drive).max()),float(abs(times-.35).max()),float(abs(kernel).max())])
    assert used==set(r.tensors)
    return np.vstack(outputs).reshape(-1,C),np.array(traces),max(raw)
def main(work,key):
    g=Layout(key)
    with tempfile.TemporaryDirectory() as tmp:
        _,store=sources(work/'base',Path(tmp))
        with read_manifest(store,g,work) as r:
            expected=r.manifest['metadata']['target']
            y,traces,peak=recover(r,g)
    raw=(y[:g.I]>0).astype('u1').tobytes()
    folder=work/'joint'
    z=(folder/('probe'+key+'.f32')).read_bytes()
    assert h(z)==json.loads((D/('PROBE_'+key+'.json')).read_bytes())['scores']
    sample=np.frombuffer(z,'<f4').reshape(-1,C)
    ids=probes(g);ids=ids[ids<g.I]
    err=float(abs(sample[:len(ids)]-y[ids]).max())
    low=float(abs(y[:g.I]).min());high=float(abs(y[g.I:]).max())
    report=dict(tier=g.size,target=h(raw),expected=expected,score=h(y.tobytes()),
         legal=g.I,illegal=g.numtypes*g.W-g.I,bits=len(raw),min_score=low,illegal_peak=high,
         query_head_without_updates=peak,query_drive_dt_kernel_peaks=traces.max(0).tolist(),
         probe_score_drift=err,probe_flips=int(((sample[:len(ids)]>0)!=(y[ids]>0)).sum()))
    print(json.dumps(report,sort_keys=True,indent=1),flush=True)
    assert low>.90 and high<.01 and h(raw)==expected and report['probe_flips']==0
    for k,data in [('read'+key+'.u8',raw),('project'+key+'.f32',y.tobytes())]:
        with (folder/k).open('xb') as f:f.write(data)
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    main(Path(sys.argv[1]),sys.argv[2])
