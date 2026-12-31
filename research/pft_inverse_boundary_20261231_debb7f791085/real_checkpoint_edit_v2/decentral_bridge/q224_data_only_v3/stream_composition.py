"""Explicit bounded host composition of <=32-wide exact dyadic data records.

This profile assembles data S/g/c only. The rounded physical metric is a
reference identity, never substituted with I or applied as a verified prior.
No global 224-dimensional Typed statistic or Typed solver is introduced.
"""
from dataclasses import asdict
from fractions import Fraction
import hashlib
import json
import math
import time
import numpy as np

from contexts import context_bytes
from data_axis import stat_object
from dyadic_gram import make_dyadic_stat, decode_verify_dyadic_stat, PROFILE as DYADIC_PROFILE
from dyadic_gram import _exponent, _lift, _scope
from exact_reference import zeros, add_matrix, add_vector
from limits_work import operation, canonical_bytes, MAX_DIM, MAX_PARTS, MAX_BITS
from limits_work import MAX_ARITHMETIC, MAX_HASH_BYTES, MAX_VALIDATIONS
from records import DataContext, DataPartition, SharedBindings
from source_gram import _raw
from protected_reduction import array_identity, digest_object, fp64

PROFILE = "pft.data-only-dyadic-pair-stream.v3"
ATOM = 16
TRANSPORT_NUMERATOR_BITS = 1024
MAX_CACHE_BYTES = 4 * 1024 * 1024
EXPECTED_LIMITS = {"MAX_DIM": 32, "MAX_PARTS": 16, "MAX_BITS": 4096,
                   "MAX_AXIS": 512, "MAX_BYTES": 2097152,
                   "MAX_ARITHMETIC": 1000000, "MAX_HASH_BYTES": 33554432,
                   "MAX_VALIDATIONS": 2000000}
DEFAULT_BATCH = {"cpu_stop_seconds": 500.0, "wall_stop_seconds": 550.0,
                 "typed_arithmetic": 200000000, "typed_hash_bytes": 1073741824,
                 "typed_validations": 250000000, "generated_wire_bytes": 536870912}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class BatchBoundary(RuntimeError):
    pass


class BatchBudget:
    def __init__(self, limits=None, started_wall=None):
        self.limits = dict(DEFAULT_BATCH if limits is None else limits)
        self.wall0 = time.monotonic() if started_wall is None else started_wall
        self.cpu0 = time.process_time()
        self.totals = {"typed_arithmetic": 0, "typed_hash_bytes": 0,
                       "typed_validations": 0, "generated_wire_bytes": 0,
                       "typed_operations": 0}
        self.maxima = {"arithmetic_attempts": 0, "hash_input_bytes": 0,
                       "validation_checks": 0}
        self.cursor = {"phase": "not_started"}

    def check(self, **cursor):
        self.cursor = dict(cursor)
        if time.process_time() >= self.limits["cpu_stop_seconds"]:
            raise BatchBoundary("Predeclared process CPU stop boundary")
        if time.monotonic() - self.wall0 >= self.limits["wall_stop_seconds"]:
            raise BatchBoundary("Predeclared wall stop boundary")

    def consume(self, trace):
        if not trace:
            return
        self.totals["typed_operations"] += 1
        for source, target in (("arithmetic_attempts", "typed_arithmetic"),
                               ("hash_input_bytes", "typed_hash_bytes"),
                               ("validation_checks", "typed_validations")):
            value = trace.get(source, 0)
            need(type(value) is int and value >= 0, "Malformed work counter")
            self.totals[target] += value
            self.maxima[source] = max(self.maxima[source], value)
            if self.totals[target] > self.limits[target]:
                raise BatchBoundary("Batch cumulative " + target + " boundary")

    def wire(self, amount):
        need(type(amount) is int and amount >= 0, "Invalid wire length")
        self.totals["generated_wire_bytes"] += amount
        if self.totals["generated_wire_bytes"] > self.limits["generated_wire_bytes"]:
            raise BatchBoundary("Batch logical generated wire boundary")

    def snapshot(self):
        return {"limits": self.limits, "totals": dict(self.totals),
                "per_operation_maxima": dict(self.maxima),
                "cursor": dict(self.cursor),
                "process_cpu_seconds": time.process_time(),
                "cpu_since_budget_entry": time.process_time() - self.cpu0,
                "wall_since_entry": time.monotonic() - self.wall0}


