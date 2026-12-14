"""Old-target covariance merging with a globally optimal TOTAL rank budget.

This is a different proxy from ALTER's zero-guard incremental edit. All tests
here are synthetic. The weighted low-rank optimum follows from whitening and
truncated SVD, not from gradient training or a claim about end-to-end accuracy.
"""
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json
import numpy as np


def objective(delta, new, old, cn, cg, strength, mu):
    dn, do = delta - new, delta - old
    new_term = float(np.sum((dn @ cn) * dn))
    guard_term = float(np.sum((do @ cg) * do))
    displacement = float(np.sum(do * do))
    return dict(new=new_term, guard=guard_term, displacement=displacement,
                new_plus_ridge=new_term + mu * displacement,
                total=new_term + strength * guard_term + mu * displacement)


def solve_merge(new, old, cn, cg, strength, mu, rank, fixed_b=None):
    new, old, cn, cg = (np.asarray(x, dtype=np.float64) for x in (new, old, cn, cg))
    m, d = new.shape
    assert old.shape == new.shape and cn.shape == cg.shape == (d, d)
    assert strength >= 0 and mu > 0 and 0 <= rank <= min(m, d)
    assert np.allclose(cn, cn.T, atol=1e-12, rtol=1e-12) and np.allclose(cg, cg.T, atol=1e-12, rtol=1e-12)
    # Only the symmetric part contributes to a quadratic response norm.
    cn, cg = (cn + cn.T) / 2, (cg + cg.T) / 2
    assert np.linalg.eigvalsh(cn).min() >= -1e-10 and np.linalg.eigvalsh(cg).min() >= -1e-10
    h = strength * cg + mu * np.eye(d)
    system = cn + h
    numerator = new @ cn + old @ h
    chol = np.linalg.cholesky(system)
    # M=L L^T; target=N L^-T. Whiten on the RIGHT, not the output side.
    target = np.linalg.solve(chol, numerator.T).T
    dense = np.linalg.solve(chol.T, target.T).T
    u, singular, vt = np.linalg.svd(target, full_matrices=False)
    reduced = (u[:, :rank] * singular[:rank]) @ vt[:rank]
    delta = np.linalg.solve(chol.T, reduced.T).T
    root = np.sqrt(singular[:rank])
    factor_b = u[:, :rank] * root
    factor_a = np.linalg.solve(chol.T, (root[:, None] * vt[:rank]).T).T
    dense_j = objective(dense, new, old, cn, cg, strength, mu)['total']
    result = dict(dense=dense, rank_delta=delta, B=factor_b, A=factor_a,
                  system=system, numerator=numerator, target=target, singular=singular,
                  dense_objective=dense_j, rank_floor=dense_j + float(np.sum(singular[rank:] ** 2)),
                  rank_objective=objective(delta, new, old, cn, cg, strength, mu),
                  normal_residual=float(np.linalg.norm(dense @ system - numerator)),
                  dense_residual_upper=float(np.linalg.norm(dense @ system - numerator) ** 2 / mu),
                  condition_number=float(np.linalg.cond(system)))
    if fixed_b is not None:
        b = np.asarray(fixed_b, dtype=np.float64)
        # Pseudoinverse handles redundant B columns; QR without rank detection would not.
        a_fixed = np.linalg.lstsq(b, dense, rcond=1e-12)[0]
        fixed = b @ a_fixed
        ub, sb, _ = np.linalg.svd(b, full_matrices=False)
        keep = int(np.sum(sb > (sb[0] * 1e-12 if sb.size else 0)))
        assert keep <= rank, 'fixed-B comparison must use the same total-rank budget'
        projection = ub[:, :keep] @ ub[:, :keep].T
        leakage = float(np.linalg.norm(target - projection @ target) ** 2)
        result.update(fixed_delta=fixed, fixed_A=a_fixed, fixed_rank=keep,
                      fixed_objective=objective(fixed, new, old, cn, cg, strength, mu),
                      fixed_dense_gap=leakage,
                      fixed_rank_gap=leakage - float(np.sum(singular[rank:] ** 2)))
    return result


def fm(values):
    return np.array([[F(v) for v in row] for row in values], dtype=object)


