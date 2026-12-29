"""Post-hoc audit, CPU/NumPy only. Arguments are panel.json and the raw results directory.

Reads each metrics.json, patch.npz and predictions.npz. This checks saved outputs,
not the provenance of workflow timestamps or a new model forward execution.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check_patch(path, record, d):
    assert digest(path) == record['edit']['patch_sha256']
    # Nonzero orthonormal DCT synthesis columns divided by input amplitude.
    def band(j):
        phase = np.arange(j, j+4)[:, None] * (np.arange(d)+.5) * (np.pi/d)
        return (8*np.sqrt(2)/d)*np.cos(phase)
    errors = []
    with np.load(path, allow_pickle=False) as patch:
        assert str(patch['parent']) == record['model']
        assert set(patch.files) == set(record['edit']['changed_f32']) | {'parent'}
        for name in record['edit']['changed_f32']:
            edit, role = name.split('_')
            f = {'slower':.25, 'faster':.75, 'fee':.5}[edit]
            w = (f*band(32)+(1-f)*band(36))/2
            if role != 'PRED':
                w -= (1.5 if edit == 'fee' else 1)*band(8)
            if role == 'ACT':
                w += 4*band(12)
            assert patch[name].dtype == np.float32 and patch[name].shape == (4, d)
            errors.append(float(np.max(np.abs(patch[name]-w))))
    assert len(errors) == 8 and max(errors) <= 1e-8
    return max(errors)


def score(scores, legal, fee, target, price=1.):
    # Put abstain first to choose it at zero, then prefer the first tied legal lane.
    candidates = np.concatenate([np.zeros_like(scores[..., :1]),
                                 np.where(legal, scores, -np.inf)], axis=-1)
    actions = np.argmax(candidates, axis=-1)
    reward = (target - np.float32(price)*fee) * (actions[..., None] == np.arange(1,5))
    by_episode = reward.sum(axis=-1).mean(axis=1)
    return actions, by_episode


def match(action, mean, original):
    return (int(np.sum(action == 0)) == original['abstained']
            and abs(mean.mean()-original['average']) < 1e-12
            and np.allclose(mean, original['episode_means'], rtol=0, atol=1e-12))


def review(folder, d, layers, panel, streams):
    record = json.loads((folder/'metrics.json').read_text())
    assert digest(panel) == record['panel_sha256']
    assert record['counts']['parameter_scalars'] == 33*d+4*layers*d*(d+1)+28*(d+1)
    assert record['total_tensors'] == record['tensors_read'] == 8*layers+16
    result = {'predictions_sha256':digest(folder/'predictions.npz'),
              'metrics_sha256':digest(folder/'metrics.json'),
              'patch_max_weight_error':check_patch(folder/'patch.npz',record,d)}
    with np.load(folder/'predictions.npz',allow_pickle=False) as data:
        a = {k:data[k] for k in data.files}
    assert all(np.isfinite(x).all() for x in a.values())
    assert np.array_equal(a['dense'], a['PRED'])
    n = len(streams)
    ids = [run for s in streams for run in s['run_ids']]
    assert len(ids) == len(set(ids)) == 638 and n == 6
    x, target = a['x'], a['next_outcomes']
    assert target.shape == (8, 128, 4) and x.shape == (14, 128, 32)
    assert np.isin(target,[0,1]).all()
    assert np.array_equal(abs(x[..., :4]), x[..., 4:8])
    assert np.isin(x[..., 12:16],[0,1]).all()
    assert np.allclose(x[..., :16]**2+x[..., 16:]**2,1,rtol=0,atol=2e-7)
    assert np.array_equal(x[n:,1:,:4], (2*target[:,:-1]-1)*x[n:,1:,4:8])
    for i,s in enumerate(streams):
        y = np.array(list(s['y']),int)
        assert len(y) == len(s['run_ids'])
        expected = np.zeros((128,4))
        expected[:len(y),i%4] = 2*y-1
        assert np.array_equal(x[i,:,:4], expected)
    stream_losses = {}
    for method, expected in record['real'].items():
        losses, correct = [], 0
        for i,s in enumerate(streams):
            y = np.array(list(s['y']),int)
            p = a[method][i, 7:len(y)-1, i%4].astype(float)
            assert np.all((p >= 0) & (p <= 1))
            correct += int(np.sum((p >= .5)==y[8:]))
            losses.append((p-y[8:])**2)
        assert len(np.concatenate(losses)) == expected['n'] == 590
        assert abs(np.mean(np.concatenate(losses))-expected['brier']) < 1e-12
        assert abs(correct/590-expected['accuracy']) < 1e-12
        stream_losses[method] = np.array([v.mean() for v in losses])
        np.testing.assert_allclose(stream_losses[method], expected['per_stream'], rtol=0, atol=1e-12)
    for ref in ('reset','compact','ema','matched'):
        diff = stream_losses['dense'] - stream_losses[ref]
        leave = (diff.sum()-diff)/(n-1)
        result['dense_vs_'+ref] = dict(stream_wins=int(sum(diff<0)),
                                       mean_equal_stream=float(diff.mean()),
                                       omit_one_range=[float(leave.min()),float(leave.max())])
    fee = x[n:,:,8:12]
    legal = x[n:,:,12:16].astype(bool)
    def route(s, price=1.):
        return score(s, legal, fee, target, price)
    for method, original in record['synthetic'].items():
        key = {'dense':'ACT','faster':'faster_ACT','slower':'slower_ACT'}.get(method)
        z = a[key][n:] if key else a[method][n:]-fee
        action, reward = route(z)
        if method == 'reset':
            other, reset_reward = route(a['reset_ACT'][n:])
            assert match(action,reward,original) or match(other,reset_reward,original)
            result['reset'] = dict(reported='PRED-cost' if match(action,reward,original) else 'ACT',
                                   action_differences=int(sum((action!=other).ravel())),
                                   pred_cost=float(reward.mean()), act=float(reset_reward.mean()),
                                   act_abstentions=int((other==0).sum()))
        else:
            assert match(action,reward,original),method
    for key, original in record['fee_1_5'].items():
        if key == 'external_reprice':
            scores = a['ACT'][n:] - .5*fee
        elif key in ('compact','ema'):
            scores = a[key][n:] - 1.5*fee
        else:
            scores = a[key][n:]
        assert match(*route(scores,1.5),original)
    edited, gain = route(a['fee_ACT'][n:],1.5)
    simple, simple_gain = route(a['ACT'][n:]-.5*fee,1.5)
    result['fee_comparison'] = dict(edited=float(gain.mean()),external_correction=float(simple_gain.mean()),
                                    different_actions=int((edited!=simple).sum()),
                                    ema=float(route(a['ema'][n:]-1.5*fee,1.5)[1].mean()))
    result['input_sha256'] = hashlib.sha256(x.tobytes()+target.tobytes()).hexdigest()
    return result


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    panel, folder = map(Path, sys.argv[1:])
    streams = json.loads(panel.read_text())
    outputs = {size:review(folder/size, d, layers, panel, streams)
               for size,d,layers in [('0.1B',1024,24),('0.5B',2048,30),('1B',2560,38)]}
    assert len({v['input_sha256'] for v in outputs.values()}) == 1
    print(json.dumps({'script_sha256':digest(Path(__file__)), 'numpy':np.__version__,
                      'panel_sha256':digest(panel), 'verified':True,'models':outputs},
                     allow_nan=False,indent=2))