def compact_work(trace):
    keys = ("integer_majorant_bits", "common_source_exponent", "common_weight_exponent",
            "common_gram_exponent", "maximum_lifted_integer_bits",
            "integer_multiplications_reserved", "integer_additions_reserved",
            "integer_multiplications_completed", "integer_additions_completed")
    return {"operation": trace.get("operation"), "status": trace.get("status"),
            "arithmetic": trace.get("arithmetic_attempts", 0),
            "hash_bytes": trace.get("hash_input_bytes", 0),
            "validations": trace.get("validation_checks", 0),
            "cpu_seconds": trace.get("cpu_seconds"),
            "counts": {k: trace.get("counts", {})[k] for k in keys
                       if k in trace.get("counts", {})}}


def checked_call(budget, function, *args):
    trace = {}
    try:
        answer = function(*args, trace)
        return answer, compact_work(trace)
    finally:
        budget.consume(trace)


def validate_arrays(observation, target, weights):
    a = fp64(observation, "global observation", 2)
    r, w = fp64(target, "global target", 1), fp64(weights, "global weights", 1)
    m, n = a.shape
    need(1 <= m <= 224 and 1 <= n <= 224 and r.shape == w.shape == (m,),
         "Outside explicit host data shape profile")
    need(not np.any(w < 0), "Negative stored global weight")
    need(math.isfinite(float(w.sum())), "Nonfinite global weight sum")
    return m, n


def make_contract(observation, target, weights, metadata, implementation, batch_limits,
                  row_shard_size=28):
    m, n = validate_arrays(observation, target, weights)
    need(type(metadata) is dict and type(implementation) is dict, "Explicit input/source metadata required")
    need(type(row_shard_size) is int and 1 <= row_shard_size <= MAX_DIM,
         "Invalid row shard size")
    ids = metadata["observation_ids"]
    need(type(ids) is list and len(ids) == m and len(set(ids)) == m
         and all(type(x) is str for x in ids), "Complete unique observation roster required")
    actual = {k: array_identity(v) for k, v in
              (("observation", observation), ("target", target), ("global_weights", weights))}
    need(metadata["projection_array_ids"] == actual, "Projection arrays differ from admitted metadata")
    source = metadata["source_identity"]
    required = {"parent", "graph", "features", "protection", "basis", "reference_metric",
                "reference_global_problem"}
    need(type(source) is dict and set(source) == required, "Full source identity roster required")
    axes = tuple("z.%03d" % i for i in range(n))
    partitions = tuple(("rows.%02d" % j, tuple(ids[i:i + row_shard_size]))
                       for j, i in enumerate(range(0, m, row_shard_size)))
    need(1 <= len(partitions) <= MAX_PARTS, "Data partition count exceeds frozen Typed cap")
    binding = SharedBindings(
        parent=source["parent"], graph=source["graph"], features=source["features"],
        protection=source["protection"], basis=source["basis"],
        variable_metric=source["reference_metric"],
        objective=digest_object({"profile": PROFILE, "arrays": actual,
                                 "reference_global_problem": source["reference_global_problem"],
                                 "physical_prior_applied": False}),
        variable_layout=digest_object({"axis": axes, "atom_width": ATOM}),
        residual_layout=digest_object({"ordered_partitions": partitions}),
        residual_metric=digest_object({"kind": "diagonal", "global_weights": actual["global_weights"]}),
        batch_measure=actual["global_weights"],
        units=digest_object({"residual": "native logit", "coordinates": "frozen repaired basis",
                             "composition": "data statistics only"}),
        storage=digest_object({"input": "stored IEEE754 F64", "statistics": "exact dyadic Fraction",
                               "profile": DYADIC_PROFILE}),
        cost_contract=digest_object({"typed": EXPECTED_LIMITS, "batch": batch_limits}),
        implementation=digest_object(implementation), version=1)
    groups = tuple(tuple(range(i, min(i + ATOM, n))) for i in range(0, n, ATOM))
    pairs = tuple((i, i) for i in range(len(groups))) + tuple(
        (i, j) for i in range(len(groups)) for j in range(i + 1, len(groups)))
    return {"schema": PROFILE, "binding": asdict(binding), "projection_array_ids": actual,
            "source_metadata_sha256": digest_object(metadata), "primal_axis": axes,
            "partitions": partitions, "groups": groups, "pair_order": pairs,
            "observations": m, "coordinates": n, "row_shard_size": row_shard_size,
            "record_count": len(pairs) * len(partitions),
            "physical_prior_status": "PENDING_INDEPENDENT_SOURCE_VERIFICATION",
            "physical_prior_applied": False, "reference_metric_treated_as_identity": False,
            "full_physical_L2_solved": False, "implementation": implementation,
            "batch_limits": dict(batch_limits)}


