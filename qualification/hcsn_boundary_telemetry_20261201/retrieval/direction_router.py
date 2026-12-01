"""Test whether content-independent routing by query direction survives held photos and seeds."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np

SEEDS = (1543, 1559, 1571)
ROLES = ('it', 'ti', 'ia', 'ai', 'at', 'ta')
SEAL = '7013dd1640e1d417f37758600975f71770cefe8815b9ff341d638368f0ea1521'
SALT = 'HCSN-Flickr-direction-20261201/v1/'


def scores(root):
    seal = (root / 'VERIFIED.json').read_bytes()
    assert hashlib.sha256(seal).hexdigest() == SEAL
    original = json.loads(seal)['metrics']
    arms = []
    for arm in ('full', 'noprice', 'lif', 'attention'):
        arrays = []
        for seed in SEEDS:
            path = root / f'{seed}-{arm}' / 'held-s6120.npz'
            assert hashlib.sha256(path.read_bytes()).hexdigest() == original[f'{seed}-{arm}/s6120']['array_sha256']
            with np.load(path) as rec:
                assert sorted(rec.files) == sorted(ROLES)
                assert all(rec[r].shape == (1000, 4) for r in ROLES)
                arrays.append(np.stack([rec[r][:, 1] for r in ROLES]))
        arms.append(np.stack(arrays))
    return arms[:2]


def evaluate(root):
    priced, unpriced = scores(root)
    order = np.array(sorted(range(1000), key=lambda i: hashlib.sha256(f'{SALT}{i}'.encode()).digest()))
    train, test = order[:500], order[500:]
    assert not set(train).intersection(test)
    fixed_priced, fixed_unpriced = priced[..., test], unpriced[..., test]
    routed = np.empty_like(fixed_priced)
    globally_selected = np.empty_like(routed)
    routes = {}
    for i, seed in enumerate(SEEDS):
        other = [j for j in range(len(SEEDS)) if j != i]
        gap = (priced[other] - unpriced[other])[..., train].mean(axis=(0, 2))
        pick = gap > 0
        routes[seed] = {
            'training_gaps_pp': dict(zip(ROLES, (100 * gap).tolist())),
            'priced_directions': [role for role, selected in zip(ROLES, pick) if selected],
            'global_priced': bool(gap.mean() > 0),
        }
        routed[i] = np.where(pick[:, None], fixed_priced[i], fixed_unpriced[i])
        globally_selected[i] = fixed_priced[i] if gap.mean() > 0 else fixed_unpriced[i]
    arrays = dict(direction_routed=routed, always_priced=fixed_priced, always_unpriced=fixed_unpriced,
                  global_selected=globally_selected)
    means = {arm: float(100 * score.mean()) for arm, score in arrays.items()}
    by_seed = {seed: {arm: float(100 * score[i].mean()) for arm, score in arrays.items()}
               for i, seed in enumerate(SEEDS)}
    diffs = np.column_stack([(routed - control).mean(axis=(0, 1))
                             for control in (fixed_priced, fixed_unpriced)])
    rng = np.random.default_rng(20261201)
    boot = np.concatenate([diffs[rng.integers(0, len(test), size=(500, len(test)))].mean(axis=1)
                           for _ in range(80)])
    ci = 100 * np.quantile(boot, (0.0125, 0.9875), axis=0)
    contrasts = {name: {'gap_pp': float(100 * diffs[:, i].mean()), 'bonferroni95_pp': ci[:, i].tolist()}
                 for i, name in enumerate(('routed_minus_always_priced', 'routed_minus_always_unpriced'))}
    return dict(protocol_sha256=hashlib.sha256(Path(__file__).with_name('PROTOCOL.md').read_bytes()).hexdigest(),
                source_seal_sha256=SEAL, train_photo_clusters=len(train), held_photo_clusters=len(test),
                held_photo_ids_sha256=hashlib.sha256(test.astype('<i4').tobytes()).hexdigest(),
                seed_routes=routes, held_r10_percent=means, held_r10_percent_by_seed=by_seed,
                paired_contrasts=contrasts, superiority_gate=bool(np.all(ci[0] > 0)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.source), indent=2))
