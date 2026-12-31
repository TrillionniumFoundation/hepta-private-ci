"""Data shards: one shared primal coordinate; a common prior is added once."""
from fractions import Fraction

from contexts import digest_id, contribution_id_tuple
from contexts import validate_context, partition, ordered_contributions
from exact_reference import ZERO, matrix, vector, psd, transpose, multiply
from exact_reference import matvec, quadratic, dot, solve_vector
from exact_reference import add_matrix, add_vector, scale_matrix
from limits_work import MAX_DIM, operation, matrix_wire, vector_wire, rational_wire
from records import DataContext, DataNormalStat, DataPrimalSolution

DATA_STAT_SCHEMA = "hepta.cell-stats.data-normal-stat.v1"
DATA_SOLUTION_SCHEMA = "hepta.cell-stats.data-primal-solution.v1"
RAW_SCHEMA = "hepta.cell-stats.raw-data-block.v1"


def _raw(observation, target, weight, work):
    work.check(type(observation) is tuple and 1 <= len(observation) <= MAX_DIM,
               "data row count")
    work.check(type(observation[0]) is tuple and 1 <= len(observation[0]) <= MAX_DIM,
               "data primal width")
    rows, width = len(observation), len(observation[0])
    matrix(observation, rows, width, work)
    vector(target, rows, work)
    matrix(weight, rows, rows, work)
    psd(weight, work)
    payload = {"schema": RAW_SCHEMA, "A": matrix_wire(observation),
               "r": vector_wire(target), "Omega": matrix_wire(weight)}
    return work.digest(payload), rows, width


def data_source_digest(observation, target, weight, trace):
    with operation(trace, "data_source_digest") as work:
        return _raw(observation, target, weight, work)[0]


def stat_object(stat):
    return {"schema": DATA_STAT_SCHEMA, "axis": "shared-primal-coordinate",
            "context_digest": stat.context_digest, "axis_digest": stat.axis_digest,
            "tag": stat.tag, "raw_digest": stat.raw_digest,
            "sample_count": stat.sample_count,
            "normal_matrix": matrix_wire(stat.normal_matrix),
            "normal_vector": vector_wire(stat.normal_vector),
            "constant": rational_wire(stat.constant)}


def solution_object(solution):
    return {"schema": DATA_SOLUTION_SCHEMA, "axis": "shared-primal-coordinate",
            "context_digest": solution.context_digest,
            "axis_digest": solution.axis_digest,
            "contribution_digests": [list(item) for item in solution.contribution_digests],
            "point": vector_wire(solution.point), "rank": solution.rank,
            "selection_rule": "rref-free-coordinates-zero",
            "objective_value": rational_wire(solution.objective_value)}


def _make(context, tag, observation, target, weight, work):
    work.check(type(context) is DataContext, "data context required")
    context_digest, axis_digest, _, _ = validate_context(context, work)
    item = partition(context, tag, work)
    raw_digest, rows, width = _raw(observation, target, weight, work)
    work.check(width == len(context.primal_axis) and rows == len(item.sample_ids),
               "data dimensions do not match admitted axes")
    work.check(raw_digest == item.raw_digest, "data source binding")
    weighted = multiply(weight, observation, work)
    adjoint = transpose(observation)
    normal_matrix = multiply(adjoint, weighted, work)
    normal_vector = matvec(adjoint, matvec(weight, target, work), work)
    constant = quadratic(target, weight, work)
    work.count("data_constructions_completed")
    return DataNormalStat(context_digest, axis_digest, tag, raw_digest, rows,
                          normal_matrix, normal_vector, constant)


def make_data_stat(context, tag, observation, target, weight, trace):
    with operation(trace, "make_data_stat") as work:
        return _make(context, tag, observation, target, weight, work)