def rational_sources(observation, target, weights):
    # This is a bounded host cache of stored F64 values, not a global Typed record.
    validate_arrays(observation, target, weights)
    return (tuple(tuple(Fraction.from_float(float(x)) for x in row) for row in observation),
            tuple(Fraction.from_float(float(x)) for x in target),
            tuple(Fraction.from_float(float(x)) for x in weights))


def transport_guard(a, r, w, trace):
    """Scalar preflight for the exact cache's 4-MiB transport, no global Gram."""
    with operation(trace, "host_data_cache_transport_majorant_v1") as work:
        _scope(trace)
        trace["returns_typed_statistic"] = False
        rows = tuple(row + (residual,) for row, residual in zip(a, r))
        exponents = tuple(tuple(_exponent(x, work) for x in row) for row in rows)
        ew = tuple(_exponent(x, work) for x in w)
        sx, sw = max(max(row) for row in exponents), max(ew)
        gram_exp = 2 * sx + sw
        work.check(gram_exp < MAX_BITS, "Host cache common denominator bit cap")
        bound = Fraction(0)
        for row, es, weight, weight_e in zip(rows, exponents, w, ew):
            largest = max(abs(_lift(x, e, sx, work)) for x, e in zip(row, es))
            ni = _lift(weight, weight_e, sw, work)
            work.check(ni >= 0, "Negative transport weight")
            bound = work.add(bound, work.mul(Fraction(ni),
                        work.mul(Fraction(largest), Fraction(largest))))
        work.check(bound.denominator == 1 and bound >= 0, "Transport majorant")
        work.check(bound.numerator.bit_length() <= TRANSPORT_NUMERATOR_BITS,
                   "Exact cache transport numerator budget")
        trace["transport_bound"] = {"integer_majorant_bits": bound.numerator.bit_length(),
                                    "common_denominator_exponent": gram_exp,
                                    "numerator_transport_cap": TRANSPORT_NUMERATOR_BITS,
                                    "original_typed_fraction_cap": MAX_BITS}
        return dict(trace["transport_bound"])


def _source_digest(a, r, w, trace):
    with operation(trace, "admit_one_diagonal_raw_source") as work:
        return _raw(a, r, w, work)[0]


def _sum_verified(statistics, width, trace):
    with operation(trace, "sum_verified_pair_without_prior") as work:
        work.check(1 <= width <= MAX_DIM and 1 <= len(statistics) <= MAX_PARTS,
                   "Bounded local pair merge required")
        matrix = zeros(width, width)
        vector = tuple(Fraction(0) for _ in range(width))
        constant = Fraction(0)
        for stat in statistics:
            matrix = add_matrix(matrix, stat.normal_matrix, work)
            vector = add_vector(vector, stat.normal_vector, work)
            constant = work.add(constant, stat.constant)
        work.count("verified_pair_merges_completed")
        work.count("physical_prior_applications", 0)
        return matrix, vector, constant


