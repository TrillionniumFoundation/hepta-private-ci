"""Post-hoc transfer audit. Pass panel.json, transfer_panel.json, raw transfer and packed roots."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_panel(panel, transfer):
    original = json.loads(panel.read_bytes())
    streams = json.loads(transfer.read_bytes())['series']
    seen, workflows = set(), set()
    for s in original+streams:
        assert len(s['y']) == len(s['run_ids'])
        assert not seen.intersection(s['run_ids'])
        assert len(set(s['run_ids'])) == len(s['run_ids'])
        assert s['workflow'] not in workflows
        seen.update(s['run_ids'])
        workflows.add(s['workflow'])
    for s in streams:
        assert len(s['timestamps']) == len(set(s['timestamps'])) == len(s['y'])
        assert s['timestamps'] == sorted(s['timestamps'])
        assert set(s['y']) <= {'0','1'}
    return streams


def check_one(streams, path, packed):
    record = json.loads((path/'report.json').read_bytes())
    assert record['parent'] == digest((packed/'manifest.json').read_bytes())
    with np.load(path/'replay.npz', allow_pickle=False) as data:
        losses = {k:[] for k in record['scores']}
        losses['first_eight_majority'] = []
        correct = {k:0 for k in losses}
        posterior_errors = []
        for i,s in enumerate(streams):
            y = np.array(list(s['y']), int)
            lanes = {k:data[k][i,:len(y)-1,i%4].astype(float) for k in record['scores']}
            expert = np.clip(np.vstack([lanes[k] for k in ('slower','dense','faster')]), .01,.99)
            weight = np.ones(3)/3
            posterior, trans = [], []
            for t in range(len(y)-1):
                posterior.append(weight @ expert[:,t])
                likelihood = expert[:,t] if y[t+1] else 1-expert[:,t]
                mass = weight*likelihood
                weight = (31/32)*(mass/mass.sum()) + 1/96
                followers = y[1:t+1][y[:t]==y[t]]
                trans.append((1+sum(followers))/(2+len(followers)))
            posterior_errors.append(float(np.max(np.abs(lanes['posterior']-posterior))))
            np.testing.assert_allclose(lanes['transition'],trans,rtol=0,atol=1e-12)
            lanes['first_eight_majority'] = np.full(len(y)-1, float(sum(y[:8])>=4))
            for key,lane in lanes.items():
                p = np.clip(lane[7:],0,1)
                losses[key].append((p-y[8:])**2)
                correct[key] += int(np.sum((p>=.5)==y[8:]))
        for key,m in record['scores'].items():
            e = np.concatenate(losses[key])
            assert len(e)==m['n'] and abs(m['accuracy']-correct[key]/len(e))<=1e-12
            assert abs(m['brier']-e.mean())<=1e-12
            np.testing.assert_allclose(m['per_stream'],[v.mean() for v in losses[key]],rtol=0,atol=1e-12)
        assert max(posterior_errors)<1e-12
        extra = np.concatenate(losses['first_eight_majority'])
    checked = 0
    with np.load(path/'sequential.npz',allow_pickle=False) as edits, np.load(
            packed/'factors.npz',allow_pickle=False) as parent:
        assert str(edits['parent']) == record['parent']
        for role in ('ACT','CTRL'):
            w = parent['heads.'+role+'.weight'].copy()
            for i,step in enumerate(record['sequential']):
                assert step['lane']==i and step['rate']==edits['prices'][i]
                assert not np.array_equal(w[i],edits[role][i])
                w[i] = edits[role][i]
                assert digest(w.tobytes())==step[role]
                checked += 1
    return {'verified_saved_scores':len(record['scores']), 'posterior_max_abs':max(posterior_errors),
            'verified_intermediate_head_digests':checked, 'targets':len(extra),
            'first_eight_majority_posthoc_brier':float(extra.mean()),
            'first_eight_majority_correct':correct['first_eight_majority'],
            'report_sha256':digest((path/'report.json').read_bytes()),
            'replay_sha256':digest((path/'replay.npz').read_bytes()),
            'sequential_sha256':digest((path/'sequential.npz').read_bytes())}


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit("Assertions required")
    first, second, raw, packed = map(Path, sys.argv[1:])
    streams = check_panel(first, second)
    result = {size:check_one(streams,raw/size,packed/size) for size in ('0.1B','0.5B','1B')}
    print(json.dumps({'verified':True,'numpy':np.__version__, 'models':result,
                      'transferred_panel_sha256':digest(second.read_bytes()),
                      'script_sha256':digest(Path(__file__).read_bytes()),
                      'scope':'Saved prediction scores and sequential weight identities. Excludes task reward replay and dense forward.'},
                     indent=2,allow_nan=False))
