"""Exploratory multiplicity-adjusted direction-level analysis of the sealed endpoint."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

SEEDS = (1543, 1559, 1571)
ROLES = ('it', 'ti', 'ia', 'ai', 'at', 'ta')
CONTROLS = ('noprice', 'lif', 'attention')
SEAL = '7013dd1640e1d417f37758600975f71770cefe8815b9ff341d638368f0ea1521'


def analyze(root, repetitions=30000):
    seal = (root / 'VERIFIED.json').read_bytes()
    assert hashlib.sha256(seal).hexdigest() == SEAL
    rows = json.loads(seal)['metrics']
    arms = {}
    for arm in ('full', *CONTROLS):
        arrays = []
        for seed in SEEDS:
            key = f'{seed}-{arm}/s6120'
            path = root / f'{seed}-{arm}' / 'held-s6120.npz'
            assert hashlib.sha256(path.read_bytes()).hexdigest() == rows[key]['array_sha256']
            with np.load(path, allow_pickle=False) as scores:
                values = np.column_stack([scores[direction][:, 1] for direction in ROLES])
            assert values.shape == (1000, 6) and np.isfinite(values).all()
            arrays.append(values)
        arms[arm] = np.mean(np.stack(arrays), axis=0)
    # Photos are the unit of independence. Keep all contrasts, directions and seeds paired.
    diff = np.concatenate([arms['full'] - arms[control] for control in CONTROLS], axis=1)
    n = len(diff); means = diff.mean(axis=0); centered = diff - means
    se = diff.std(axis=0, ddof=1) / np.sqrt(n)
    assert np.all(se > 0)
    rng = np.random.default_rng(20261201)
    suprema = []
    for start in range(0, repetitions, 200):
        k = min(200, repetitions-start)
        multipliers = 2*rng.integers(0, 2, size=(k,n), dtype=np.int8)-1
        studentized = (multipliers.astype(np.float64) @ centered) / (n*se)
        suprema.extend(np.max(np.abs(studentized), axis=1).tolist())
    c = float(np.quantile(suprema, .95, method='higher'))
    contrasts = {}
    for i, control in enumerate(CONTROLS):
        for j, role in enumerate(ROLES):
            col = i*len(ROLES)+j; m = means[col]; e = se[col]
            contrasts[f'full-{control}/{role}'] = {'pp': float(100*m), 'se_pp':float(100*e), 'simultaneous95_pp': [float(100*(m-c*e)),float(100*(m+c*e))]}
    return dict(endpoint='R@10 at 6120 optimizer seconds per seed and arm',study='Exploratory after viewing aggregate and directional means',seeds=SEEDS,photos=n,comparisons=len(contrasts),repetitions=repetitions,critical_value=c,method='photo-cluster Rademacher multiplier max-|t| with fixed sample SE, seeds fixed',seal_sha256=SEAL,contrasts=contrasts)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('root',type=Path); args=parser.parse_args()
    print(json.dumps(analyze(args.root), sort_keys=True, indent=2))