def _check_limits():
    import limits_work
    need({key: getattr(limits_work, key) for key in EXPECTED_LIMITS} == EXPECTED_LIMITS,
         "Original Typed limits differ")


def _pair_sources(a, r, w, contract, pair, budget):
    groups = contract["groups"]
    i, j = pair
    columns = groups[i] if i == j else groups[i] + groups[j]
    blocks, partitions = [], []
    start = 0
    for tag, ids in contract["partitions"]:
        budget.check(phase="raw_admission", pair=list(pair), tag=tag)
        stop = start + len(ids)
        aa = tuple(tuple(row[c] for c in columns) for row in a[start:stop])
        rr, ww = r[start:stop], w[start:stop]
        raw_digest, _ = checked_call(budget, _source_digest, aa, rr, ww)
        blocks.append((aa, rr, ww))
        partitions.append(DataPartition(tag, tuple(ids), raw_digest))
        start = stop
    need(start == len(a), "Incomplete global row roster")
    width = len(columns)
    context = DataContext(SharedBindings(**contract["binding"]),
        tuple(contract["primal_axis"][c] for c in columns), tuple(partitions),
        Fraction(0), zeros(width, width), tuple(Fraction(0) for _ in columns))
    return context, tuple(blocks)


def accept_pair(assembled, pair, normal, linear, constant):
    """Retain each S_ij once and use repeated g/c and diagonal S as checks."""
    groups = assembled["groups"]
    need(pair in assembled["pair_order"] and pair not in assembled["blocks"],
         "Foreign or duplicate coordinate pair")
    i, j = pair
    ni, nj = len(groups[i]), len(groups[j])
    width = ni if i == j else ni + nj
    need(len(normal) == width and all(len(row) == width for row in normal)
         and len(linear) == width, "Pair output shape")
    if i == j:
        assembled["blocks"][pair] = normal
        assembled["linear"][i] = linear
        if assembled["constant"] is None:
            assembled["constant"] = constant
        else:
            need(assembled["constant"] == constant, "Redundant constant differs")
    else:
        need((i, i) in assembled["blocks"] and (j, j) in assembled["blocks"],
             "Diagonal references must precede offdiagonal pairs")
        need(linear[:ni] == assembled["linear"][i]
             and linear[ni:] == assembled["linear"][j]
             and constant == assembled["constant"], "Redundant g/c differs")
        left = tuple(tuple(row[:ni]) for row in normal[:ni])
        right = tuple(tuple(row[ni:]) for row in normal[ni:])
        need(left == assembled["blocks"][(i, i)] and right == assembled["blocks"][(j, j)],
             "Redundant diagonal Gram differs")
        assembled["blocks"][pair] = tuple(tuple(row[ni:]) for row in normal[:ni])


def validate_assembled(assembled):
    groups, pairs = assembled["groups"], assembled["pair_order"]
    need(tuple(c for group in groups for c in group) == tuple(range(sum(map(len, groups)))),
         "Complete global coordinate roster")
    expected = tuple((i, i) for i in range(len(groups))) + tuple(
        (i, j) for i in range(len(groups)) for j in range(i + 1, len(groups)))
    need(tuple(pairs) == expected and set(assembled["blocks"]) == set(expected)
         and set(assembled["linear"]) == set(range(len(groups)))
         and type(assembled["constant"]) is Fraction, "Incomplete unique S/g/c cache")
    for (i, j), block in assembled["blocks"].items():
        need(len(block) == len(groups[i]) and all(len(row) == len(groups[j]) for row in block),
             "Unique block shape")
        if i == j:
            need(all(block[u][v] == block[v][u] for u in range(len(block)) for v in range(len(block))),
                 "Nonsymmetric diagonal cache")
    for i, vector in assembled["linear"].items():
        need(len(vector) == len(groups[i]), "Unique linear vector shape")


