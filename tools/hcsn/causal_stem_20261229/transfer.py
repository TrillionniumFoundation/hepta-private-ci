"""Explicit domain prior as a versioned, task-specific PRED readout."""
from pathlib import Path
import json
import argparse
import tempfile
import numpy as np
from native import Native
from stem import Stem, check, digest
from program import reference

HERE = Path(__file__).resolve().parent


def run(root, op):
    data = json.loads((HERE/'reserve.json').read_bytes())
    first = json.loads((HERE/'panel.json').read_bytes())
    check(not ({(r['repo'],r['workflow']) for r in first} &
               {(r['repo'],r['workflow']) for r in data}),'workflow overlap')
    repo = np.array([r['repo'] for r in data])
    unseen = np.setdiff1d(np.unique(repo),np.unique([r['repo'] for r in first]))
    model = Stem.load(root/'weights.npz')
    base = model.head.copy()
    model.head[8] *= np.float32(.75)
    model.head[8,-1] += np.float32(.225)
    dest = root/'ci_prior.npz'
    model.save(dest)
    model = Stem.load(dest)
    check(np.flatnonzero(np.any(model.head!=base,1)).tolist()==[8], 'other rows changed')
    outcome = np.array([[e[2] for e in r['events']] for r in data],np.int32)
    x = np.zeros((len(data),7,32),'f')
    x[:,:,0] = 2*outcome[:,:7]-1
    # Two length-one keys use fresh state per example for exact memory ablation.
    signs = np.zeros((2,1,32),'f')
    signs[:,0,0] = [-1,1]
    probe = model.run(signs,native=op)[0][:,0]
    h,_ = model.run(x,native=op)
    raw = (h@base.T)[:,:,8].astype('d')
    assigned = model.predict(h)[:,:,2,0].astype('d')
    mem = reference(x)[:,:,2,0]
    p = dict(parent=raw, assigned=assigned, bypass=.75*raw+.225,
             reset=(probe@base.T)[:,8][outcome[:,:7]],
             compact=mem, compact_assigned=.75*mem+.225,
             prior=np.full_like(mem,.9), persistence=outcome[:,:7],
             laplace=(outcome[:,:7].cumsum(1)+1)/(np.arange(7)+3))
    diff = float(abs(p['bypass']-assigned).max())
    check(diff<2e-5,'bypass consistency')
    truth = outcome[:,4:]
    def score(subset):
        keep = np.isin(repo,subset)
        rows = {}
        for name,v in p.items():
            s = np.clip(v[:,3:],0,1)
            b = (s-truth)**2
            by = {str(r):float(b[repo==r].mean()) for r in subset}
            rows[name] = dict(brier=float(np.mean(list(by.values()))),
                missed=int(((s[keep]>=.5)&(truth[keep]==0)).sum()),
                false_alarm=int(((s[keep]<.5)&(truth[keep]==1)).sum()),by=by)
        return dict(workflows=int(keep.sum()),repos=len(subset),
                    failures=int((truth[keep]==0).sum()),n=int(truth[keep].size),scores=rows)
    np.savez_compressed(root/'reserve_outputs.npz',**p,truth=truth)
    return dict(parent=digest(base),candidate=digest(model.head),
        changed=int((base!=model.head).sum()), native=op.report,
        max_bypass_error=diff,all=score(np.unique(repo)),unseen=score(unseen))


if __name__ == '__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('paths',type=Path,nargs='+')
    for root in ap.parse_args().paths:
        with tempfile.TemporaryDirectory() as td:
            res=run(root,Native(td))
        with (root/'transfer.json').open('x') as f:
            json.dump(res,f,indent=2,allow_nan=False)
        print(root, {k:round(v['brier'],6) for k,v in res['all']['scores'].items()},flush=True)
