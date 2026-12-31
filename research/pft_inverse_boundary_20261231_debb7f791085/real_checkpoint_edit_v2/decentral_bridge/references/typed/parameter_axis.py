"""Parameter blocks: a shared residual-space dual, never independent full-target solves."""
from exact_reference import ZERO, matrix, vector, psd, transpose, multiply
from exact_reference import matvec, quadratic, dot, solve_columns, solve_vector
from exact_reference import add_matrix, add_vector, zeros, flatten_blocks
from contexts import digest_id, contribution_id_tuple
from contexts import validate_context, partition, ordered_contributions, identifier
from limits_work import MAX_DIM, operation, matrix_wire, vector_wire, rational_wire
from records import ParameterContext, ParameterGramianStat, ParameterDualSolution
from records import ParameterBlockInput, ParameterRecovery, ParameterAssembly

PARAMETER_STAT_SCHEMA = "hepta.cell-stats.parameter-gramian-stat.v1"
PARAMETER_SOLUTION_SCHEMA = "hepta.cell-stats.parameter-dual-solution.v1"
RAW_SCHEMA = "hepta.cell-stats.raw-parameter-block.v1"


def _raw(observation, metric, work):
    work.check(type(observation) is tuple and 1 <= len(observation) <= MAX_DIM,
               "residual row count")
    work.check(type(observation[0]) is tuple and 1 <= len(observation[0]) <= MAX_DIM,
               "parameter block width")
    rows, width = len(observation), len(observation[0])
    matrix(observation, rows, width, work)
    matrix(metric, width, width, work)
    psd(metric, work, strict=True)
    raw = {"schema": RAW_SCHEMA, "C": matrix_wire(observation),
           "M": matrix_wire(metric)}
    return work.digest(raw), rows, width


def parameter_source_digest(observation, metric, trace):
    with operation(trace, "parameter_source_digest") as work:
        return _raw(observation, metric, work)[0]


def stat_object(stat):
    return {"schema": PARAMETER_STAT_SCHEMA, "axis": "shared-residual-coordinate",
            "context_digest": stat.context_digest, "axis_digest": stat.axis_digest,
            "tag": stat.tag, "raw_digest": stat.raw_digest,
            "parameter_count": stat.parameter_count,
            "gramian": matrix_wire(stat.gramian)}


def solution_object(solution):
    return {"schema": PARAMETER_SOLUTION_SCHEMA, "axis": "shared-residual-coordinate",
            "context_digest": solution.context_digest,
            "axis_digest": solution.axis_digest,
            "contribution_digests": [list(item) for item in solution.contribution_digests],
            "dual": vector_wire(solution.dual), "rank": solution.rank,
            "selection_rule": "rref-free-coordinates-zero",
            "energy": rational_wire(solution.energy)}


def _make(context, block, work):
    work.check(type(context) is ParameterContext, "parameter context required")
    work.check(type(block) is ParameterBlockInput, "parameter input type")
    cd, ad, _, _ = validate_context(context, work)
    item = partition(context, block.tag, work)
    raw_digest, rows, width = _raw(block.observation_matrix, block.metric, work)
    work.check(rows == len(context.residual_axis) and width == len(item.parameter_ids),
               "parameter dimensions do not match admitted axes")
    work.check(raw_digest == item.raw_digest, "parameter source binding")
    inverse_action, rank = solve_columns(
        block.metric, transpose(block.observation_matrix), work)
    work.check(rank == width, "parameter metric rank")
    gramian = multiply(block.observation_matrix, inverse_action, work)
    psd(gramian, work)
    work.count("parameter_constructions_completed")
    return ParameterGramianStat(cd, ad, block.tag, raw_digest, width, gramian)


def make_parameter_stat(context, block, trace):
    with operation(trace, "make_parameter_stat") as work:
        return _make(context, block, work)


def check_stat(context, stat, work, context_digest=None, axis_digest=None):
    work.check(type(context) is ParameterContext and type(stat) is ParameterGramianStat,
               "exact parameter statistic family required")
    if context_digest is None:
        context_digest, axis_digest, _, _ = validate_context(context, work)
    for value in (stat.context_digest, stat.axis_digest, stat.raw_digest):
        digest_id(value, work)
    item = partition(context, stat.tag, work)
    work.check(stat.context_digest == context_digest and stat.axis_digest == axis_digest,
               "parameter context/axis mismatch")
    work.check(stat.raw_digest == item.raw_digest, "parameter raw binding mismatch")
    work.check(type(stat.parameter_count) is int
               and stat.parameter_count == len(item.parameter_ids), "parameter coverage")
    q = len(context.residual_axis)
    matrix(stat.gramian, q, q, work)
    psd(stat.gramian, work)
    work.count("parameter_statistics_validated")
    return stat


def _aggregate(context, contributions, work):
    work.check(type(context) is ParameterContext, "parameter context required")
    cd, ad, _, _ = validate_context(context, work)
    ordered = ordered_contributions(context, contributions, ParameterGramianStat, work)
    q = len(context.residual_axis)
    gramian = zeros(q, q)
    identities = []
    for stat in ordered:
        check_stat(context, stat, work, cd, ad)
        gramian = add_matrix(gramian, stat.gramian, work)
        identities.append((stat.tag, work.digest(stat_object(stat))))
    work.count("parameter_aggregations_completed")
    return cd, ad, tuple(identities), gramian