def compose_data(observation, target, weights, metadata, contract, admitted_digest,
                 implementation, budget, emit):
    """Stream all source-verified records and retain only unique exact S/g/c."""
    _check_limits()
    wanted = make_contract(observation, target, weights, metadata, implementation,
                           budget.limits, contract["row_shard_size"])
    need(canonical_bytes(wanted) == canonical_bytes(contract) and digest_object(contract) == admitted_digest,
         "Full global contract differs from frozen admission")
    contract = wanted
    a, r, w = rational_sources(observation, target, weights)
    guard, guard_work = checked_call(budget, transport_guard, a, r, w)
    emit({"kind": "transport_admission", "bound": guard, "work": guard_work,
          "contract_sha256": admitted_digest})
    assembled = {"groups": contract["groups"], "pair_order": contract["pair_order"],
                 "blocks": {}, "linear": {}, "constant": None,
                 "contract_sha256": admitted_digest, "records_verified": 0,
                 "physical_prior_applied": False}
    context_total, stat_total = 0, 0
    for pair in contract["pair_order"]:
        budget.check(phase="pair_start", pair=list(pair))
        context, sources = _pair_sources(a, r, w, contract, pair, budget)
        context_raw, context_work = checked_call(budget, context_bytes, context)
        context_sha = sha(context_raw)
        budget.wire(len(context_raw)); context_total += len(context_raw)
        statistics, seen = [], set()
        for partition, source in zip(context.partitions, sources):
            budget.check(phase="make_statistic", pair=list(pair), tag=partition.tag)
            stat, make_work = checked_call(budget, make_dyadic_stat, context,
                                          partition.tag, *source)
            raw = canonical_bytes(stat_object(stat))
            stat_sha = sha(raw)
            budget.wire(len(raw)); stat_total += len(raw)
            budget.check(phase="verify_statistic", pair=list(pair), tag=partition.tag)
            verified, verify_work = checked_call(budget, decode_verify_dyadic_stat,
                context, raw, stat_sha, *source)
            need(verified.tag == partition.tag and verified.tag not in seen,
                 "Duplicate or reordered data contribution")
            need(verified == stat and canonical_bytes(stat_object(verified)) == raw,
                 "Decoded canonical exact statistic differs")
            seen.add(verified.tag); statistics.append(verified)
            assembled["records_verified"] += 1
            emit({"kind": "data_statistic", "pair": list(pair), "tag": partition.tag,
                  "context_sha256": context_sha, "context_bytes": len(context_raw),
                  "raw_sha256": partition.raw_digest, "statistic_sha256": stat_sha,
                  "statistic_bytes": len(raw), "width": len(context.primal_axis),
                  "rows": len(partition.sample_ids), "make": make_work, "verify": verify_work})
        need(seen == {p.tag for p in context.partitions}, "Missing data contribution")
        budget.check(phase="pair_merge", pair=list(pair))
        (normal, linear, constant), merge_work = checked_call(
            budget, _sum_verified, tuple(statistics), len(context.primal_axis))
        accept_pair(assembled, pair, normal, linear, constant)
        emit({"kind": "coordinate_pair_complete", "pair": list(pair),
              "context_work": context_work, "merge": merge_work,
              "verified_records": len(statistics), "physical_prior_applications": 0})
    validate_assembled(assembled)
    need(assembled["records_verified"] == contract["record_count"], "Incomplete expected record count")
    assembled["summary"] = {
        "source_records_verified": assembled["records_verified"],
        "coordinate_pairs": len(assembled["blocks"]),
        "canonical_context_bytes_once_per_pair": context_total,
        "canonical_statistic_bytes_once_per_record": stat_total,
        "unique_upper_block_values": sum(len(row) for block in assembled["blocks"].values() for row in block),
        "unique_linear_values": sum(map(len, assembled["linear"].values())),
        "unique_constant_values": 1, "transport_admission": guard,
        "global_prior_applications": 0, "physical_prior_status": contract["physical_prior_status"],
        "full_physical_L2_solved": False, "strict_margin_accepted": False,
        "physical_distributed_workers": 0, "model_loads": 0, "model_forwards": 0,
        "training_steps": 0, "logical_statistic_workers": contract["record_count"]}
    return assembled

