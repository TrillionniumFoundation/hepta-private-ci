"""Exact identical-feature batch append; research numeric state only.

Depends on unmodified SHA-pinned online_schur_v1.py. No model, target generation,
owner grant, network, or mean Observation. Only materialized tuples are accepted.
"""
import struct
import online_schur_v1 as v1

_Q = v1.Q


def _aggregate_delta(x, weight, target_sum, target_square, m):
    # Delta K=W*x*x^T, delta q=m*x, delta c=q, including target scatter.
    wx = tuple(v1._m(weight, value, m) for value in x)
    k = [[_Q(0)] * v1.DIM for _ in range(v1.DIM)]
    for i in range(v1.DIM):
        for j in range(i, v1.DIM):
            value = v1._m(wx[i], x[j], m)
            k[i][j] = k[j][i] = value
    q = tuple(v1._m(target_sum, value, m) for value in x)
    m.event("identical_feature_aggregate_moments")
    return v1.Moments(tuple(tuple(row) for row in k), q, target_square)


def _aggregate_rank_update(old, x, weight, target_sum, target_square, sum_square, m):
    f = tuple(x[j] for j in v1.FREE)
    g = tuple(x[j] for j in v1.GAIN)
    u = v1._mv(old.p, f, m)
    d = v1._dot(f, u, m)
    l = v1._dot(f, old.v, m)
    z = v1._vector_add(g, v1._mv(v1._transpose(old.r), f, m), m, True)
    a = v1._a(_Q(1), v1._m(weight, d, m), m)
    if a <= 0:
        raise v1.RankFailure("identical batch free-block SPD denominator")
    k = v1._d(weight, a, m)
    wl = v1._m(weight, l, m)
    eta = v1._d(v1._s(target_sum, wl, m), a, m)
    p = v1._matrix_add(
        old.p, v1._scale_matrix(v1._outer(u, u, m), k, m), m, True)
    v = tuple(v1._a(old.v[i], v1._m(u[i], eta, m), m) for i in range(21))
    r = v1._matrix_add(
        old.r, v1._scale_matrix(v1._outer(u, z, m), k, m), m)
    s = v1._matrix_add(
        old.s, v1._scale_matrix(v1._outer(z, z, m), k, m), m)
    t = tuple(v1._a(old.t[i], v1._m(z[i], eta, m), m) for i in range(2))
    # C'=C+q+(W*l^2-2*m*l-m^2*d)/(1+W*d); sum_square is exact m^2.
    numerator = v1._s(
        v1._s(v1._m(wl, l, m),
              v1._m(_Q(2), v1._m(target_sum, l, m), m), m),
        v1._m(sum_square, d, m), m)
    c = v1._a(v1._a(old.c, target_square, m), v1._d(numerator, a, m), m)
    result = v1.Reduced(p, v, r, s, t, c)
    v1._check_reduced(result, m)
    m.event("identical_feature_rank_updates")
    return result


def append_identical_feature_batch_v2(state, rows, m):
    """Append every original member using one rank-one numerical update.

    Equality is the first 184 original finite-f64 bytes, not approximate equality.
    Problem, original anchor, regularization and Frame are taken from state.
    Exceptions preserve immutable state; Meter retains attempted arithmetic,
    including the V1 over-budget attempt which does not execute its operation.
    """
    if type(m) is not v1.Meter:
        raise v1.ContractError("a V1 arithmetic Meter is required")
    m.event("identical_feature_batches_started")
    if type(state) is not v1.OnlineSchur:
        raise v1.ContractError("a V1 OnlineSchur numeric state is required")
    if type(rows) is not tuple or not 1 <= len(rows) <= 32:
        raise v1.ContractError("materialized tuple of 1..32 members required")
    if len(state.rows) + len(rows) > 4096:
        raise v1.ContractError("retained member bound")
    ordered = v1._members(state.rows + rows)  # already bounded before tuple()
    feature_bytes = rows[0].binary64_row[:184]
    if any(row.binary64_row[:184] != feature_bytes for row in rows[1:]):
        raise v1.ContractError("original feature bytes are not identical")
    m.event("identical_feature_members_checked", len(rows))
    raw_x = struct.unpack("<23d", feature_bytes)
    x = tuple(v1._m(_Q.from_float(raw_x[j]), v1._power(state.frame.d[j]), m)
              for j in range(v1.DIM))
    m.event("identical_common_feature_vectors_scaled")
    weight = target_sum = target_square = _Q(0)
    for row in rows:
        raw_y = struct.unpack("<d", row.binary64_row[184:])[0]
        y = v1._m(_Q.from_float(raw_y), v1._power(state.frame.dy), m)
        weight = v1._a(weight, row.weight, m)
        target_sum = v1._a(target_sum, v1._m(row.weight, y, m), m)
        target_square = v1._a(
            target_square, v1._m(row.weight, v1._m(y, y, m), m), m)
        m.event("identical_targets_scaled")
    if weight == 0:
        if target_sum != 0 or target_square != 0:
            raise v1.ContractError("zero nonnegative weight has nonzero target moments")
        result = v1.OnlineSchur(v1._TOKEN, state.problem, state.frame, ordered,
                               state.data, state.total, state.reduced)
        m.event("identical_zero_weight_numeric_noops")
    else:
        if weight < 0:
            raise v1.ContractError("negative aggregate weight")
        sum_square = v1._m(target_sum, target_sum, m)
        scatter_numerator = v1._s(v1._m(weight, target_square, m), sum_square, m)
        if scatter_numerator < 0:
            raise v1.ContractError("negative weighted target scatter")
        delta = _aggregate_delta(x, weight, target_sum, target_square, m)
        reduced = _aggregate_rank_update(
            state.reduced, x, weight, target_sum, target_square, sum_square, m)
        data = v1._moments_add(state.data, delta, m)
        total = v1._moments_add(state.total, delta, m)
        result = v1.OnlineSchur(v1._TOKEN, state.problem, state.frame, ordered,
                               data, total, reduced)
    m.event("identical_feature_batch_commits")
    m.event("identical_feature_members_retained", len(rows))
    return result
