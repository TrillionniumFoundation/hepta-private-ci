"""Exact witnesses for linear encoder alignment and ridge fusion."""
from fractions import Fraction as Q
from pathlib import Path
import hashlib
import json
import time

ROOT = Path(__file__).resolve().parent

def mat(rows):
    return tuple(tuple(Q(x) for x in row) for row in rows)

def transpose(a):
    return tuple(zip(*a))

def mul(a, b):
    assert len(a[0]) == len(b)
    return tuple(tuple(sum((x*y for x, y in zip(row, col)), Q(0))
                       for col in transpose(b)) for row in a)

def add(a, b):
    assert len(a) == len(b) and all(len(x) == len(y) for x, y in zip(a, b))
    return tuple(tuple(x+y for x, y in zip(row, other)) for row, other in zip(a, b))

def scale(c, a):
    return tuple(tuple(c*x for x in row) for row in a)

def inverse(a):
    n = len(a)
    assert all(len(row) == n for row in a)
    work = [list(row)+[Q(i == j) for j in range(n)] for i, row in enumerate(a)]
    for col in range(n):
        pivot = next(i for i in range(col, n) if work[i][col])
        work[pivot], work[col] = work[col], work[pivot]
        divisor = work[col][col]
        work[col] = [x/divisor for x in work[col]]
        for row in range(n):
            if row != col:
                factor = work[row][col]
                work[row] = [x-factor*y for x, y in zip(work[row], work[col])]
    return tuple(tuple(row[n:]) for row in work)

def stats(features, labels):
    return mul(transpose(features), features), mul(transpose(features), labels)

def solve(s, c, prior, regularizer, strength):
    a = add(s, scale(strength, regularizer))
    b = add(c, scale(strength, mul(regularizer, prior)))
    return mul(inverse(a), b)

def norm_inf(a):
    return max(sum(map(abs, row), Q(0)) for row in a)

def encode(x):
    if isinstance(x, Q): return str(x)
    if isinstance(x, dict): return {k: encode(v) for k, v in x.items()}
    if isinstance(x, (tuple, list)): return [encode(v) for v in x]
    return x

