"""Independent archived-population checks and selected dense hidden replays.

No fitting or random population generation. The alternative hidden implementation
shares immutable geometry/reward tables, but does not call the producer's rates,
step, tridiagonal solve or forward implementation. Its FP32 dense solve is not
expected to be bitwise identical to FP32 Thomas elimination.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

ARMS = ('hcsn', 'financial_polynomial', 'generic_financial', 'generic_polynomial',
        'affine_financial', 'affine_polynomial', 'quadratic_financial',
        'quadratic_polynomial', 'tanh')
CONDS = ('id', 'amplitude', 'timing', 'distractor', 'half_step', 'quarter_step',
         'eighth_step')
SEEDS = (860201, 860203, 860209, 860213, 860221, 860239)
POPS = (860701, 860703)
REPLAY_INDICES = (0, 17, 511)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bernoulli(z):
    # Independent mathematical evaluation; these inspected operating regimes do
    # not approach overflow. The series handles the removable zero singularity.
    out = np.empty_like(z)
    small = abs(z) < np.float32(1e-3)
    a = z[small]
    out[small] = (np.float32(1) - a / np.float32(2)
                  + a*a/np.float32(12) - a**4/np.float32(720)
                  + a**6/np.float32(30240))
    out[~small] = z[~small] / np.expm1(z[~small])
    return out


def dense_replay(x, params, geometry, features, dt):
    """Full active/age law using dense linear systems at every tick."""
    t = np.float32
    queue = round(.05 / dt)
    state = np.zeros((len(x), 8, 26 + queue), dtype=np.float32)
    state[..., :26] = geometry['reset']
    mass_error = 0.
    for k in range(x.shape[1]):
        moment = (state @ features).reshape(len(x), 24)
        drive = (x[:, k] @ params['input'].T + params['bias']
                 + moment @ params['recurrent'].T)
        bounded = t(30) * np.tanh(drive / t(30))
        dx = geometry['dx']
        peclet = ((t(.48) - t(.004)/t(1.3)*bounded[..., None]
                   - geometry['force']) * dx / t(.004))
        up = t(.004) / (dx*dx) * bernoulli(-peclet)
        down = t(.004) / (dx*dx) * bernoulli(peclet)
        up[..., -1] = t(0)
        matrix = np.zeros((len(x), 8, 26, 26), dtype=np.float32)
        j = np.arange(26)
        matrix[..., j, j] = t(1) + t(dt)*(up+down)
        matrix[..., j[1:], j[:-1]] = -t(dt)*up[..., :-1]
        matrix[..., j[:-1], j[1:]] = -t(dt)*down[..., 1:]
        alive = np.linalg.solve(matrix, state[..., :26, None])[..., 0]
        escaped = t(dt)*down[..., 0]*alive[..., 0]
        release = state[..., 26].copy()
        new_age = np.concatenate((state[..., 27:], escaped[..., None]), axis=-1)
        state = np.concatenate((alive + geometry['reset']*release[..., None],
                                new_age), axis=-1)
        mass_error = max(mass_error, float(abs(state.sum(-1)-t(1)).max()))
    return (state @ features).reshape(len(x), 24), state, mass_error


def audit(root, output):
    started = time.perf_counter()
    package = root / 'qualification/hcsn_rollover_audit_20261206'
    sys.path.insert(0, str(package))
    from operators import PhysicalNetwork
    results = package / 'robustness_results'
    report = json.loads((results / 'EVALUATION.json').read_text())
    rows = {(r['population_seed'], r['seed'], r['condition'], r['arm']): r
            for r in report['rows']}
    expected = {(p, s, c, a) for p in POPS for s in SEEDS for c in CONDS for a in ARMS}
    assert len(rows) == len(report['rows']) == 756 and set(rows) == expected
    maximum_mse_error, semantics, replay_rows = 0., [], []
    all_pred, all_raw = {}, {}
    for pop in POPS:
        raw = np.load(results / f'population_{pop}.npz', allow_pickle=False)
        all_raw[pop] = raw
        initial, target = raw['id__x'], raw['id__y']
        indices = np.arange(len(target))
        a = initial[:, 0, 0]
        b = initial[indices, initial[:, :, 3].argmax(1), 2]
        query = initial[:, -1, 4]
        reconstructed = np.where(query < 0, a, b)
        assert np.array_equal(target, reconstructed)
        shifted = raw['timing__x']
        assert np.array_equal(shifted[indices, shifted[:, :, 1].argmax(1), 0], a)
        assert np.array_equal(shifted[indices, shifted[:, :, 3].argmax(1), 2], b)
        assert np.array_equal(raw['timing__y'], target)
        assert np.array_equal(shifted[:, -1, 4], query)
        for channel in (1, 3):
            for mask in shifted[:, :, channel]:
                present = np.flatnonzero(mask)
                assert len(present) == 4 and np.all(np.diff(present) == 1)
        noisy = raw['distractor__x']
        assert np.array_equal(noisy[:, :, (1, 3, 4)], initial[:, :, (1, 3, 4)])
        assert np.array_equal(raw['distractor__y'], target)
        assert np.array_equal(raw['amplitude__y'], np.float64(1.5)*target)
        semantics.append({'population': pop, 'rows': len(target), 'labels_exact': True,
                          'message_masks_contiguous': True,
                          'noise_sd': float((noisy[:, :, (0, 2)]-initial[:, :, (0, 2)]).std())})
        for seed in SEEDS:
            stored = np.load(results / f'predictions_{pop}_{seed}.npz', allow_pickle=False)
            all_pred[pop, seed] = stored
            assert stored['predictions'].shape == (7, 9, 512)
            for ci, condition in enumerate(CONDS):
                reference_target = raw[('id' if ci >= 4 else condition) + '__y']
                assert np.array_equal(stored['targets'][ci], reference_target)
                mse = np.square(stored['predictions'][ci].astype(np.float64)
                                - reference_target).mean(axis=1)
                for ai, arm in enumerate(ARMS):
                    maximum_mse_error = max(maximum_mse_error,
                        abs(float(mse[ai])-rows[pop, seed, condition, arm]['mse']))
    assert maximum_mse_error < 1e-12
    candidates = np.load(results / 'candidates.npz', allow_pickle=False)
    seed, pop = SEEDS[0], POPS[0]
    params = {k: candidates[f'{seed}__hidden__{k}'] for k in ('input', 'bias', 'recurrent')}
    for arm in ('hcsn', 'quadratic_financial', 'generic_polynomial'):
        ai = ARMS.index(arm)
        key = f'{seed}_{arm}'
        weights, center, scale = (candidates[f'{key}__{n}'] for n in ('weights', 'center', 'scale'))
        for ci, dt, repeats in ((0, .025, 1), (2, .025, 1), (6, .003125, 8)):
            condition = CONDS[ci]
            raw = all_raw[pop][('id' if ci == 6 else condition)+'__x'][list(REPLAY_INDICES)]
            x = np.repeat(raw, repeats, axis=1).astype(np.float32)
            # Sharing immutable coefficient tables is explicitly scoped. The
            # time evolution and rate arithmetic above are separate code.
            model = PhysicalNetwork(arm, dt)
            feat, final_state, mass_error = dense_replay(x, params, model.geo, model.features, dt)
            prediction = ((feat-center)/scale) @ weights[:-1] + weights[-1]
            archived = all_pred[pop, seed]['predictions'][ci, ai, list(REPLAY_INDICES)]
            feature_difference = None
            if ci == 0:
                old_features = all_pred[pop, seed]['id_features'][ai, list(REPLAY_INDICES)]
                feature_difference = float(abs(feat-old_features).max())
            replay_rows.append({'arm': arm, 'condition': condition,
                'population': pop, 'seed': seed, 'episode_indices': REPLAY_INDICES,
                'maximum_abs_prediction_difference': float(abs(prediction-archived).max()),
                'maximum_abs_ID_feature_difference': feature_difference,
                'maximum_mass_error': mass_error, 'minimum_final_state': float(final_state.min()),
                'state_dtype': str(final_state.dtype)})
    value = {'created_at_utc': datetime.now(timezone.utc).isoformat(),
        'source_sha256': digest(Path(__file__)), 'evaluation_sha256': digest(results/'EVALUATION.json'),
        'all_756_rows_recomputed': True, 'maximum_mse_error': maximum_mse_error,
        'population_semantics': semantics, 'independent_dense_replays': replay_rows,
        'training_steps': 0, 'new_population_generation': False,
        'scope': 'Shares frozen geometry; separate rate arithmetic, dense solve, reset queue and complete feedback evolution. Does not prove the generating continuous PDE or all trajectories.',
        'seconds_after_imports': time.perf_counter()-started}
    output.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')
    print(json.dumps(value, indent=2, allow_nan=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    audit(args.root, args.output)