def _solve(context, contributions, work):
    work.count("parameter_dual_solves_attempted")
    cd, ad, identities, gramian = _aggregate(context, contributions, work)
    psd(gramian, work)
    dual, rank = solve_vector(gramian, context.target, work)
    energy = dot(context.target, dual, work)
    work.check(energy >= ZERO, "negative metric energy")
    answer = ParameterDualSolution(cd, ad, identities, dual, rank, energy)
    work.count("parameter_dual_solves_completed")
    return answer


def solve_parameter(context, contributions, trace):
    with operation(trace, "solve_parameter") as work:
        return _solve(context, contributions, work)


def verify_solution(context, contributions, solution, work):
    work.check(type(solution) is ParameterDualSolution, "parameter solution type")
    work.check(type(context) is ParameterContext, "parameter context type")
    digest_id(solution.context_digest, work)
    digest_id(solution.axis_digest, work)
    contribution_id_tuple(solution.contribution_digests, len(context.partitions), work)
    vector(solution.dual, len(context.residual_axis), work)
    work.rational(solution.energy)
    work.check(type(solution.rank) is int
               and 0 <= solution.rank <= len(context.residual_axis), "parameter rank")
    expected = _solve(context, contributions, work)
    work.check(solution == expected, "parameter solution/content mismatch")
    work.count("parameter_solutions_verified")
    return solution


def verify_parameter_solution(context, contributions, solution, trace):
    with operation(trace, "verify_parameter_solution") as work:
        return verify_solution(context, contributions, solution, work)


def _recover_checked(context, contributions, solution, block, work):
    """Only called after common-solution verification within this operation."""
    stat = _make(context, block, work)
    ordered = ordered_contributions(context, contributions, ParameterGramianStat, work)
    matched = next(item for item in ordered if item.tag == block.tag)
    work.check(stat == matched, "local operator does not reproduce admitted Gramian")
    item = partition(context, block.tag, work)
    rhs = matvec(transpose(block.observation_matrix), solution.dual, work)
    values, rank = solve_vector(block.metric, rhs, work)
    work.check(rank == len(item.parameter_ids), "recovery metric rank")
    endpoint = matvec(block.observation_matrix, values, work)
    energy = quadratic(values, block.metric, work)
    work.check(endpoint == matvec(stat.gramian, solution.dual, work),
               "local endpoint invariant")
    work.check(energy == dot(solution.dual, endpoint, work), "local metric-dual invariant")
    work.count("parameter_recoveries_completed")
    return ParameterRecovery(
        solution.context_digest, solution.axis_digest, block.tag, stat.raw_digest,
        work.digest(solution_object(solution)), item.parameter_ids, values, endpoint, energy)


def recover_parameter(context, contributions, solution, block, trace):
    with operation(trace, "recover_parameter") as work:
        verify_solution(context, contributions, solution, work)
        return _recover_checked(context, contributions, solution, block, work)


def _ordered_blocks(context, values, exact_type, work):
    work.check(type(values) is tuple and len(values) == len(context.partitions),
               "complete parameter block tuple")
    work.check(all(type(item) is exact_type for item in values), "parameter block record type")
    tags = tuple(item.tag for item in values)
    for tag in tags:
        identifier(tag, work)
    work.check(len(set(tags)) == len(tags), "duplicate parameter block")
    expected = tuple(item.tag for item in context.partitions)
    work.check(set(tags) == set(expected), "parameter block coverage")
    mapping = {item.tag: item for item in values}
    return tuple(mapping[tag] for tag in expected)


def assemble_parameter(context, contributions, solution, blocks, recoveries, trace):
    """Verify raw local operators before assembly; this is not a communication shortcut."""
    with operation(trace, "assemble_parameter") as work:
        verify_solution(context, contributions, solution, work)
        blocks = _ordered_blocks(context, blocks, ParameterBlockInput, work)
        recoveries = _ordered_blocks(context, recoveries, ParameterRecovery, work)
        endpoint = tuple(ZERO for _ in context.residual_axis)
        energy = ZERO
        value_blocks = []
        for block, recovery in zip(blocks, recoveries):
            item = partition(context, block.tag, work)
            vector(recovery.values, len(item.parameter_ids), work)
            vector(recovery.endpoint, len(context.residual_axis), work)
            work.rational(recovery.energy)
            expected = _recover_checked(context, contributions, solution, block, work)
            work.check(recovery == expected, "recovery is not from the common dual")
            endpoint = add_vector(endpoint, recovery.endpoint, work)
            energy = work.add(energy, recovery.energy)
            value_blocks.append(recovery.values)
        work.check(endpoint == context.target, "global original endpoint residual")
        work.check(energy == solution.energy, "global metric energy identity")
        values = flatten_blocks(value_blocks, work)
        work.count("parameter_assemblies_completed")
        return ParameterAssembly(
            solution.context_digest, work.digest(solution_object(solution)),
            context.parameter_axis, values, endpoint, energy)


def verify_parameter_stat_source(context, stat, block, trace):
    """Recompute the Gramian from its admitted local operator and metric."""
    with operation(trace, "verify_parameter_stat_source") as work:
        check_stat(context, stat, work)
        expected = _make(context, block, work)
        work.check(stat == expected, "parameter statistic does not match raw source")
        work.count("parameter_statistic_sources_verified")
        return stat