def main():
    start = time.perf_counter()
    identity = mat([[1, 0, 0], [0, 1, 0], [0, 0, 1]])
    transforms = (identity, mat([[2, 1, 0], [0, 1, 1], [0, 0, 1]]),
                  mat([[1, 0, 1], [1, 2, 0], [0, 0, 1]]))
    z = mat([[1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 1, 0], [1, 0, 1],
             [0, 1, 1], [1, 1, 1], [2, -1, 1], [-1, 2, 0], [0, -1, 2],
             [2, 1, -1], [-2, 1, 1]])
    truth = mat([[1, 2], [0, 1], [-1, 1]])
    noise = mat([[Q((-1)**i, 20), Q((i % 3)-1, 30)] for i in range(len(z))])
    y = add(mul(z, truth), noise)
    prior = mat([[Q(1, 5), Q(-1, 7)], [Q(2, 5), Q(3, 7)], [Q(-1, 5), Q(2, 7)]])
    regularizer = mat([[2, 0, 0], [0, 1, 0], [0, 0, 3]])
    strength = Q(3, 2)
    total_s, total_c = stats(z, y)
    direct = solve(total_s, total_c, prior, regularizer, strength)
    aligned, worker_rows, heads = [], [], []
    sum_s, sum_c = mat([[0]*3 for _ in range(3)]), mat([[0]*2 for _ in range(3)])
    for worker, transform in enumerate(transforms):
        inv = inverse(transform)
        assert mul(inv, transform) == identity
        anchors = identity
        local_anchors = mul(transform, anchors)
        recovered = mul(mul(local_anchors, transpose(anchors)),
                        inverse(mul(anchors, transpose(anchors))))
        assert recovered == transform
        indices = list(range(worker, len(z), len(transforms)))
        local_z, local_y = tuple(z[i] for i in indices), tuple(y[i] for i in indices)
        h = mul(local_z, transpose(transform))
        local_s, local_c = stats(h, local_y)
        canonical_s = mul(mul(inv, local_s), transpose(inv))
        canonical_c = mul(inv, local_c)
        assert (canonical_s, canonical_c) == stats(local_z, local_y)
        aligned.append((canonical_s, canonical_c))
        sum_s, sum_c = add(sum_s, canonical_s), add(sum_c, canonical_c)
        local_prior = mul(transpose(inv), prior)
        local_regularizer = mul(mul(transform, regularizer), transpose(transform))
        local_head = solve(local_s, local_c, local_prior, local_regularizer, strength)
        canonical_head = mul(transpose(transform), local_head)
        expected = solve(canonical_s, canonical_c, prior, regularizer, strength)
        assert canonical_head == expected
        wrong_head = solve(local_s, local_c, local_prior, regularizer, strength)
        wrong_canonical = mul(transpose(transform), wrong_head)
        assert (wrong_canonical == expected) == (worker == 0)
        heads.append(canonical_head)
        worker_rows.append(dict(worker=worker, indices=indices, transform=transform,
            recovered_transform=recovered, canonical_head=canonical_head,
            wrong_untransformed_regularizer_head=wrong_canonical))
    assert (sum_s, sum_c) == (total_s, total_c)
    merged = solve(sum_s, sum_c, prior, regularizer, strength)
    assert merged == direct
    naive_average = scale(Q(1, 3), add(add(heads[0], heads[1]), heads[2]))
    assert naive_average != direct
    repeated_prior = solve(sum_s, sum_c, prior, regularizer, 3*strength)
    assert repeated_prior != direct
    holdouts = mat([[2, -1, 3], [-2, 1, 0], [1, 0, -1]])
    assert mul(holdouts, naive_average) != mul(holdouts, direct)
    assert mul(holdouts, repeated_prior) != mul(holdouts, direct)
    kept_s = add(total_s, scale(-1, aligned[1][0]))
    kept_c = add(total_c, scale(-1, aligned[1][1]))
    kept_indices = [i for i in range(len(z)) if i % 3 != 1]
    assert (kept_s, kept_c) == stats(tuple(z[i] for i in kept_indices), tuple(y[i] for i in kept_indices))
    kept_head = solve(kept_s, kept_c, prior, regularizer, strength)
    assert kept_head != direct
    assert solve(add(kept_s, aligned[1][0]), add(kept_c, aligned[1][1]),
                 prior, regularizer, strength) == direct
    rank_one = mat([[1], [0]])
    t0, t1 = mat([[1, 0], [0, 1]]), mat([[1, 0], [0, 2]])
    unseen = mat([[0], [1]])
    assert mul(t0, rank_one) == mul(t1, rank_one)
    assert mul(t0, unseen) != mul(t1, unseen)
    nonlinear_extra = lambda x: x[0]*x[1]*x[2]
    assert all(nonlinear_extra(row) == 0 for row in identity)
    assert nonlinear_extra((Q(1), Q(1), Q(1))) == 1
    t = transforms[1]
    error = mat([[0, Q(1, 100), 0], [0, 0, Q(-1, 200)], [Q(1, 400), 0, 0]])
    estimate = add(t, error)
    inv, inv_est = inverse(t), inverse(estimate)
    eps, inv_norm = norm_inf(error), norm_inf(inv)
    assert inv_norm*eps < 1
    inverse_bound = inv_norm**2*eps/(1-inv_norm*eps)
    actual_inverse_error = norm_inf(add(inv_est, scale(-1, inv)))
    assert actual_inverse_error <= inverse_bound
    output = dict(schema='hepta.linear-encoder-transport.exact-check.v1',
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        exact_arithmetic=True, all_checks_passed=True, independent_users_claimed=0,
        training_examples=len(z), workers=worker_rows, direct_head=direct,
        merged_head=merged, naive_average=naive_average, repeated_prior_head=repeated_prior,
        holdout_predictions=mul(holdouts, direct), withdrawn_worker=1,
        retained_data_head=kept_head, rank_deficient_counterexample=dict(
            anchors=rank_one, transforms=[t0, t1], unseen=unseen),
        nonlinear_counterexample='h(z)=z+(z1*z2*z3,0,0); identical on e1,e2,e3, different at (1,1,1)',
        inverse_perturbation=dict(epsilon=eps, inverse_norm=inv_norm,
            actual_error=actual_inverse_error, bound=inverse_bound),
        scope='Exact conditional algebra witnesses; no production bridge, live federation or semantic transfer claim',
        elapsed_seconds=time.perf_counter()-start)
    (ROOT/'EXACT_RESULTS.json').write_text(json.dumps(encode(output), indent=2)+'\n')
    print(json.dumps(encode({k: output[k] for k in ('all_checks_passed', 'training_examples',
        'inverse_perturbation', 'elapsed_seconds')})))

if __name__ == '__main__':
    main()
