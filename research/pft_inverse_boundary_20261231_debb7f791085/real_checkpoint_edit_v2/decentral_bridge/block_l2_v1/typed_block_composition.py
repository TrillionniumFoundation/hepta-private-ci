"""Compose frozen TypedV1 data records without enlarging its 32-axis limit.

Coordinate atoms have width <=16. Each diagonal or two-atom union is a genuine
<=32-dimensional TypedV1 data problem. All cross terms are retained; the global
prior and FP64 block Cholesky live in a separate, explicitly declared host layer.
"""
from dataclasses import asdict, dataclass
from fractions import Fraction
import hashlib
import math
import time
import numpy as np

from contexts import context_bytes
from data_axis import verify_data_stat_source, stat_object
from exact_reference import add_matrix, add_vector, zeros
from limits_work import MAX_DIM, MAX_PARTS, canonical_bytes, operation
from records import DataContext, DataPartition, SharedBindings
from row_to_typed_data import array_digest, raw_reference, attach_data_stat
from protected_reduction import ReducedProblem, problem_descriptor, digest_object, array_identity

ATOM = 16


@dataclass(frozen=True)
class PairContribution:
    host_context_digest: str
    pair: tuple
    context: DataContext
    statistics: tuple


def frozen_contract(problem, binding, primal_axis, data_partitions):
    """Freeze local content identities; this function does not grant admission."""
    if type(problem) is not ReducedProblem or type(binding) is not SharedBindings:
        raise ValueError("Exact problem and shared-binding types required")
    n, q = problem.observation.shape
    if not (1 <= q <= 224 and 1 <= n <= 224):
        raise ValueError("Nonzero reduced width <=224 required; zero rank is handled directly")
    d = problem.basis.shape[0]
    if (problem.basis.shape != (d, q) or problem.offset.shape != (d,)
            or problem.prior_point.shape != (q,) or problem.metric.shape != (q, q)
            or problem.target.shape != (n,) or problem.global_weights.shape != (n,)
            or type(problem.regularizer) is not float or not math.isfinite(problem.regularizer)
            or problem.regularizer <= 0 or np.any(problem.global_weights < 0)
            or not np.array_equal(problem.metric, problem.metric.T)):
        raise ValueError("Reduced physical-L2 shape, measure, metric or regularizer differs")
    with np.errstate(over="ignore", invalid="ignore"):
        weight_sum = float(problem.global_weights.sum())
    if not math.isfinite(weight_sum):
        raise ValueError("Nonfinite global weight sum")
    if type(primal_axis) is not tuple or len(primal_axis) != q or len(set(primal_axis)) != q:
        raise ValueError("Complete ordered coordinate identities required")
    if type(data_partitions) is not tuple or not 1 <= len(data_partitions) <= MAX_PARTS:
        raise ValueError("Explicit bounded logical data partitions required")
    if any(type(part) is not tuple or len(part) != 2 or type(part[1]) is not tuple
           or not 1 <= len(part[1]) <= MAX_DIM for part in data_partitions):
        raise ValueError("Each logical data partition must contain 1..32 observations")
    tags = tuple(part[0] for part in data_partitions)
    ids = tuple(item for _, rows in data_partitions for item in rows)
    if len(set(tags)) != len(tags) or len(ids) != n or len(set(ids)) != n:
        raise ValueError("Duplicate or incomplete data roster")
    if (binding.basis != array_identity(problem.basis)
            or binding.variable_metric != array_identity(problem.metric)
            or binding.batch_measure != array_identity(problem.global_weights)
            or binding.features != problem.provenance["source_arrays"]["features"]
            or binding.protection != problem.provenance["source_arrays"]["protection"]):
        raise ValueError("Physical basis, metric, source or global measure binding differs")
    return {"schema": "pft.typed-pair-composition.protected-l2.v1",
            "binding": asdict(binding), "problem": problem_descriptor(problem),
            "primal_axis": primal_axis, "data_partitions": data_partitions,
            "atom_width": ATOM, "global_prior_applications": 1,
            "local_prior_applications": 0, "physical_workers_verified": False}


def _layout(contract):
    q = len(contract["primal_axis"])
    groups = tuple(tuple(range(i, min(i + ATOM, q))) for i in range(0, q, ATOM))
    return groups, tuple((i, j) for i in range(len(groups)) for j in range(i, len(groups)))


def _admit(problem, binding, contract, expected_digest):
    wanted = frozen_contract(problem, binding, contract["primal_axis"], contract["data_partitions"])
    if contract != wanted or digest_object(contract) != expected_digest:
        raise ValueError("Host contract/source differs from independently admitted identity")
    return _layout(contract)


