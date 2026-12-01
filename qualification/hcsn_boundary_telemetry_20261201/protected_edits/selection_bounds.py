"""Finite-library guarantees for the existing paired-price neuron selector.

All bounds concern the centered ridge objective with a fixed candidate library.
They do not bound test accuracy or optimization over arbitrary hidden weights.
The mathematical inequalities are exact; reported evaluations use float64.
"""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import block_diag, hadamard
from scipy.optimize import minimize
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_limits


def columns(groups, width=2):
    return np.array([width * j + c for j in groups for c in range(width)], dtype=int)


def statistics(features, targets, ridge):
    h = features.reshape(len(features), -1)
    h = h - h.mean(axis=0)
    y = targets - targets.mean(axis=0)
    return h.T @ h + ridge * np.eye(h.shape[1]), h.T @ y, .5 * float(np.sum(y * y))


def improvement(gram, cross, groups):
    cols = columns(groups)
    if not len(cols):
        return 0.
    c = cross[cols]
    return .5 * float(np.sum(c * np.linalg.solve(gram[np.ix_(cols, cols)], c)))


def conditional(gram, cross, chosen):
    remaining = sorted(set(range(len(gram) // 2)) - set(chosen))
    rc, sc = columns(remaining), columns(chosen)
    q, r = gram[np.ix_(rc, rc)].copy(), cross[rc].copy()
    if len(sc):
        bridge = gram[np.ix_(rc, sc)]
        selected = gram[np.ix_(sc, sc)]
        q -= bridge @ np.linalg.solve(selected, bridge.T)
        r -= bridge @ np.linalg.solve(selected, cross[sc])
    return remaining, (q + q.T) / 2, r


def block_quantities(gram, cross):
    """Return individual gains and the block-normalized spectral constant."""
    gains, roots, block_max = [], [], []
    for j in range(len(gram) // 2):
        ix = slice(2 * j, 2 * j + 2)
        diagonal = gram[ix, ix]
        c = cross[ix]
        eigenvalues, vectors = np.linalg.eigh(diagonal)
        if eigenvalues[0] <= 0:
            raise ValueError("Every ridge block must be positive definite.")
        roots.append((vectors / np.sqrt(eigenvalues)) @ vectors.T)
        gains.append(.5 * float(np.sum(c * np.linalg.solve(diagonal, c))))
        block_max.append(float(eigenvalues[-1]))
    whitening = block_diag(*roots)
    normalized = whitening @ gram @ whitening
    normalized = (normalized + normalized.T) / 2
    eig, vec = np.linalg.eigh(normalized)
    residual = float(np.linalg.norm(normalized @ vec - vec * eig, ord=np.inf))
    return np.array(gains), float(eig[0]), max(block_max), residual


def greedy(gram, cross, budget):
    selected, gains = [], []
    for _ in range(budget):
        remaining, q, r = conditional(gram, cross, selected)
        local = []
        for j in range(len(remaining)):
            ix = slice(2 * j, 2 * j + 2)
            local.append(.5 * float(np.sum(r[ix] * np.linalg.solve(q[ix, ix], r[ix]))))
        winner = int(np.argmax(local))
        selected.append(remaining[winner])
        gains.append(local[winner])
    return selected, gains


def bounds(gram, cross, ridge, chosen, budget):
    groups = len(gram) // 2
    selected_value = improvement(gram, cross, chosen)
    full_value = improvement(gram, cross, range(groups))
    _, gamma, maximum, eig_residual = block_quantities(gram, cross)
    floor = ridge / maximum
    factor = -np.expm1(budget * np.log1p(-gamma / budget))
    floor_factor = -np.expm1(budget * np.log1p(-floor / budget))
    remaining, q, r = conditional(gram, cross, chosen)
    if remaining:
        individual, gamma_s, _, residual_s = block_quantities(q, r)
        top = float(np.sort(individual)[-budget:].sum())
        spectral_gap = top / gamma_s
        conditional_gain = .5 * float(np.sum(r * np.linalg.solve(q, r)))
    else:
        top = spectral_gap = conditional_gain = residual_s = 0.
        gamma_s = 1.
    full_gap = max(0., full_value - selected_value)
    absolute_gap = min(full_gap, spectral_gap)
    maximum_error = abs(conditional_gain - full_gap)
    if maximum_error > 2e-8 * max(1., full_value):
        raise AssertionError("Schur full-library gap disagrees with independent fits.")
    return dict(
        selected_improvement=selected_value, all_candidate_improvement=full_value,
        gamma_block_spectral=gamma, gamma_ridge_floor=floor,
        uniform_greedy_ratio=factor, uniform_ridge_floor_ratio=floor_factor,
        full_library_gap_bound=full_gap, conditional_gamma=gamma_s,
        top_budget_marginal_sum=top, marginal_gap_bound=spectral_gap,
        final_gap_bound=absolute_gap,
        observed_ratio_lower_bound=selected_value / (selected_value + absolute_gap),
        full_library_ratio_lower_bound=selected_value / full_value,
        conditional_identity_abs_error=maximum_error,
        normalized_eigensystem_residual=max(eig_residual, residual_s))


def dual_budget_bound(features, targets, ridge, budget, refine=False):
    """A valid cardinality-aware lower bound from any residual direction."""
    h = features.reshape(len(features), -1)
    h = h - h.mean(axis=0)
    y = targets - targets.mean(axis=0)
    eigenvalues, vectors = np.linalg.eigh(h.T @ h)
    projected = vectors.T @ (h.T @ y)
    best = dict(objective_lower_bound=0., residual_ridge=0., radial_scale=0.)
    for multiplier in (1, 2, 4, 8, 16, 32, 64, 128, 256, 512):
        regularizer = multiplier * ridge
        w = vectors @ (projected / (eigenvalues[:, None] + regularizer))
        z = y - h @ w
        e = np.sum((h.T @ z).reshape(features.shape[1], 2, y.shape[1]) ** 2, axis=(1, 2))
        numerator = float(np.sum(y * z))
        denominator = float(np.sum(z * z) + np.sort(e)[-budget:].sum() / ridge)
        scale = numerator / denominator
        lower = .5 * numerator * scale
        if lower > best['objective_lower_bound']:
            best = dict(objective_lower_bound=lower, residual_ridge=regularizer,
                        radial_scale=scale)
    if refine:
        # Continuous selection is used only to propose a better dual vector.
        # The final lower bound stays valid even if this optimizer stops early.
        gram, cross = h.T @ h, h.T @ y
        ynorm = float(np.sum(y * y))

        def relaxed(t, return_residual=False):
            scale = np.sqrt(np.repeat(np.maximum(t, 0.), 2) / ridge)
            matrix = np.eye(len(gram)) + scale[:, None] * gram * scale[None, :]
            coeff = scale[:, None] * np.linalg.solve(matrix, scale[:, None] * cross)
            hz = cross - gram @ coeff
            energies = np.sum(hz.reshape(features.shape[1], 2, y.shape[1]) ** 2, axis=(1, 2))
            yz = ynorm - float(np.sum(cross * coeff))
            if return_residual:
                znorm = ynorm - 2 * float(np.sum(cross * coeff)) + float(np.sum(coeff * (gram @ coeff)))
                radial = yz / (znorm + np.sort(energies)[-budget:].sum() / ridge)
                return .5 * yz, .5 * yz * radial, radial
            return .5 * yz, -energies / (2 * ridge)

        opt = minimize(relaxed, np.full(features.shape[1], budget / features.shape[1]),
                       method='SLSQP', jac=True, bounds=[(0., 1.)] * features.shape[1],
                       constraints=[dict(type='eq', fun=lambda t: t.sum() - budget,
                                         jac=lambda t: np.ones_like(t))],
                       options=dict(maxiter=200, ftol=1e-9))
        primal, lower, radial = relaxed(opt.x, True)
        if lower > best['objective_lower_bound']:
            best = dict(objective_lower_bound=lower, residual_ridge=None, radial_scale=radial)
        best['relaxation'] = dict(success=bool(opt.success), iterations=int(opt.nit),
                                 message=str(opt.message), primal_objective=primal,
                                 radial_dual_objective=lower, primal_dual_gap=primal-lower,
                                 budget_violation=float(abs(opt.x.sum()-budget)))
    return best


def exhaustive_checks():
    """Check all disjoint subset pairs, optima and gaps on small problems."""
    worst_submodularity_slack = np.inf
    worst_gap_slack = np.inf
    worst_ratio_slack = np.inf
    pairs = 0
    summaries = []
    for seed in range(16):
        rng = np.random.default_rng(88211 + seed)
        h = rng.normal(size=(18, 5, 2))
        h[:, 2] = .96 * h[:, 1] + .08 * h[:, 2]
        target = rng.normal(size=(18, 3))
        ridge = .03 + .02 * seed
        gram, cross, empty = statistics(h, target, ridge)
        subsets = [tuple(j for j in range(5) if mask & (1 << j)) for mask in range(32)]
        value = {s: improvement(gram, cross, s) for s in subsets}
        _, gamma, _, _ = block_quantities(gram, cross)
        for left in subsets:
            for right in subsets:
                if not right or set(left) & set(right):
                    continue
                union = tuple(sorted(left + right))
                joint = value[union] - value[left]
                single = sum(value[tuple(sorted(left + (j,)))] - value[left] for j in right)
                worst_submodularity_slack = min(worst_submodularity_slack, single - gamma * joint)
                pairs += 1
        chosen, _ = greedy(gram, cross, 2)
        record = bounds(gram, cross, ridge, chosen, 2)
        optimum = max(value[s] for s in subsets if len(s) <= 2)
        realized = record['selected_improvement']
        dual = dual_budget_bound(h, target, ridge, 2, refine=(seed % 4 == 0))
        if dual['objective_lower_bound'] > empty - optimum + 1e-9:
            raise AssertionError("Cardinality dual exceeds the exact optimal objective.")
        worst_gap_slack = min(worst_gap_slack, record['final_gap_bound'] - (optimum - realized))
        worst_ratio_slack = min(worst_ratio_slack, realized / optimum - record['uniform_greedy_ratio'])
        summaries.append(dict(seed=88211 + seed, greedy=chosen, optimum=optimum,
                              actual_ratio=realized / optimum, dual_budget=dual, **record))
    if min(worst_submodularity_slack, worst_gap_slack, worst_ratio_slack) < -1e-9:
        raise AssertionError("A finite-library inequality failed exhaustive checking.")
    return dict(problem_count=16, disjoint_subset_pairs=pairs,
                minimum_submodularity_slack=float(worst_submodularity_slack),
                minimum_gap_slack=float(worst_gap_slack),
                minimum_ratio_slack=float(worst_ratio_slack), rows=summaries)


def counterexample():
    """A paired-block instance where exact greedy selection is not optimal."""
    basis = hadamard(8).astype(float) / np.sqrt(8)
    h = np.column_stack((basis[:, 1] + .4 * basis[:, 2], basis[:, 5],
                         basis[:, 1] + basis[:, 3], basis[:, 6],
                         basis[:, 1] - basis[:, 3], basis[:, 7])).reshape(8, 3, 2)
    target = basis[:, 1:2]
    gram, cross, _ = statistics(h, target, .05)
    chosen, gains = greedy(gram, cross, 2)
    candidates = {str(s): improvement(gram, cross, s) for s in itertools.combinations(range(3), 2)}
    optimum = max(candidates.values())
    record = bounds(gram, cross, .05, chosen, 2)
    if record['selected_improvement'] >= optimum - 1e-8:
        raise AssertionError("Constructed nonoptimal greedy instance lost its strict gap.")
    return dict(chosen=chosen, successive_gains=gains, all_pairs=candidates,
                actual_optimum=optimum, actual_ratio=record['selected_improvement'] / optimum,
                **record)


def digit_checks(price_dir):
    import select_neurons as sn
    sys.path.insert(0, str(price_dir.resolve()))
    from native_graph import prices

    original = json.loads(Path(__file__).with_name('from_scratch_results.json').read_text())
    old = {row['seed']: row for row in original['rows']}
    data = load_digits()
    table = sn.Table(prices)
    target = sn.inverse_hit(sn.target_matrix(data.target))
    results = []
    for seed in sn.SEEDS:
        rng, parts, x = sn.dataset(seed, data)
        train = parts[0]
        nrandom = sn.P - 45
        random = rng.normal(size=(sn.D, nrandom))
        random /= np.linalg.norm(random, axis=0)
        br = rng.normal(scale=.35, size=nrandom)
        centers = np.array([x[train][data.target[train] == i].mean(axis=0) for i in range(sn.C)])
        pairs = np.array(list(itertools.combinations(range(sn.C), 2)))
        supervised = (centers[pairs[:, 0]] - centers[pairs[:, 1]]).T
        supervised /= np.linalg.norm(supervised, axis=0)
        bc = -np.sum(.5 * (centers[pairs[:, 0]] + centers[pairs[:, 1]]) * supervised.T, axis=1)
        features = table.features(x[train], np.column_stack((random, supervised)), np.r_[br, bc])
        gram, cross, empty = statistics(features, target[train], sn.OUT_RIDGE)
        selected, gains = greedy(gram, cross, sn.H)
        old_selected, old_gains = sn.select(features, target[train])
        archived = next(row for row in old[seed]['rows'] if row.get('selection_indices') is not None)
        if selected != old_selected or selected != archived['selection_indices']:
            raise AssertionError("Candidate selection differs from the archived experiment.")
        gain_error = float(np.max(abs(2 * np.array(gains) - old_gains)))
        if gain_error > 1e-7:
            raise AssertionError("Independent gain calculations disagree.")
        result = bounds(gram, cross, sn.OUT_RIDGE, selected, sn.H)
        dual = dual_budget_bound(features, target[train], sn.OUT_RIDGE, sn.H, refine=True)
        dual_gap = empty - result['selected_improvement'] - dual['objective_lower_bound']
        if dual_gap < -1e-7:
            raise AssertionError("A purported lower bound exceeds a feasible ridge objective.")
        combined_gap = min(result['final_gap_bound'], dual_gap)
        result.update(dual_budget=dual, dual_budget_gap_bound=dual_gap,
                      combined_gap_bound=combined_gap,
                      combined_ratio_lower_bound=result['selected_improvement'] /
                      (result['selected_improvement'] + combined_gap))
        candidates_digest = hashlib.sha256(np.ascontiguousarray(features).tobytes()).hexdigest()
        results.append(dict(seed=seed, candidates=sn.P, selected_count=sn.H,
                            selected=selected, empty_objective=empty,
                            selected_objective=empty-result['selected_improvement'],
                            all_candidate_objective=empty-result['all_candidate_improvement'],
                            candidate_tensor_sha256=candidates_digest,
                            archived_selection_exact=True, gain_max_abs_error=gain_error,
                            **result))
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--price-dir', type=Path, default=Path(__file__).resolve().parents[2] /
                        'hcsn_stopped_voltage_20261201' / 'deep-native-direct')
    parser.add_argument('--output', type=Path, default=Path(__file__).with_name('selection_bounds_results.json'))
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        result = dict(scope='fixed centered paired-feature library; training ridge objective only',
                      arithmetic='float64 numerical evaluation, not interval arithmetic',
                      exhaustive=exhaustive_checks(), nonoptimal_greedy=counterexample(),
                      archived_digits=digit_checks(args.price_dir))
    local = Path(__file__).resolve().parent
    sources = [local / 'select_neurons.py', local / 'edit_sensitivity.py',
               args.price_dir / 'native_graph.py', args.price_dir / 'native_contract.py']
    result['source_sha256'] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps(dict(output=str(args.output), checked_problems=16,
                          digit_ratio_bounds=[r['combined_ratio_lower_bound'] for r in result['archived_digits']]),
                     indent=2))


if __name__ == '__main__':
    main()
