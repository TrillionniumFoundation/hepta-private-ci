"""Physical-feature statistics and exact shared protected-recovery coefficients."""
from rational_arithmetic import (
    ReferenceError, ZERO, traced, matrix, transpose, identity, multiply,
    subtract, require_equal, require_symmetric, psd_rank, solve_range, gram)
from rational_records import (
    PhysicalStatistic, CommonSolution, OwnerCoefficients, validate_context,
    owner_coordinates, canonical, digest, require_digest)

ROLE = "physical_feature_gram_statistics"
AXES = ("target,target", "protection,protection", "protection,target")


def _local(context, owner, H, K, work):
    n, m = len(context.prefix_ids), len(context.protection_ids)
    coordinates = owner_coordinates(context, owner)
    h = matrix(H, len(coordinates), n, work)
    k = matrix(K, len(coordinates), m, work)
    block_digest = digest({"context": context, "owner": owner, "coordinates": coordinates, "H": h, "K": k}, work)
    return h, k, PhysicalStatistic(context, owner, coordinates, block_digest,
                                  gram(h, work), gram(k, work), multiply(transpose(k), h, work))


def make_physical_statistics(context, owner, H, K, trace):
    with traced(trace, "make_physical_statistics") as work:
        validate_context(context, work)
        _, _, result = _local(context, owner, H, K, work)
        canonical(result, work)
        return result


def _solve_statistics(Q, M, A, work):
    m, n = len(Q), len(A)
    require_symmetric(A, work, "A_NOT_SYMMETRIC")
    rank = psd_rank(Q, work)
    T, pivots = solve_range(Q, M, work)
    if rank != len(pivots):
        raise ReferenceError("Q_RANK_DISAGREEMENT")
    require_equal(multiply(Q, T, work), M, work, "QT_RESIDUAL")
    G = subtract(A, multiply(transpose(M), T, work), work)
    require_symmetric(G, work, "G_NOT_SYMMETRIC")
    try:
        rank_g = psd_rank(G, work)
    except ReferenceError as error:
        if str(error) == "NOT_PSD":
            raise ReferenceError("TARGET_GRAM_NOT_SPD") from error
        raise
    if rank_g != n:
        raise ReferenceError("TARGET_GRAM_NOT_SPD")
    G_inverse, gpivots = solve_range(G, identity(n), work)
    if gpivots != tuple(range(n)):
        raise ReferenceError("G_INVERSE_RANK")
    require_equal(multiply(G, G_inverse, work), identity(n), work, "G_RIGHT_INVERSE")
    require_equal(multiply(G_inverse, G, work), identity(n), work, "G_LEFT_INVERSE")
    return T, G, G_inverse, rank, pivots


def _checked_statistic(statistic, context, work):
    if type(statistic) is not PhysicalStatistic or statistic.context != context:
        raise ReferenceError("STATISTIC_CONTEXT")
    if statistic.role != ROLE or statistic.axes != AXES:
        raise ReferenceError("STATISTIC_ROLE_OR_AXES")
    if statistic.coordinates != owner_coordinates(context, statistic.owner):
        raise ReferenceError("STATISTIC_COORDINATES")
    if not require_digest(statistic.block_digest):
        raise ReferenceError("BLOCK_DIGEST")
    n, m = len(context.prefix_ids), len(context.protection_ids)
    A = matrix(statistic.A, n, n, work)
    Q = matrix(statistic.Q, m, m, work)
    M = matrix(statistic.M, m, n, work)
    canonical(statistic, work)
    return A, Q, M


def _sum_matrices(matrices, rows, cols, work):
    return tuple(tuple(work.total(a[i][j] for a in matrices) for j in range(cols)) for i in range(rows))


