"""CPU only. First compile with synthetic impulses, then cold load for all tasks."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import numpy as np
from native import Native
from program import compile_heads, episodes, measure, prompts, reference
from protected import edit
from stem import F, Stem, SIZES, check, digest

HERE = Path(__file__).resolve().parent


def save(path, obj):
    with path.open('x') as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write('\n')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(name, out, op):
    model = Stem(name)
    trace = []
    keys, _ = model.run(prompts(), native=op, trace=trace)
    compile_heads(model, keys, lags=(0,))
    initial = model.head.copy()
    stats = compile_heads(model, keys)
    odd = (model.predict(keys)-reference(prompts()))[:64,:2]
    path = out/'weights.npz'
    model.save(path)
    field = model.materialize()
    check(trace == [row[-1] for row in field['tensors'][1:-1]], 'active tensors differ')
    check(field['tensors'][0][-1] == digest(model.input), 'input differs')
    save(out/'manifest.json',field)
    cold = Stem.load(path)
    check(np.array_equal(cold.head,model.head) and cold.materialize() == field, 'reload')
    return cold, initial, dict(stages=stats, impulse_max=float(abs(odd).max()),
          impulse_signed_difference_max=float(abs((odd[:32]-odd[32:])*.5).max()),
          weights=field['weights'], bytes=field['bytes'], expanded_sha256=field['sha256'],
          blob_bytes=path.stat().st_size, blob_sha256=sha(path),
          stored_scalar_codebook=int(model.book.size), head_coefficients=int(model.head.size),
          reload_verified=True, dense_blocks_verified=len(trace)//8)


def test_edit(model, keys):
    # Edit a proposal (no execution). Deliberately probe unprotected neighbors.
    original = model.head.copy()
    w = original[20:24].copy()
    anchor = keys[0,:4]
    preserve = keys[1:4,:8].reshape(-1,keys.shape[-1])
    delta = np.zeros((4,4))
    delta[:,0] = .12
    protected = preserve.copy()
    requested = anchor@w.T+delta
    stats = []
    for i in range(4):
        w, s = edit(w,anchor[i:i+1],requested[i:i+1],protected,max_norm=1.)
        protected = np.vstack((protected,anchor[i:i+1]))
        stats.append(s)
    conflict = False
    try:
        edit(w,anchor[:1],requested[:1]+1,protected,max_norm=1.)
    except ValueError:
        conflict = True
    check(conflict, 'conflict accepted')
    baseline = model.predict(keys)
    try:
        model.head[20:24] = w
        changed = model.predict(keys)
        other = [0,1,2,3,4,6]
        check(np.array_equal(baseline[:,:,other],changed[:,:,other]), 'cross-head drift')
        drift = abs(changed[4:,:,5]-baseline[4:,:,5])
        e1 = float(abs(changed[0,:4,5]-requested).max())
        e2 = float(abs(changed[1:4,:8,5]-baseline[1:4,:8,5]).max())
        check(max(e1,e2)<1e-4, 'four sequential edits failed')
    finally:
        model.head = original
    check(np.array_equal(model.predict(keys),baseline),'rollback')
    return dict(sequential_edits=stats, final_target_max=e1, protected_max=e2,
                untouched_heads_identical=True, conflict_rejected=conflict,
                unprotected_max=float(drift.max()), unprotected_mae=float(drift.mean()),
                rollback_exact=True)


def evaluate(model, initial, op, out):
    x = episodes(41297,32,16)
    keys, end = model.run(x, native=op)
    scores = model.predict(keys)
    edited = test_edit(model, keys)
    reset, _ = model.run(x, reset_each=True, native=op)
    direct = reference(x)
    measure_all = dict(model=measure(x,scores), reset=measure(x,model.predict(reset)),
        lag0=measure(x,(keys@initial.T).reshape(scores.shape)), analytic=measure(x,direct))
    short, start_state = model.run(x[:2,:7], native=op)
    suffix, stop_state = model.run(x[:2,7:],start_state,native=op)
    recon = np.concatenate((short,suffix), axis=1)
    split = dict(changed_q24=int(np.count_nonzero(stop_state!=end[:,:,:2])),
          q24_max=int(abs(stop_state-end[:,:,:2]).max()),
          hidden_max=float(abs(recon-keys[:2]).max()),
          head_max=float(abs(model.predict(recon)-scores[:2]).max()))
    # Prefix causality test under fixed batch shape is separate from split replays.
    pair = np.repeat(x[:1],2,axis=0)
    pair[1,8:] = x[1,8:]
    hk, _ = model.run(pair,native=op)
    prefix_delta = float(abs(hk[0,:8]-hk[1,:8]).max())
    check(prefix_delta < 2e-5,'suffix changes prefix')
    np.savez_compressed(out/'simulation.npz',events=x,observed=scores,desired=direct,
                        reset=model.predict(reset),lag0=keys@initial.T)
    return dict(measurements=measure_all, prefix_max=prefix_delta, split=split, editing=edited)


def classify(model, op, out):
    data = json.loads((HERE/'commit_trial/commits.json').read_bytes())
    lengths = [len(v['events']) for v in data]
    x = np.zeros((len(data),max(lengths),32), F)
    for i, row in enumerate(data):
        x[i,:lengths[i],:4] = row['events']
    # Do not supply labels, repository or SHA to the model.
    keys,_ = model.run(x,native=op)
    scores = model.predict(keys)[np.arange(len(x)), np.array(lengths)-1,1]
    silent = (x==0).all((1,2))
    pred = scores.argmax(1)
    pred[silent] = 0
    truth = np.array([['fix','feat','docs','test'].index(r['class']) for r in data])
    repos = np.array([r['repo'] for r in data])
    table = np.zeros((4,4), np.int64)
    np.add.at(table,(truth,pred),1)
    np.savez_compressed(out/'intent.npz',scores=scores,pred=pred,truth=truth,silent=silent)
    return dict(n=len(data),correct=int((pred==truth).sum()),confusion=table.tolist(),
        macro_recall=float(np.mean(table.diagonal()/table.sum(1))),
        by_repo={str(r):[int((pred[repos==r]==truth[repos==r]).sum()),int((repos==r).sum())]
                 for r in np.unique(repos)}, silent=int(silent.sum()))


def panel(model, initial, op, out):
    rows = json.loads((HERE/'panel.json').read_bytes())
    outcomes = np.array([[v[2] for v in row['events']] for row in rows],dtype=np.float64)
    x = np.zeros((len(rows),15,32), F)
    x[:,:,0] = outcomes[:,:15]*2-1
    keys, _ = model.run(x,native=op)
    scores = model.predict(keys)[:,:,2,0].astype(np.float64)
    base = (keys@initial.T)[:,:,8]
    preds = dict(model=scores,lag0=base,constant=np.full_like(scores,.5),
                 persistence=outcomes[:,:15],compact=reference(x)[:,:,2,0],
                 laplace=(np.cumsum(outcomes[:,:15],axis=1)+1)/(np.arange(15)+3))
    truth = outcomes[:,8:]
    repos = np.array([x['repo'] for x in rows])
    unique = np.unique(repos)
    per = {}
    for k,v in preds.items():
        err = (np.clip(v[:,7:],0,1)-truth)**2
        per[k] = np.array([err[repos==r].mean() for r in unique])
    np.savez_compressed(out/'panel.npz',**preds,truth=truth)
    return dict(n=int(truth.size), failures=int((truth==0).sum()), repos=len(unique),
                workflows=len(rows), outside_probability_range=int(np.count_nonzero(
                    (scores[:,7:]<0)|(scores[:,7:]>1))),
                brier={k:float(v.mean()) for k,v in per.items()},
                by_repo={str(r):{k:float(v[i]) for k,v in per.items()}
                         for i,r in enumerate(unique)})


def execute(name, directory, op):
    root = directory/name
    root.mkdir(parents=True, exist_ok=False)
    receipt = dict(name=name, numpy=np.__version__, python=sys.version,
            threads=os.environ.get('OPENBLAS_NUM_THREADS'), status='started', device='cpu',
            files={p.name:sha(p) for p in [HERE/f for f in ['stem.py','native.py','program.py',
                'run.py','protected.py','panel.json','commit_trial/commits.json','q24_renewal.hepta']]})
    begin = time.monotonic()
    for stage in ('build','controlled','intent','panel'):
        tick = time.monotonic()
        if stage == 'build':
            model, initial, data = build(name,root,op)
        elif stage == 'controlled':
            data = evaluate(model,initial,op,root)
        elif stage == 'intent':
            data = classify(model,op,root)
        else:
            data = panel(model,initial,op,root)
        receipt[stage] = data
        data['seconds'] = time.monotonic()-tick
        save(root/(stage+'.json'),data)
        print(name,stage,round(data['seconds'],2),data.get('weights') or data.get('correct')
              or data.get('brier') or data['measurements']['model'],flush=True)
    receipt.update(seconds=time.monotonic()-begin, native=op.report,
                   status='measured', gpu=False, backprop_steps=0, optimizer_steps=0)
    save(root/'receipt.json',receipt)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    parser.add_argument('sizes',nargs='+',choices=SIZES)
    args = parser.parse_args()
    for size in args.sizes:
        with tempfile.TemporaryDirectory() as tmp:
            execute(size,args.output,Native(tmp))
