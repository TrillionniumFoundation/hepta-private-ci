"""NumPy CPU evaluation. Read historical and new events, journal matched controls."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from scipy.special import expit, exprel
from tools.hcsn.renewal_organ_20261229 import forge, ink, hepta_q24 as h


def coefficients(drive, time, cfg):
    dt = cfg.dt_min + (cfg.dt_max - cfg.dt_min)*expit(time)
    x = .825-drive
    y = np.maximum(x, 0)
    z = np.exp(-y)
    gap = -np.expm1(-y)
    call = np.clip(gap**2 * (469/2474*(2+z) + 2944/11133*(3+2*z+z*z))
                   + 640/3711*(y*z**4-gap), 0, 1)
    put = np.clip((1+3*y)*np.exp(-3*y), 0, 1)
    hit = np.where(x >= 0, (.625+.5*y)*z*z, 1-.375*np.exp(2*np.minimum(x,0)))
    lam = .5 + hit
    a = .5 / lam
    b = (3*call + 9*put + 4*a*hit)/16
    da, db = np.exp(-lam*dt), np.exp(-.75*dt)
    g = .1875*hit*dt*db*exprel((.75-lam)*dt)
    return db, g, -np.expm1(-.75*dt)*b-g*a, da, -np.expm1(-lam*dt)*a


def step_pair(x, block, cfg):
    norm = x / np.sqrt(np.mean(x*x, -1, keepdims=True) + cfg.rms_eps)
    def linear(z, name):
        return z @ block[name+'.weight'].T + block[name+'.bias']
    db, g, rb, da, ra = coefficients(linear(norm,'drive'), linear(norm,'time'), cfg)
    b, a = cfg.initial_boundary, cfg.initial_ready
    out = np.empty_like(x)
    for i in range(x.shape[1]):
        b, a = db[:,i]*b + g[:,i]*a + rb[:,i], da[:,i]*a + ra[:,i]
        out[:,i] = 6*(b-.375)
    return x + cfg.effective_residual_scale*linear(out*expit(linear(norm,'gate')), 'out')


def readout(x, head, labels):
    s = x[:,0] @ head[0].T + x[:,1] @ head[1].T
    return ink.pool(s, labels)


def run(root, size, events):
    folder = Path(root) / size
    manifest = json.loads((folder/'manifest.json').read_text())
    cfg = forge.program.config_for(size)
    if manifest['source'] != forge.pin() or manifest['preset'] != size:
        raise ValueError('source mismatch')
    used = set()
    def get(name):
        path = folder / (name+'.npy')
        spec = manifest['tensors'][name]
        if forge.sha(path) != spec['sha256']:
            raise ValueError('bad tensor '+name)
        w = np.load(path, mmap_mode='r', allow_pickle=False)
        if list(w.shape) != spec['shape'] or w.dtype != '<f4':
            raise ValueError('bad shape or precision')
        used.add(name)
        return w
    if events.shape[1:] != (2,32) or not np.isfinite(events).all() or abs(events).max()>1:
        raise ValueError('two bounded events required')
    e = events @ get('input_projection.weight').T + get('input_projection.bias')
    labels = ink.bank()[1]
    head = get('ink.weight')
    zero = readout(e, head, labels)
    for i in range(cfg.layers):
        b = {s+'.'+t: get(f'blocks.{i}.{s}.{t}') for s in ('drive','gate','out','time')
             for t in ('weight','bias')}
        for j in range(0, len(e), 192):
            e[j:j+192] = step_pair(e[j:j+192], b, cfg)
    if used != set(manifest['tensors']) or not np.isfinite(e).all():
        raise ArithmeticError('incomplete or nonfinite forward')
    return zero, readout(e, head, labels), len(used)


def score(pred, truth):
    cm = np.zeros((10,10), np.int64)
    np.add.at(cm,(truth,pred),1)
    return dict(correct=int(np.trace(cm)), n=len(pred), confusion=cm.tolist(),
                pred_sha256=sha256(pred.astype('u1').tobytes()).hexdigest())


def evaluate(root, size, output):
    import sklearn
    from sklearn.datasets import load_digits
    data = load_digits()
    x = ink.features(data.images)
    base = ink.cheap(x)
    zero, full, used = run(root, size, x)
    y = data.target
    predictions = np.stack([s.argmax(axis=1) for s in (base,zero,full)])
    right = predictions == y
    m = Path(root)/size/'manifest.json'
    digest = sha256(data.images.astype('u1').tobytes()+y.astype('u1').tobytes())
    ordered = np.sort(base, axis=1)
    deviation = np.max(abs(base-full),axis=1)
    certified = (ordered[:,-1]-ordered[:,-2]) > 2*deviation
    if np.any(certified & (predictions[0]!=predictions[2])):
        raise AssertionError('inconsistent margins')
    receipt = dict(dataset='sklearn.load_digits', dataset_sha256=digest.hexdigest(),
        sklearn=sklearn.__version__, numpy=np.__version__, preset=size, consumed=used,
        manifest_sha256=forge.sha(m), tensors=json.loads(m.read_text())['total'],
        scores=dict(zip(['cheap','projection','full'],[score(p,y) for p in predictions])),
        paired_wins=int((right[2]&~right[0]).sum()), paired_losses=int((~right[2]&right[0]).sum()),
        disagreement_indices=np.flatnonzero(predictions[0]!=predictions[2]).tolist(),
        max_projection_delta=float(abs(zero-base).max()),max_full_delta=float(deviation.max()),
        empirical_margin_invariant=int(certified.sum()),
        q24_example=dict(features=h.feature_digests(h.quantize(x[0].ravel().tolist())),
            representation=h.representation(h.quantize(full[0].tolist()),h.quantize(zero[0].tolist()))))
    output.mkdir(exist_ok=True,parents=True)
    np.savez(output/(size+'.npz'),full=full,cheap=base,projection=zero)
    (output/(size+'.json')).write_text(json.dumps(receipt,indent=1)+'\n')
    print(size, [v['correct'] for v in receipt['scores'].values()],
          receipt['paired_wins'],receipt['paired_losses'],flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('root', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('sizes', nargs='+', choices=forge.program.PRESETS)
    args = p.parse_args()
    for name in args.sizes:
        evaluate(args.root, name, args.output)