def check_stat(context, stat, work, context_digest=None, axis_digest=None):
    work.check(type(context) is DataContext and type(stat) is DataNormalStat,
               "exact data statistic family required")
    if context_digest is None:
        context_digest, axis_digest, _, _ = validate_context(context, work)
    for value in (stat.context_digest, stat.axis_digest, stat.raw_digest):
        digest_id(value, work)
    item = partition(context, stat.tag, work)
    work.check(stat.context_digest == context_digest and stat.axis_digest == axis_digest,
               "data context/axis mismatch")
    work.check(stat.raw_digest == item.raw_digest, "data raw binding mismatch")
    work.check(type(stat.sample_count) is int
               and stat.sample_count == len(item.sample_ids), "sample coverage")
    n = len(context.primal_axis)
    matrix(stat.normal_matrix, n, n, work)
    vector(stat.normal_vector, n, work)
    work.rational(stat.constant)
    psd(stat.normal_matrix, work)
    anchor, _ = solve_vector(stat.normal_matrix, stat.normal_vector, work)
    work.check(stat.constant >= dot(stat.normal_vector, anchor, work),
               "normal-statistic augmented Gram is not PSD")
    work.count("data_statistics_validated")
    return stat


def _aggregate(context, contributions, work):
    work.check(type(context) is DataContext, "data context required")
    cd, ad, _, _ = validate_context(context, work)
    ordered = ordered_contributions(context, contributions, DataNormalStat, work)
    # No per-part regularizer field exists. This prior appears exactly once.
    normal_matrix = scale_matrix(context.prior_metric, context.regularizer, work)
    normal_vector = matvec(normal_matrix, context.prior_point, work)
    constant = quadratic(context.prior_point, normal_matrix, work)
    identities = []
    for stat in ordered:
        check_stat(context, stat, work, cd, ad)
        normal_matrix = add_matrix(normal_matrix, stat.normal_matrix, work)
        normal_vector = add_vector(normal_vector, stat.normal_vector, work)
        constant = work.add(constant, stat.constant)
        identities.append((stat.tag, work.digest(stat_object(stat))))
    work.count("common_prior_applications")
    work.count("data_aggregations_completed")
    return cd, ad, tuple(identities), normal_matrix, normal_vector, constant


def _solve(context, contributions, work):
    work.count("data_solves_attempted")
    cd, ad, identities, normal_matrix, normal_vector, constant = _aggregate(
        context, contributions, work)
    psd(normal_matrix, work)
    point, rank = solve_vector(normal_matrix, normal_vector, work)
    energy = work.add(work.sub(quadratic(point, normal_matrix, work),
                               work.mul(Fraction(2), dot(normal_vector, point, work))),
                      constant)
    value = work.div(energy, Fraction(2))
    work.check(value >= ZERO, "negative squared-residual objective")
    answer = DataPrimalSolution(cd, ad, identities, point, rank, value)
    work.count("data_solves_completed")
    return answer


def solve_data(context, contributions, trace):
    with operation(trace, "solve_data") as work:
        return _solve(context, contributions, work)


def verify_solution(context, contributions, solution, work):
    work.check(type(solution) is DataPrimalSolution, "data solution type")
    work.check(type(context) is DataContext, "data context type")
    digest_id(solution.context_digest, work)
    digest_id(solution.axis_digest, work)
    contribution_id_tuple(solution.contribution_digests, len(context.partitions), work)
    vector(solution.point, len(context.primal_axis), work)
    work.rational(solution.objective_value)
    work.check(type(solution.rank) is int
               and 0 <= solution.rank <= len(context.primal_axis), "data rank")
    # Verification recomputes the finite reference, including canonical selection.
    expected = _solve(context, contributions, work)
    work.check(solution == expected, "data solution/content mismatch")
    work.count("data_solutions_verified")
    return solution


def verify_data_solution(context, contributions, solution, trace):
    with operation(trace, "verify_data_solution") as work:
        return verify_solution(context, contributions, solution, work)


def verify_data_stat_source(context, stat, observation, target, weight, trace):
    """Recompute the sufficient statistic from its admitted raw data."""
    with operation(trace, "verify_data_stat_source") as work:
        check_stat(context, stat, work)
        expected = _make(context, stat.tag, observation, target, weight, work)
        work.check(stat == expected, "data statistic does not match raw source")
        work.count("data_statistic_sources_verified")
        return stat
