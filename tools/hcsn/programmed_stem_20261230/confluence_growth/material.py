"""Grow a second physical descendant from 51,744 previously zero response bits."""
from pathlib import Path
from dataclasses import replace
import sys,json,tempfile
import numpy as np
D=Path(__file__).resolve().parent
J=D.parent/'confluence'
sys.path[:0]=[str(J),str(D.parent)]
from assemble import h,S,planes,sources,pack,K,L,C
from forward import read,stream
from reader import Readout
from confluence_budget.budget import base,append,TAIL,Budget
def build(prog,store,root):
    meta=json.loads((J/'CHILD.json').read_bytes())
    before=Readout((root/'child.u8').read_bytes(),meta['metadata']['target'])
    target=append(before.array)
    assert np.array_equal(base(target),before.array)
    law=Budget(target)
    assert law.digest==h(target.tobytes())
    original=read(store,root/'child',meta)
    fixed={};stats={}
    for i,start in TAIL:
        key=f'blocks.{i}.out.weight'
        x=original[key]
        assert np.array_equal(x[S],planes(before.array[i]))
        y=x.copy();y[S]=planes(target[i])
        fixed[key]=y
        stats[key]=dict(physical=int((x.view('u4')!=y.view('u4')).sum()),logical=int(target[i,start:].sum()),
           maximum=float(abs(x-y).max()),before=h(x.tobytes()),after=h(y.tobytes()))
        undo=y.copy();undo[S]=planes(base(target)[i])
        assert undo.tobytes()==x.tobytes()
    assert sum(v['logical'] for v in stats.values())==25107
    def fill(spec,offset,count):
        matrix=fixed.get(spec.name,original[spec.name])
        return matrix.ravel()[offset:offset+count].copy()
    specs=[replace(s,assignment='tagged_joint_01_extended') for s in prog.DirectProgram('0.1B').specs]
    info=dict(meta['metadata'],parent=meta['manifest'],version=h(Path(__file__).read_bytes()),target=law.digest,
             supplement=h((D.parent/'confluence_budget/PATCH.bits.base64').read_bytes()))
    dest=root/'augmented'
    m=store.write_checkpoint(dest,specs,fill,metadata=info,max_chunk_bytes=8<<20)
    return dict(tensors=len(specs),metadata=info,patches=stats,counts=m['counts'],manifest=h((dest/'manifest.json').read_bytes()),
         payloads=h(pack([[y['name'],y['payload_sha256']] for y in m['tensors']])))
def test(store,root,m):
    t=read(store,root/'augmented',m)
    b=(root/'child.f32').read_bytes()
    assert h(b)==json.loads((J/'DESCENDANTS.json').read_bytes())['score']
    x=np.frombuffer(b,'<f4').reshape(32,K,C)
    before=Readout((root/'child.u8').read_bytes(),json.loads((J/'CHILD.json').read_bytes())['metadata']['target'])
    z=append(before.array)
    assert h(z.tobytes())==m['metadata']['target']
    ys=[]
    for i in range(32):
        y,_=stream(t,np.arange(i*K,(i+1)*K))
        print(i,float(abs(y).min()),float(abs(y).max()),file=sys.stderr,flush=True)
        ys.append(y)
    y=np.array(ys)
    raw=(y[:L]>0).astype('u1')
    assert np.array_equal(z,raw) and abs(y[:L]).min()>.90 and abs(y[L:]).max()<.01
    model=Budget(raw)
    main=Readout(base(raw).tobytes(),before.digest)
    assert main.digest==before.digest and model.digest==m['metadata']['target']
    dif=abs(y[:L]-x[:L]);changed=z!=before.array
    masks={'new':changed,'old':~changed,'reserved':np.zeros_like(changed)}
    for i,k in TAIL:masks['reserved'][i,k:]=True
    masks['consumer']=~masks['reserved']
    def diag(mask):
        a=dif[mask]
        return dict(n=len(a),shifted=int((a!=0).sum()),max=float(a.max()),flips=int(((x[:L][mask]>0)!=(y[:L][mask]>0)).sum()),
                 low=float(abs(y[:L][mask]).min()))
    with (root/'augmented.u8').open('xb') as f:f.write(raw.tobytes())
    with (root/'augmented.f32').open('xb') as f:f.write(y.tobytes())
    return dict(manifest=m['manifest'],target=model.digest,previous=main.digest,dense=h(y.tobytes()),
         diagnostic={k:diag(v) for k,v in masks.items()},illegal_max=float(abs(y[L:]).max()),
         changes_by_layer=[diag(np.broadcast_to((np.arange(L)==i)[:,None,None],changed.shape)) for i in range(L)])
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    phase,work=sys.argv[1:]
    root=Path(work)/'confluence'
    with tempfile.TemporaryDirectory() as tmp:
        prog,store=sources(Path(work)/'base',Path(tmp))
        if phase=='write':report=build(prog,store,root)
        elif phase=='test':report=test(store,root,json.loads((D/'GROWN.json').read_bytes()))
        else:raise ValueError
        print(json.dumps(report,indent=1,sort_keys=True))