def fi(n):
    return fm([[int(i == j) for j in range(n)] for i in range(n)])


def inverse_exact(matrix):
    n = matrix.shape[0]
    a = np.concatenate((matrix.copy(), fi(n)), axis=1)
    for k in range(n):
        pivot = next(i for i in range(k, n) if a[i, k])
        if pivot != k:
            a[[pivot, k]] = a[[k, pivot]]
        a[k] = a[k] / a[k, k]
        for i in range(n):
            if i != k:
                a[i] -= a[i, k] * a[k]
    assert np.array_equal(a[:, :n], fi(n))
    return a[:, n:]


def rank_exact(matrix):
    a = matrix.copy()
    row = 0
    for col in range(a.shape[1]):
        candidates = [i for i in range(row, a.shape[0]) if a[i, col]]
        if not candidates:
            continue
        pivot = candidates[0]
        a[[row, pivot]] = a[[pivot, row]]
        a[row] /= a[row, col]
        for i in range(row + 1, a.shape[0]):
            a[i] -= a[i, col] * a[row]
        row += 1
        if row == a.shape[0]:
            break
    return row


def exact_objective(delta, new, old, cn, cg, strength, mu):
    dn, do = delta - new, delta - old
    return sum(((dn @ cn) * dn).flat) + strength * sum(((do @ cg) * do).flat) + mu * sum((do * do).flat)


def serialized(matrix):
    return [[str(x) for x in row] for row in matrix]


def exact_case(name, new, old, cn, cg, strength, mu, fixed_projection):
    h = strength * cg + mu * fi(cn.shape[0])
    system, numerator = cn + h, new @ cn + old @ h
    dense = numerator @ inverse_exact(system)
    gram = numerator @ inverse_exact(system) @ numerator.T
    # The examples deliberately make the output Gram diagonal, allowing an
    # exact singular-value-squared certificate with no algebraic root arithmetic.
    assert all(gram[i, j] == 0 for i in range(2) for j in range(2) if i != j)
    largest = max(range(2), key=lambda k: gram[k, k])
    projection = fm([[int(i == j == largest) for j in range(2)] for i in range(2)])
    rank_one, fixed = projection @ dense, fixed_projection @ dense
    j = exact_objective(dense, new, old, cn, cg, strength, mu)
    jr = exact_objective(rank_one, new, old, cn, cg, strength, mu)
    jf = exact_objective(fixed, new, old, cn, cg, strength, mu)
    assert jr - j == min(gram[0, 0], gram[1, 1])
    leakage = sum(((fi(2) - fixed_projection) @ gram).diagonal())
    assert jf - j == leakage and rank_exact(rank_one) <= 1
    # Ordinary SVD of dense (here diagonal) may preserve a different direction.
    unweighted_top = max(range(2), key=lambda k: abs(dense[k, k]))
    unweighted = fm([[int(i == j == unweighted_top) for j in range(2)] for i in range(2)]) @ dense
    ju = exact_objective(unweighted, new, old, cn, cg, strength, mu)
    return dict(name=name, new=serialized(new), old=serialized(old), cn=serialized(cn), cg=serialized(cg),
                strength=str(strength), mu=str(mu), dense=serialized(dense), rank_one=serialized(rank_one),
                fixed_new_B=serialized(fixed), unweighted_dense_svd=serialized(unweighted),
                old_rank=rank_exact(old), new_rank=rank_exact(new), dense_rank=rank_exact(dense),
                dense_objective=str(j), rank_one_objective=str(jr), fixed_B_objective=str(jf),
                unweighted_svd_objective=str(ju), fixed_B_rank_one_gap=str(jf - jr),
                unweighted_svd_rank_one_gap=str(ju - jr),
                whitened_singular_values_squared=[str(gram[k, k]) for k in range(2)])


