"""Replay actual model states from saved transfer test inputs. Arguments: models, transfer.

Uses the candidate's reader/forward but independently rebuilds each edited matrix,
reprices scores externally, and checks action choices without the original router.
"""
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from tools.hcsn.renewal_evidence_20261228 import runtime


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def audit(models, folder, size):
    root = folder/size
    start = perf_counter()
    report = json.loads((root/'report.json').read_bytes())
    with np.load(root/'replay.npz', allow_pickle=False) as data:
        x, y = data['test'], data['truth']
    with np.load(root/'sequential.npz', allow_pickle=False) as patch:
        prices = patch['prices']
        assert np.array_equal(prices, [.5,1.5,1.25,.75])
        new = {k:patch[k] for k in ['ACT','CTRL']}
        assert str(patch['parent']) == report['parent']
    fee, mask = x[...,8:12], x[...,12:16].astype(bool)
    assert x.shape == (12,48,32) and y.shape == (12,48,4)
    assert np.array_equal(x[:,1:,:4],2*y[:,:-1]-1)
    def score(z):
        selection = np.argmax(np.concatenate([np.zeros_like(z[...,:1]),
                                              np.where(mask,z,-np.inf)],axis=-1),axis=-1)
        gain = ((selection[...,None]==np.arange(1,5))*(y-fee*prices)).sum(axis=-1)
        return selection, gain.mean(axis=1)
    with runtime.Reader(models/size) as model:
        assert model.identity == report['parent']
        h, head, _ = model.forward(x)
        assert model.used == set(model.tensors)
        rows = {k:model.pair('heads.'+k) for k in new}
        stages = {}
        schedule = np.ones(4)
        for step in range(5):
            if step:
                name = 'step'+str(step)
                index = step-1
                schedule[index] = prices[index]
                for role,(w,b) in rows.items():
                    w[index] = new[role][index]
                    assert sha(w.tobytes()) == report['sequential'][index][role]
            else:
                name = 'original'
            w,b = rows['ACT']
            # Evaluate in float64 using a separate contraction, then test the selected actions.
            scores = np.einsum('btd,cd->btc', h, w, dtype=np.float64) + b
            actions, means = score(scores)
            expected = report['rewards'][name]
            assert abs(float(means.mean())-expected['average']) < 1e-12
            assert int((actions==0).sum()) == expected['abstained']
            np.testing.assert_allclose(means,expected['episode_means'],atol=1e-12,rtol=0)
            external, costs = score(head['ACT']-(schedule-1)*fee)
            stages[name] = {'verified_average':float(means.mean()), 'external_repricing':float(costs.mean()),
                            'action_differences':int((actions!=external).sum()),
                            'abstained':int((actions==0).sum())}
        return {'parent':model.identity, 'all_tensors_read':len(model.used), 'positions':int(x.shape[0]*x.shape[1]),
                'stages':stages,'elapsed_seconds':perf_counter()-start}


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    models,folder = map(Path, sys.argv[1:])
    summaries = {size:audit(models,folder,size) for size in ('0.1B','0.5B','1B')}
    print(json.dumps({'check_sha256':sha(Path(__file__).read_bytes()),
                      'runtime_sha256':sha(Path(runtime.__file__).read_bytes()),
                      'numpy':np.__version__, 'verified':True,'models':summaries},
                     indent=2,allow_nan=False))