def aggregate_protected_statistics(context, statistics, trace):
    with traced(trace, "aggregate_protected_statistics") as work:
        n, m = validate_context(context, work)
        if type(statistics) is not tuple or len(statistics) != len(context.owners):
            raise ReferenceError("COMPLETE_STATISTIC_ROSTER")
        ordered = {}
        for statistic in statistics:
            checked = _checked_statistic(statistic, context, work)
            if statistic.owner in ordered:
                raise ReferenceError("DUPLICATE_STATISTIC_OWNER")
            ordered[statistic.owner] = (statistic, checked)
        if set(ordered) != {owner for owner, _ in context.owners}:
            raise ReferenceError("COMPLETE_STATISTIC_ROSTER")
        canonical((context, statistics), work, 262144)
        entries = tuple(ordered[owner] for owner, _ in context.owners)
        A = _sum_matrices(tuple(x[1][0] for x in entries), n, n, work)
        Q = _sum_matrices(tuple(x[1][1] for x in entries), m, m, work)
        M = _sum_matrices(tuple(x[1][2] for x in entries), m, n, work)
        T, G, G_inverse, rank, pivots = _solve_statistics(Q, M, A, work)
        sources = tuple((stat.owner, digest(stat, work)) for stat, _ in entries)
        answer = CommonSolution(context, sources, A, Q, M, T, G, G_inverse, rank, pivots)
        canonical(answer, work, 262144)
        trace["scope"] = "Q PSD/range plus independent target-G SPD; no pseudoinverse or native weights"
        return answer


def _checked_common(common, context, work):
    if type(common) is not CommonSolution or common.context != context:
        raise ReferenceError("COMMON_CONTEXT")
    if common.selection != "rref_free_zero_solution_of_QT_equals_M":
        raise ReferenceError("COMMON_SELECTION")
    if type(common.statistic_digests) is not tuple or len(common.statistic_digests) != len(context.owners):
        raise ReferenceError("COMMON_ROSTER")
    if any(type(pair) is not tuple or len(pair) != 2 for pair in common.statistic_digests):
        raise ReferenceError("COMMON_ROSTER")
    if tuple(p[0] for p in common.statistic_digests) != tuple(p[0] for p in context.owners):
        raise ReferenceError("COMMON_ROSTER")
    if any(not require_digest(p[1]) for p in common.statistic_digests):
        raise ReferenceError("COMMON_STATISTIC_DIGEST")
    n, m = len(context.prefix_ids), len(context.protection_ids)
    A, Q, M = matrix(common.A, n, n, work), matrix(common.Q, m, m, work), matrix(common.M, m, n, work)
    T, G, G_inverse = matrix(common.T, m, n, work), matrix(common.G, n, n, work), matrix(common.G_inverse, n, n, work)
    expected = _solve_statistics(Q, M, A, work)
    for x, y, label in zip((T, G, G_inverse), expected[:3], ("COMMON_T", "COMMON_G", "COMMON_G_INVERSE")):
        require_equal(x, y, work, label)
    if type(common.protection_rank) is not int or common.protection_rank != expected[3] or common.pivots != expected[4]:
        raise ReferenceError("COMMON_RANK_METADATA")
    work.step("common_solution_revalidations")
    return T, G_inverse


def recover_owner_coefficients(context, owner, H, K, local_statistic, common_solution, trace):
    with traced(trace, "recover_owner_coefficients") as work:
        validate_context(context, work)
        h, k, fresh = _local(context, owner, H, K, work)
        _checked_statistic(local_statistic, context, work)
        local_digest = digest(fresh, work)
        if fresh != local_statistic or local_digest != digest(local_statistic, work):
            raise ReferenceError("LOCAL_STATISTIC_SOURCE_MISMATCH")
        T, G_inverse = _checked_common(common_solution, context, work)
        if (owner, local_digest) not in common_solution.statistic_digests:
            raise ReferenceError("LOCAL_STATISTIC_NOT_IN_COMMON")
        E = multiply(subtract(h, multiply(k, T, work), work), G_inverse, work)
        answer = OwnerCoefficients(context, owner, fresh.coordinates, local_digest,
                                   digest(common_solution, work, 262144), E)
        canonical(answer, work, 262144)
        trace["scope"] = "shared exact E_s only; do not impose per-owner zero protection"
        return answer