def _pair_raw(problem, binding, contract, groups, pair, trace):
    i, j = pair
    columns = groups[i] if i == j else groups[i] + groups[j]
    raw_blocks, partitions = [], []
    start = 0
    for tag, ids in contract["data_partitions"]:
        stop = start + len(ids)
        a = np.array(problem.observation[start:stop, columns], dtype=np.float64, order="C", copy=True)
        r = problem.target[start:stop].copy()
        w = problem.global_weights[start:stop].copy()
        admitted = {"observation": array_digest(a), "target": array_digest(r), "global_weights": array_digest(w)}
        local = {}
        raw = raw_reference(a, r, w, admitted, local)
        trace.append(local)
        raw_blocks.append(raw)
        partitions.append(DataPartition(tag, ids, raw[3]))
        start = stop
    width = len(columns)
    context = DataContext(binding, tuple(contract["primal_axis"][x] for x in columns),
                          tuple(partitions), Fraction(0), zeros(width, width),
                          tuple(Fraction(0) for _ in columns))
    return context, tuple(raw_blocks)


def make_pair_contributions(problem, binding, contract, admitted_contract_digest, trace):
    if type(trace) is not dict or trace:
        raise ValueError("Fresh plain trace required")
    wall, cpu = time.perf_counter(), time.process_time()
    trace.update(operation="make_typed_pair_contributions", status="running", raw_traces=[], attachment_traces=[])
    try:
        groups, pairs = _admit(problem, binding, contract, admitted_contract_digest)
        result, wire_bytes = [], 0
        for pair in pairs:
            context, raw = _pair_raw(problem, binding, contract, groups, pair, trace["raw_traces"])
            context_raw = context_bytes(context, {})
            context_digest = hashlib.sha256(context_raw).hexdigest()
            stats = []
            for part, source in zip(context.partitions, raw):
                local = {}
                stat = attach_data_stat(context, part.tag, source, binding, context_digest, part.sample_ids, local)
                trace["attachment_traces"].append(local)
                stats.append(stat)
                wire_bytes += len(canonical_bytes(stat_object(stat)))
            wire_bytes += len(context_raw)
            result.append(PairContribution(admitted_contract_digest, pair, context, tuple(stats)))
        trace.update(status="completed", atom_count=len(groups), pair_count=len(pairs),
                     data_records=sum(len(x.statistics) for x in result),
                     context_and_statistic_canonical_bytes=wire_bytes,
                     local_prior_applications=0, model_calls=0, physical_workers_executed=0)
        return tuple(result)
    except BaseException as error:
        trace.update(status="failed", error_type=type(error).__name__, error=str(error)[:512])
        raise
    finally:
        trace.update(wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu)


def aggregate_pair_contributions(problem, binding, contract, admitted_contract_digest, contributions, trace):
    """Verify from admitted projected raw arrays, then retain each Gram block once.

    Cross-pair copies of g and c are consistency checks, not extra observations.
    Exact rational statistics are converted once per assembled block to FP64.
    The original physical H/K checks still remain mandatory.
    """
    if type(trace) is not dict or trace:
        raise ValueError("Fresh plain trace required")
    wall, cpu = time.perf_counter(), time.process_time()
    trace.update(operation="aggregate_typed_pair_contributions", status="running",
                 raw_verification_traces=[], source_check_traces=[], merge_traces=[])
    try:
        groups, pairs = _admit(problem, binding, contract, admitted_contract_digest)
        if type(contributions) is not tuple or len(contributions) != len(pairs) or any(type(x) is not PairContribution for x in contributions):
            raise ValueError("Complete exact pair contribution roster required")
        by_pair = {x.pair: x for x in contributions}
        if len(by_pair) != len(pairs) or set(by_pair) != set(pairs):
            raise ValueError("Duplicate, foreign or missing coordinate pair")
        exact_blocks, exact_rhs, copies = {}, {}, []
        constant = None
        for pair in pairs:
            packet = by_pair[pair]
            expected_context, raw = _pair_raw(problem, binding, contract, groups, pair, trace["raw_verification_traces"])
            if packet.host_context_digest != admitted_contract_digest or packet.context != expected_context:
                raise ValueError("Full pair context or source roster differs")
            if type(packet.statistics) is not tuple or len(packet.statistics) != len(raw):
                raise ValueError("Incomplete data contribution roster")
            width = len(expected_context.primal_axis)
            summed, rhs, c = zeros(width, width), tuple(Fraction(0) for _ in range(width)), Fraction(0)
            merged_trace = {}
            for stat, source, part in zip(packet.statistics, raw, expected_context.partitions):
                if stat.tag != part.tag:
                    raise ValueError("Data contribution order/identity differs")
                local = {}
                verify_data_stat_source(expected_context, stat, source[0], source[1], source[2], local)
                trace["source_check_traces"].append(local)
            with operation(merged_trace, "sum_one_admitted_coordinate_pair") as work:
                for stat in packet.statistics:
                    summed = add_matrix(summed, stat.normal_matrix, work)
                    rhs = add_vector(rhs, stat.normal_vector, work)
                    c = work.add(c, stat.constant)
            trace["merge_traces"].append(merged_trace)
            i, j = pair
            ni = len(groups[i])
            if i == j:
                exact_blocks[pair] = summed
                exact_rhs[i] = rhs
                if constant is None:
                    constant = c
                elif c != constant:
                    raise ValueError("Repeated objective constant disagrees")
            else:
                exact_blocks[pair] = tuple(tuple(row[ni:]) for row in summed[:ni])
                copies.append((i, j, rhs[:ni], rhs[ni:], c))
        for i, j, gi, gj, c in copies:
            if gi != exact_rhs[i] or gj != exact_rhs[j] or c != constant:
                raise ValueError("Cross-pair redundant g/c copies disagree")
        data_blocks = {pair: np.array(value, dtype=np.float64) for pair, value in exact_blocks.items()}
        data_rhs = {i: np.array(value, dtype=np.float64) for i, value in exact_rhs.items()}
        blocks, rhs = {}, {}
        prior_vector = problem.metric @ problem.prior_point
        for i, j in pairs:
            index = np.ix_(groups[i], groups[j])
            blocks[i, j] = data_blocks[i, j] + problem.regularizer * problem.metric[index]
            if i == j:
                rhs[i] = data_rhs[i] + problem.regularizer * prior_vector[list(groups[i])]
        if not all(np.isfinite(v).all() for v in tuple(blocks.values()) + tuple(rhs.values())):
            raise ValueError("Nonfinite rational-to-FP64 conversion or global prior")
        trace.update(status="completed", global_prior_applications=1,
                     stored_unique_upper_block_values=sum(x.size for x in data_blocks.values()),
                     converted_rhs_values=sum(x.size for x in data_rhs.values()),
                     source_records_verified=sum(len(x.statistics) for x in contributions),
                     numeric_scope="exact statistics of projected stored FP64 inputs, then FP64 conversion/prior/solve",
                     physical_source_relation_certified=False, model_calls=0)
        return groups, blocks, rhs
    except BaseException as error:
        trace.update(status="failed", error_type=type(error).__name__, error=str(error)[:512])
        raise
    finally:
        trace.update(wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu)


