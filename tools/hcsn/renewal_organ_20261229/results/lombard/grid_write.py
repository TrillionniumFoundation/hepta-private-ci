"""Materialize the frozen heads. Refuse accidental access to any partition other than development."""
from pathlib import Path
import numpy as np
from grid_model import fit,predict,read,dump,sha,act,NAMES
from grid_audio_scan import save
def train(core,z,d):
    meta=z['meta']
    x={k:z[k]for k in ('A','V','T','valid')}
    w=fit(core,x,meta)
    raw=dump(w)
    with (d/'weights.json').open('xb')as f:f.write(raw.encode())
    print('weights.json',sha(raw.encode()),flush=True)
    w=read(raw)
    r=predict(core,w,x)
    y=meta[:,2]
    scores={n:int(((r['pred'][:,j]==y)&(y>=0)).sum())for j,n in enumerate(NAMES)}
    changed=w['seed']!=w['edited']
    assert not changed[:,:594].any()and not changed[:,-3].any()
    assert np.array_equal(r['pred'][:,2],r['pred'][:,-1])
    notes=dict(head_shapes={k:v.shape for k,v in w.items()},changed=int(changed.sum()),
        changed_old=int(changed[:,594:749].sum()),changed_new=int(changed[:,749:904].sum()),
        words=int(sum(a.size for a in w.values())),weight_sha=sha(raw.encode()),rows=len(y),
        development_resubstitution_only=scores)
    print('development only',scores,notes['changed'],flush=True)
    save(d/'model_dev.json',notes)
if __name__=='__main__':
    import sys
    from grid_stem import load_core
    with np.load(sys.argv[2],allow_pickle=False)as p:z=dict(p)
    d=Path(sys.argv[3]);d.mkdir(mode=0o700)
    train(load_core(sys.argv[1]),z,d)
