"""Independent numerical qualification of new bounds; no labels or evaluation data."""
from pathlib import Path
import json
import sys

import numpy as np
from scipy.special import log_ndtr, ndtr

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'hcsn_snapshot/qualification/hcsn_rollover_audit_20261206'
sys.path.insert(0, str(SOURCE))
from operators import PhysicalNetwork, ARMS, reference


def generator(model, drive):
    up, down = model.rates(np.asarray([[drive]], dtype=np.float64))
    up, down = up[0, 0], down[0, 0]
    k = np.diag(-(up + down))
    k += np.diag(up[:-1], -1)
    k += np.diag(down[1:], 1)
    return k


def first_hit(t, x, mu, sigma):
    sd = sigma * np.sqrt(t)
    return ndtr((-x - mu*t)/sd) + np.exp(
        -2*mu*x/sigma**2 + log_ndtr((-x + mu*t)/sd))


def main():
    rng = np.random.default_rng(190083)
    archive = np.load(SOURCE / 'robustness_results/candidates.npz')
    seeds = sorted({key.split('__')[0] for key in archive.files if '__hidden__recurrent' in key})
    rows = []
    max_gen_ratio = max_step_ratio = max_unit_error = 0.
    for arm in ARMS:
        if arm == 'tanh':
            continue
        model = PhysicalNetwork(arm, dtype=np.float64)
        diffusion, top = float(reference.DIFFUSION), float(reference.TOP)
        dx = float(model.geo['dx'])
        k_bound = 2*diffusion/(dx*top)
        step_bound = 2*model.dt*k_bound
        gen_ratios, step_ratios = [], []
        for drive in np.linspace(-30., 30., 31):
            eps = 1e-4
            kd = (generator(model, drive+eps)-generator(model, drive-eps))/(2*eps)
            gen_ratios.append(float(np.linalg.norm(kd, 1)/k_bound))
            state = rng.dirichlet(np.ones(model.state_size), size=(1, 1))
            plus, _ = model.step(state, np.asarray([[drive+eps]], dtype=np.float64))
            minus, _ = model.step(state, np.asarray([[drive-eps]], dtype=np.float64))
            deriv_norm = np.linalg.norm(((plus-minus)/(2*eps)).ravel(), 1)
            step_ratios.append(float(deriv_norm/step_bound))
        max_gen_ratio = max(max_gen_ratio, max(gen_ratios))
        max_step_ratio = max(max_step_ratio, max(step_ratios))
        for seed in seeds:
            weights = archive[f'{seed}__hidden__recurrent'].astype(np.float64).reshape(8, 8, 3)
            coefficients = np.einsum('ijd,kd->ijk', weights, model.features)
            oscillations = np.ptp(coefficients, axis=-1)
            lip = float(np.max(.5*np.sum(oscillations, axis=0)))
            exponent = 4*diffusion*lip/(dx*top)  # T=1 second
            rows.append({'arm': arm, 'seed': int(seed), 'feedback_lipschitz_bound': lip,
                         'one_second_log_amplification_bound': exponent,
                         'generator_derivative_bound': k_bound,
                         'max_generator_finite_difference_ratio': max(gen_ratios),
                         'max_step_finite_difference_ratio': max(step_ratios)})
    for _ in range(300):
        x, t, sigma = np.exp(rng.uniform(-3., 1., size=3))
        mu = rng.uniform(-2., 2.)
        scale = np.exp(rng.uniform(-8., 8.))
        original = first_hit(t, x, mu, sigma)
        changed = first_hit(scale*t, x, mu/scale, sigma/np.sqrt(scale))
        max_unit_error = max(max_unit_error, float(abs(original-changed)))
    result = {'scope': 'No task labels, held-out arrays, or evaluation reports read. '
                       'FP64 source backend checked with centered finite differences. '
                       'Bounds are conservative and do not imply actual amplification.',
              'source_commit': '594175c2801328694e706738ce84b86462d2a581',
              'finite_difference_step': 1e-4,
              'checked_models': 8, 'drives_per_model': 31, 'hidden_seeds': len(seeds),
              'max_generator_derivative_bound_ratio': max_gen_ratio,
              'max_full_step_derivative_bound_ratio': max_step_ratio,
              'first_hit_unit_covariance_max_abs_error': max_unit_error,
              'rows': rows}
    if max_gen_ratio > 1.000001 or max_step_ratio > 1.000001 or max_unit_error > 1e-12:
        raise AssertionError('A newly derived bound did not pass numerical qualification')
    (ROOT/'theory_bounds_results.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({key:value for key,value in result.items() if key != 'rows'}, indent=2))
    print('one_second_log_amplification_bound_range', min(r['one_second_log_amplification_bound'] for r in rows),
          max(r['one_second_log_amplification_bound'] for r in rows))


if __name__ == '__main__':
    main()