def solve_block_spd(groups, upper, rhs, trace):
    """Block Cholesky/Schur elimination; no missing cross block is treated as zero."""
    if type(trace) is not dict or trace:
        raise ValueError("Fresh plain trace required")
    wall, cpu = time.perf_counter(), time.process_time()
    count = len(groups)
    expected = {(i, j) for i in range(count) for j in range(i, count)}
    if set(upper) != expected or set(rhs) != set(range(count)) or any(not 1 <= len(g) <= MAX_DIM for g in groups):
        raise ValueError("Every <=32 coordinate block and cross block is required")
    if not 1 <= sum(map(len, groups)) <= 224 or tuple(x for group in groups for x in group) != tuple(range(sum(map(len, groups)))):
        raise ValueError("Coordinate blocks must exactly partition the ordered global axis")
    for (i, j), value in upper.items():
        if type(value) is not np.ndarray or value.dtype != np.float64 or value.shape != (len(groups[i]), len(groups[j])) or not np.isfinite(value).all():
            raise ValueError("Invalid finite FP64 Gram block")
        if i == j and not np.array_equal(value, value.T):
            raise ValueError("Nonsymmetric diagonal Gram block")
    for i, value in rhs.items():
        if type(value) is not np.ndarray or value.dtype != np.float64 or value.shape != (len(groups[i]),) or not np.isfinite(value).all():
            raise ValueError("Invalid finite FP64 RHS block")
    trace.update(operation="fp64_block_cholesky_schur", status="running")
    try:
        lower = {}
        for k in range(count):
            diagonal = upper[k, k].copy()
            for t in range(k):
                diagonal -= lower[k, t] @ lower[k, t].T
            if not np.isfinite(diagonal).all():
                raise ValueError("Nonfinite Schur pivot")
            lower[k, k] = np.linalg.cholesky(diagonal)
            for i in range(k+1, count):
                cross = upper[k, i].T.copy()
                for t in range(k):
                    cross -= lower[i, t] @ lower[k, t].T
                lower[i, k] = np.linalg.solve(lower[k, k], cross.T).T
        forward, point = {}, {}
        for k in range(count):
            value = rhs[k].copy()
            for t in range(k):
                value -= lower[k, t] @ forward[t]
            forward[k] = np.linalg.solve(lower[k, k], value)
        for k in reversed(range(count)):
            value = forward[k].copy()
            for t in range(k+1, count):
                value -= lower[t, k].T @ point[t]
            point[k] = np.linalg.solve(lower[k, k].T, value)
        answer = np.concatenate([point[i] for i in range(count)])
        if not np.isfinite(answer).all():
            raise ValueError("Nonfinite block solution")
        residual = 0.0
        for i in range(count):
            value = -rhs[i].copy()
            for j in range(count):
                matrix = upper[i, j] if i <= j else upper[j, i].T
                value += matrix @ point[j]
            residual = max(residual, float(np.max(np.abs(value), initial=0.0)))
        trace.update(status="completed", coordinate_blocks=count,
                     max_factor_or_solve_width=max(map(len, groups)),
                     normal_residual_max_abs=residual,
                     physical_workers_executed=0, model_calls=0, deployment_accepted=False)
        return answer
    except BaseException as error:
        trace.update(status="failed", error_type=type(error).__name__, error=str(error)[:512])
        raise
    finally:
        trace.update(wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu)