def exact_examples():
    old, new, eye = fm([[1, 0], [0, 0]]), fm([[0, 0], [0, 1]]), fi(2)
    first = exact_case('rank_jump_and_fixed_B_loss', new, old, eye, eye, F(1), F(1), fm([[0, 0], [0, 1]]))
    assert (first['dense_objective'], first['rank_one_objective'], first['fixed_B_objective']) == ('4/3', '5/3', '8/3')
    second = exact_case('unweighted_truncation_is_wrong', fm([[4, 0], [0, 0]]), fm([[0, 0], [0, F(200, 199)]]),
                        F(1, 2) * eye, fm([[0, 0], [0, 99]]), F(1), F(1, 2), fm([[1, 0], [0, 0]]))
    assert second['dense'] == [['2', '0'], ['0', '1']]
    assert second['unweighted_svd_rank_one_gap'] == '96'
    third = exact_case('different_columns_do_not_force_rank_budget_improvement', F(3) * new, old,
                       eye, eye, F(1), F(1), fm([[0, 0], [0, 1]]))
    assert third['dense_rank'] == 2 and third['fixed_B_rank_one_gap'] == '0'
    left = exact_case('rank_path_before_crossing', new, old, eye, eye, F(1, 2), F(1, 4), fm([[0, 0], [0, 1]]))
    right = exact_case('rank_path_after_crossing', new, old, eye, eye, F(1), F(1, 4), fm([[0, 0], [0, 1]]))
    assert left['rank_one'] == [['0', '0'], ['0', '4/7']]
    assert right['rank_one'] == [['5/9', '0'], ['0', '0']]
    return dict(cases=[first, second, third],
                strength_crossing=dict(mu='1/4', crossing_strength='3/4',
                    left_limit=[['0', '0'], ['0', '1/2']], right_limit=[['1/2', '0'], ['0', '0']],
                    squared_jump='1/2', exact_neighbors=[left, right],
                    scope='The proxy optimum value is continuous; a unique optimal total-rank-one matrix need not have a continuous strength path.'))


def numerical_checks():
    rng = np.random.default_rng(261216706)
    rows = []
    for trial in range(32):
        m, d, r = 6, 8, 2
        bn, bo = rng.normal(size=(m, r)), rng.normal(size=(m, r))
        shared = trial >= 24
        if shared:
            bo = bn.copy()
        an, ao = rng.normal(size=(r, d)), rng.normal(size=(r, d))
        new, old = bn @ an, bo @ ao
        xn, xg = rng.normal(size=(d, 5)), rng.normal(size=(d, 4))
        cn, cg = xn @ xn.T / 5, xg @ xg.T / 4
        strength, mu = float((trial % 7 + 1) / 3), float((trial % 5 + 1) / 20)
        z = solve_merge(new, old, cn, cg, strength, mu, r, bn)
        # Independent augmented-data least squares, with target old on guard/ridge rows.
        design = np.concatenate((xn / np.sqrt(5), np.sqrt(strength) * xg / 2, np.sqrt(mu) * np.eye(d)), axis=1)
        desired = np.concatenate((new @ xn / np.sqrt(5), np.sqrt(strength) * old @ xg / 2,
                                  np.sqrt(mu) * old), axis=1)
        lstsq = np.linalg.lstsq(design.T, desired.T, rcond=None)[0].T
        gram = (z['numerator'] @ z['dense'].T)
        eigenvalues, vectors = np.linalg.eigh((gram + gram.T) / 2)
        ug = vectors[:, -r:]
        alternative = ug @ (ug.T @ z['dense'])
        ud, sd, vd = np.linalg.svd(z['dense'], full_matrices=False)
        naive = (ud[:, :r] * sd[:r]) @ vd[:r]
        naive_j = objective(naive, new, old, cn, cg, strength, mu)['total']
        rank_j = z['rank_objective']['total']
        fixed_j = z['fixed_objective']['total']
        denominator = max(1.0, abs(rank_j))
        floor_error = abs(rank_j - z['rank_floor']) / denominator
        fixed_identity = abs(fixed_j - z['dense_objective'] - z['fixed_dense_gap']) / denominator
        dense_cross = np.linalg.norm(z['dense'] - lstsq) / max(1, np.linalg.norm(lstsq))
        spectral_cross = np.linalg.norm(z['rank_delta'] - alternative) / max(1, np.linalg.norm(alternative))
        factor_cross = np.linalg.norm(z['B'] @ z['A'] - z['rank_delta']) / max(1, np.linalg.norm(z['rank_delta']))
        assert max(floor_error, fixed_identity, dense_cross, spectral_cross, factor_cross) < 2e-10
        assert naive_j + 1e-9 >= rank_j and fixed_j + 1e-9 >= rank_j
        if shared:
            assert abs(fixed_j - z['dense_objective']) / denominator < 1e-10
            assert abs(rank_j - z['dense_objective']) / denominator < 1e-10
        best_random = float('inf')
        for _ in range(128):
            q, _ = np.linalg.qr(rng.normal(size=(m, r)), mode='reduced')
            candidate = q @ (q.T @ z['dense'])
            sampled = objective(candidate, new, old, cn, cg, strength, mu)['total']
            assert sampled + 1e-9 >= rank_j
            best_random = min(best_random, sampled)
        # Monotonic guard/fidelity+ridgeterm requires mu and the feasible rank set fixed.
        path = [solve_merge(new, old, cn, cg, s, mu, r)['rank_objective']
                for s in (0, 0.1, 0.3, 1, 3, 10, 100)]
        for previous, current in zip(path, path[1:]):
            tol = 1e-8 * max(1, previous['guard'], current['new_plus_ridge'])
            assert current['guard'] <= previous['guard'] + tol
            assert current['new_plus_ridge'] + tol >= previous['new_plus_ridge']
        rows.append(dict(trial=trial, shared_output_space=shared, strength=strength, mu=mu,
                         dense_objective=z['dense_objective'], rank_objective=rank_j,
                         fixed_B_objective=fixed_j, unweighted_svd_objective=naive_j,
                         fixed_B_gap=fixed_j - rank_j, unweighted_svd_gap=naive_j - rank_j,
                         best_of_128_random_subspaces=best_random,
                         rank_floor_relative_error=floor_error, fixed_projection_identity_relative_error=fixed_identity,
                         augmented_lstsq_relative_error=dense_cross, output_gram_eigensolve_relative_error=spectral_cross,
                         factor_reconstruction_relative_error=factor_cross,
                         normal_equation_residual=z['normal_residual'], condition_number=z['condition_number']))
    return dict(cases=len(rows), different_column_cases=24, shared_column_cases=8,
                random_output_subspaces_checked=32 * 128, fixed_mu_tradeoff_paths=32,
                strengths_per_path=7, rows=rows,
                scope='Floating-point diagnostics, not outward-rounded certificates. Exact global optimality follows from the stated quadratic theorem; exact counterexamples are separately rational.')


