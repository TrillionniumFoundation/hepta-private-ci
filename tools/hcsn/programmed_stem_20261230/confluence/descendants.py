"""Full 32-tag forward after joint edit. Check physical isolation, not only the intended signs."""
import sys,json,tempfile
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from inherit import Readout,plan,sources,read,D,h,K,L,C,S,planes
from forward import stream
def test(store,work):
    root=work/'confluence'
    p=Readout.open(root/'decoded.u8')
    joint,history=plan(p)
    m=json.loads((D/'CHILD.json').read_bytes())
    assert history==m['history']
    prev=(root/'logits.f32').read_bytes()
    assert h(prev)==json.loads((D/'DENSE.json').read_bytes())['score']
    y=np.frombuffer(prev,'<f4').reshape(32,K,C)
    t=read(store,root/'child',m)
    with store.CheckpointReader(root/'parent',cache_chunks=1) as r:
        restored=0
        for name,val in t.items():
            before=r.read_slice(name,0,val.size).reshape(val.shape)
            n=int((val.view('u4')!=before.view('u4')).sum())
            if name not in m['patches']:assert not n
            else:
                assert n==m['patches'][name]['count']
                i=int(name.split('.')[1])
                z=val.copy();z[S]=planes(p.array[i])
                assert z.tobytes()==before.tobytes()
                restored+=n
    out=[]
    for i in range(32):
        v,_=stream(t,np.arange(i*K,(i+1)*K))
        print(i,abs(v).min(),abs(v).max(),file=sys.stderr,flush=True)
        out.append(v)
    z=np.stack(out)
    raw=(z[:L]>0).astype('u1').tobytes()
    assert h(raw)==joint.digest and abs(z[:L]).min()>.90 and abs(z[L:]).max()<.01
    edited=p.array!=joint.array
    dif=abs(z-y)[:L]
    neighbors=np.zeros_like(edited)
    for i,j,k in zip(*np.where(edited),strict=True):neighbors[i,:,k]=True
    def stats(mask):
        x=dif[mask]
        return dict(n=len(x),changed=int(np.count_nonzero(x)),max=float(x.max()),min=float(x.min()),
            flips=int(((z[:L]>0)!=(y[:L]>0))[mask].sum()))
    result=dict(parent=p.digest,child=h(raw),score=h(z.tobytes()),restored=restored,
         legal_min=float(abs(z[:L]).min()),illegal_max=float(abs(z[L:]).max()),
         illegal_drift=float(abs(z[L:]-y[L:]).max()),edited=stats(edited),
         lateral=stats(neighbors&~edited),other=stats(~neighbors),total=len(z)*K)
    assert result['edited']['flips']==13 and not result['lateral']['flips'] and not result['other']['flips']
    assert (root/'decoded.u8').read_bytes()==p.array.tobytes()
    for name,data in [('child.u8',raw),('child.f32',z.tobytes())]:
        with (root/name).open('xb') as f:f.write(data)
    return result
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    work=Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as td:
        _,store=sources(work/'base',Path(td))
        print(json.dumps(test(store,work),sort_keys=True,indent=1))
