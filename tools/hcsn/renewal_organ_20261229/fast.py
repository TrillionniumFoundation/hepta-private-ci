"""Factorized DCT diagnostic. Different rounding from the stored-matrix run."""
import argparse
from pathlib import Path
import json
import numpy as np
from scipy.fft import dct,idct
from scipy.special import expit
from sklearn.datasets import load_digits
import forward
import ink
import forge
from pack import indices


def fast_step(x, i, get, cfg):
    y = x / np.sqrt((x*x).mean(axis=-1,keepdims=True)+cfg.rms_eps)
    def site(name):
        rows,cols = indices(cfg.width,i,name)
        arg = np.ascontiguousarray(np.take(y, np.argsort(cols),axis=-1))
        p = np.take(idct(arg,norm='ortho',workers=1),rows,axis=-1)
        return p*(.25 if name=='drive' else .125)+get(f'blocks.{i}.{name}.bias')
    db,g,r,da,u = forward.coefficients(site('drive'),site('time'),cfg)
    b,a = cfg.initial_boundary,cfg.initial_ready
    for j in range(2):
        b,a = db[:,j]*b+g[:,j]*a+r[:,j], da[:,j]*a+u[:,j]
        db[:,j] = b
    mix = (6*(db-.375))*expit(site('gate'))
    return x+cfg.effective_residual_scale*(.001*dct(mix,norm='ortho',workers=1)
                                          +get(f'blocks.{i}.out.bias'))


def run(root,size,events):
    cfg = forge.program.config_for(size)
    d = root/size
    m = json.loads((d/'manifest.json').read_text())
    if m['source']!=forge.pin() or m['preset']!=size:
        raise ValueError('wrong source or size')
    cache = {}
    def get(n):
        if n not in cache:
            path=d/(n+'.npy')
            if forge.sha(path)!=m['tensors'][n]['sha256']:
                raise ValueError(n)
            cache[n]=np.load(path,allow_pickle=False)
        return cache[n]
    e = events@get('input_projection.weight').T + get('input_projection.bias')
    head = get('ink.weight')
    labels = ink.bank()[1]
    control = forward.readout(e,head,labels)
    for i in range(cfg.layers):
        for j in range(0,len(e),192):
            e[j:j+192] = fast_step(e[j:j+192],i,get,cfg)
        if i%8==7:
            print(size,i+1,flush=True)
    return control,forward.readout(e,head,labels)


def evaluate(root,size,dst):
    data = load_digits()
    x = ink.features(data.images)
    cheap = ink.cheap(x)
    proj,full = run(root,size,x)
    cfg = forge.program.config_for(size)
    a = x[:3]@np.load(root/size/'input_projection.weight.npy').T
    # Compare a matched single layer at each end, using stored matrices.
    deltas = []
    for i in (0,cfg.layers-1):
        def get(n):
            return np.load(root/size/(n+'.npy'),allow_pickle=False)
        block = {s+'.'+t:get(f'blocks.{i}.{s}.{t}') for s in ('drive','gate','out','time')
                 for t in ('bias','weight')}
        delta = float(abs(forward.step_pair(a,block,cfg)-fast_step(a,i,get,cfg)).max())
        if delta>2e-6:
            raise ArithmeticError(delta)
        deltas.append(delta)
    y = data.target
    scores = {k:forward.score(v.argmax(1),y) for k,v in
              zip(('cheap','projection','factorized'),(cheap,proj,full))}
    v = (full.argmax(1)==y)
    c = (cheap.argmax(1)==y)
    out=dict(preset=size,mode='DCT factorization, CPU F32, different rounding',scores=scores,
        paired_wins=int((v&~c).sum()),paired_losses=int((~v&c).sum()),
        max_control_delta=float(abs(full-cheap).max()),stored_layer_probes=deltas,
        changed=np.flatnonzero(full.argmax(1)!=cheap.argmax(1)).tolist())
    dst.mkdir(exist_ok=True,parents=True)
    np.savez(dst/(size+'.npz'),full=full,cheap=cheap,projection=proj)
    (dst/(size+'.json')).write_text(json.dumps(out,indent=1)+'\n')
    print(size,[r['correct'] for r in scores.values()],deltas,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('dst',type=Path)
    p.add_argument('sizes',nargs='+')
    a=p.parse_args()
    for name in a.sizes:
        evaluate(a.root,name,a.dst)