def main():
    exact, numeric = exact_examples(), numerical_checks()
    out = dict(schema='hepta.wsp.old-target-rank-merge.v1', synthetic=True,
               objective='new response fidelity + s old response fidelity + mu ||delta-old||_F^2; TOTAL rank(delta)<=r',
               assumptions='Same frozen base, fixed PSD input second moments, s>=0, mu>0, no extra factor norm/trust-region/support constraints.',
               exact=exact, numerical=numeric,
               official_source=dict(paper='https://arxiv.org/html/2612.16706', paper_date='2026-12-10',
                    repository='https://github.com/lzrbit/ALTER', commit='770e482888011db216801645a3971f4627831254',
                    operators_git_blob_sha='485971efd24404f6b40f862046dece750bb46887',
                    operators_sha256='17449b9ece3a08d3b1150ad80bb331b2b01466be14579e836477dc340efba548'),
               qualification='ALTER trains its new-task LoRA with gradients, then edits it without gradients. Its original fixed-B theorem is correct for its zero-target incremental proxy. This file changes the target and total-rank constraint.',
               limitations='Layer quadratic proxy only; no end-to-end loss, policy success, NDU, cash return, real checkpoint or held-out evaluation claim.',
               numpy=np.__version__, source_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
    Path(__file__).with_suffix('.json').write_text(json.dumps(out, indent=2) + '\n')
    print(json.dumps(dict(exact=exact, numerical_summary={k: v for k, v in numeric.items() if k != 'rows'},
                         max_relative_error=max(max(z['rank_floor_relative_error'], z['fixed_projection_identity_relative_error'],
                             z['augmented_lstsq_relative_error'], z['output_gram_eigensolve_relative_error'],
                             z['factor_reconstruction_relative_error']) for z in numeric['rows'])), indent=2))


if __name__ == '__main__':
    main()
