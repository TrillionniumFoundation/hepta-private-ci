"""Independent conditional-final quadratic and softmax checks.

All inputs in this file are synthetic. No checkpoint, private labels, or held-out
market data are read. NumPy results are floating-point diagnostics, not outward-
rounded certificates. The accompanying note proves the inequalities over R.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np


def centered(x):
    return x - x.mean(axis=1, keepdims=True)


def log_softmax(x):
    m = x.max(axis=-1, keepdims=True)
    return x - m - np.log(np.exp(x - m).sum(axis=-1, keepdims=True))


def metrics(teacher, candidate):
    """Per-option centered MSE and bounds on the actual supplied logits."""
    k = teacher.shape[1]
    error = centered(candidate - teacher)
    mse = float(np.mean(error * error))
    lt, lc = log_softmax(teacher), log_softmax(candidate)
    p = np.exp(lt)
    kl = float(np.mean(np.sum(p * (lt - lc), axis=1)))
    labels = teacher.argmax(axis=1)
    ce_difference = -lc[np.arange(len(labels)), labels] + lt[np.arange(len(labels)), labels]
    sorted_teacher = np.sort(teacher, axis=1)
    margins = sorted_teacher[:, -1] - sorted_teacher[:, -2]
    certificate = np.sqrt(2 * np.sum(error * error, axis=1)) < margins
    agrees = candidate.argmax(axis=1) == labels
    assert np.all(agrees[certificate])
    assert kl <= k * mse / 4 + 2e-12
    assert np.mean(np.abs(ce_difference)) <= np.sqrt(2 * k * mse) + 2e-12
    return dict(centered_per_option_mse=mse, teacher_KL=kl,
                teacher_KL_upper=k * mse / 4,
                mean_absolute_hard_CE_change=float(np.mean(np.abs(ce_difference))),
                mean_absolute_hard_CE_change_upper=float(np.sqrt(2 * k * mse)),
                strict_argmax_certificates=int(certificate.sum()),
                certificates_preserved=int(agrees[certificate].sum()),
                actual_argmax_agreements=int(agrees.sum()))


def statistics(h, teacher_new, teacher_old, wbase, guard):
    """Use option centering, then separate 1/(7*n_group) normalizations."""
    hc = centered(h)
    base = h @ wbase
    rn = centered(teacher_new - base)
    rg = centered(teacher_old - base)
    d = h.shape[-1]
    xn, xg = hc[~guard].reshape(-1, d), hc[guard].reshape(-1, d)
    yn, yg = rn[~guard].reshape(-1), rg[guard].reshape(-1)
    return dict(xn=xn, xg=xg, yn=yn, yg=yg,
                cn=xn.T @ xn / len(xn), cg=xg.T @ xg / len(xg),
                rn=yn @ xn / len(xn), rg=yg @ xg / len(xg))


def solve(stats, old, strength, mu):
    d = len(old)
    system = stats['cn'] + strength * stats['cg'] + mu * np.eye(d)
    numerator = stats['rn'] + strength * stats['rg'] + mu * old
    chol = np.linalg.cholesky(system)
    row = np.linalg.solve(chol.T, np.linalg.solve(chol, numerator))
    return row, system, numerator


def terms(row, stats, old, strength, mu):
    n = float(np.mean((stats['xn'] @ row - stats['yn']) ** 2))
    g = float(np.mean((stats['xg'] @ row - stats['yg']) ** 2))
    ridge = float(np.sum((row - old) ** 2))
    return dict(new=n, guard=g, displacement=ridge,
                total=n + strength * g + mu * ridge)


def sequential_f32_dot(a, b):
    value = np.float32(0)
    for x, y in zip(a, b, strict=True):
        value = np.float32(value + np.float32(np.float32(x) * np.float32(y)))
    return value


def main():
    rng = np.random.default_rng(20261214073)
    n, k, d = 200, 7, 13
    guard = np.arange(n) < 8
    common = rng.normal(size=(n, 1, d)) * 3
    scale = np.geomspace(.1, 5, d)
    h = rng.normal(size=(n, k, d)) * scale + common
    old_h = .8 * h + .2 * np.tanh(h) + rng.normal(size=h.shape) * .3
    new_h = .9 * h + .1 * h ** 2 + rng.normal(size=h.shape) * .2
    wbase, old, new = rng.normal(size=(3, d))
    old_y = old_h @ (wbase + old) + 1.75
    new_y = new_h @ (wbase + new) - .75
    stats = statistics(h, new_y, old_y, wbase, guard)
    mu = .001 * float(np.trace(stats['cg'])) / d
    assert mu > 0
    strengths = [.1, .3, 1., 3., 10.]
    results = []
    maxima = dict(lstsq_row=0., translation_row=0., objective_identity=0.,
                  quantization_identity_with_residual=0., normal_residual=0.)
    for strength in strengths:
        row, system, numerator = solve(stats, old, strength, mu)
        residual = row @ system - numerator
        # An independently assembled weighted sample least-squares problem.
        design = np.concatenate((stats['xn'] / np.sqrt(len(stats['xn'])),
                                 np.sqrt(strength / len(stats['xg'])) * stats['xg'],
                                 np.sqrt(mu) * np.eye(d)))
        target = np.concatenate((stats['yn'] / np.sqrt(len(stats['yn'])),
                                 np.sqrt(strength / len(stats['yg'])) * stats['yg'],
                                 np.sqrt(mu) * old))
        oracle = np.linalg.lstsq(design, target, rcond=None)[0]
        row_gap = float(np.max(np.abs(oracle - row)))
        assert row_gap < 2e-11
        # Adding a common feature vector and teacher scalar within each row is
        # invisible to the softmax-equivalence-class problem.
        translated = statistics(h + rng.normal(size=(n, 1, d)),
                                new_y + rng.normal(size=(n, 1)),
                                old_y + rng.normal(size=(n, 1)), wbase, guard)
        translated_row, _, _ = solve(translated, old, strength, mu)
        translation_gap = float(np.max(np.abs(translated_row - row)))
        assert translation_gap < 2e-11
        objective = terms(row, stats, old, strength, mu)['total']
        identity_gap = 0.
        for _ in range(32):
            error = rng.normal(size=d)
            observed = terms(row + error, stats, old, strength, mu)['total'] - objective
            predicted = float(error @ system @ error + 2 * error @ residual)
            identity_gap = max(identity_gap, abs(observed - predicted))
            assert abs(observed - predicted) <= 2e-10 * (1 + abs(observed))
        # Simulate F32 storage of both factors of an effective rank-one row.
        scalar = np.float32(.173)
        qrow = np.float32(row / float(scalar)).astype(float) * float(scalar)
        error = qrow - row
        qobserved = terms(qrow, stats, old, strength, mu)['total'] - objective
        qpredicted = float(error @ system @ error + 2 * error @ residual)
        assert abs(qobserved - qpredicted) < 3e-11
        real_logits = h @ (wbase + qrow)
        item = dict(strength=strength, guard_to_new_per_row_weight_ratio=24 * strength,
                    objective=objective, mu=mu,
                    residual_norm=float(np.linalg.norm(residual)),
                    residual_objective_error_upper_in_exact_arithmetic=float(residual @ residual / mu),
                    decoded_f32_factor_real_arithmetic_proxy_gap=qobserved,
                    quadratic_rounding_term=float(error @ system @ error),
                    residual_cross_term=float(2 * error @ residual),
                    guard=metrics(old_y[guard], real_logits[guard]),
                    new=metrics(new_y[~guard], real_logits[~guard]))
        results.append(item)
        for key, value in [('lstsq_row', row_gap), ('translation_row', translation_gap),
                           ('objective_identity', identity_gap),
                           ('quantization_identity_with_residual', abs(qobserved-qpredicted)),
                           ('normal_residual', np.linalg.norm(residual))]:
            maxima[key] = max(maxima[key], float(value))
    # Hessian and KL tests use actual supplied logits, independent of regression.
    largest_eigenvalue = 0.
    max_kl_ratio = 0.
    for _ in range(512):
        teacher = rng.normal(size=(1, k)) * 4
        candidate = teacher + rng.normal(size=(1, k)) * 2
        record = metrics(teacher, candidate)
        max_kl_ratio = max(max_kl_ratio, record['teacher_KL'] / record['teacher_KL_upper'])
        p = np.exp(log_softmax(teacher))[0]
        eigenvalue = float(np.linalg.eigvalsh(np.diag(p) - np.outer(p, p))[-1])
        largest_eigenvalue = max(largest_eigenvalue, eigenvalue)
        assert eigenvalue <= .5 + 2e-15
    # Near-sharp example: two active alternatives and five vanishing ones.
    teacher = np.array([[0., 0., -80., -80., -80., -80., -80.]])
    candidate = teacher + np.array([[1e-3, -1e-3, 0., 0., 0., 0., 0.]])
    sharp = metrics(teacher, candidate)
    sharp_ratio = sharp['teacher_KL'] / sharp['teacher_KL_upper']
    assert .999 < sharp_ratio <= 1.000001
    # Exact cancellation example: all stored numbers are exactly representable.
    # A F64 real-product proxy has zero error but a legitimate F32 reduction does
    # not. This disproves identifying parameter quantization with forward error.
    special_h = np.zeros((1, 7, 3), dtype='float32')
    special_h[0, 0] = np.array([2**24, 1, -(2**24)], dtype='float32')
    special_row = np.ones(3, dtype='float32')
    teacher = special_h.astype(float) @ special_row.astype(float)
    physical = np.array([[sequential_f32_dot(x, special_row) for x in special_h[0]]], dtype=float)
    assert teacher[0, 0] == 1 and physical[0, 0] == 0
    counterexample = dict(real_arithmetic_logits=teacher.tolist(),
                          sequential_f32_logits=physical.tolist(),
                          decoded_f32_factor_real_proxy_mse=0,
                          actual_supplied_logits=metrics(teacher, physical),
                          scope='A specified scalar F32 reduction, not a claim about a particular BLAS kernel.')
    assert counterexample['actual_supplied_logits']['teacher_KL'] > 0
    # Eight centered seven-option rows have at most 8*(7-1) nonzero directions.
    larger = centered(rng.normal(size=(8, 7, 64))).reshape(56, 64)
    centered_guard_rank = int(np.linalg.matrix_rank(larger))
    assert centered_guard_rank == 48
    output = dict(schema='hepta.wsp.conditional-softmax-synthetic.v1',
                  source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  scope='Synthetic fixed-input proxy and numerical checks; no checkpoint or F data read.',
                  numpy=np.__version__, states=n, options=k, dimension=d, guard_rows=8, new_rows=192,
                  normalization='Separate means over group rows and all seven options.',
                  conditional_solutions=results, maxima=maxima,
                  random_logit_checks=512, largest_hessian_eigenvalue=largest_eigenvalue,
                  largest_random_KL_bound_ratio=max_kl_ratio,
                  near_sharp_KL_bound_ratio=sharp_ratio,
                  centered_guard_rank_64d=centered_guard_rank,
                  arithmetic_counterexample=counterexample,
                  exact_theory='See ALTER_ACTUAL_AUDIT.zh-CN.md; floating diagnostics are not interval certificates.')
    path = Path(__file__).with_suffix('.json')
    path.write_text(json.dumps(output, indent=2, allow_nan=False) + '\n')
    print(json.dumps(dict(output=str(path), cases=len(results), maxima=maxima,
                          physical_counterexample_KL=counterexample['actual_supplied_logits']['teacher_KL']),
                     allow_nan=False))


if __name__ == '__main__':
    main()
