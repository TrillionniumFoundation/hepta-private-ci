"""Exact bounded count arithmetic; never calls a generator or NDU solver."""

from dyadic_endpoint_v1.bounded import Work
from dyadic_endpoint_v1.contract import WireIdentity

from .contract import (
    MAX_OPERATIONS, BranchFloor, CountEndpoint, FloorBinding, FloorRequest,
    FloorResult, SupportKind,
)
from .wire import encode_evidence, encode_source


def _shape(value, size, work, code):
    work.require(type(value) is tuple and len(value) == size, code)


def _binding(value, work):
    work.require(type(value) is FloorBinding, "FLOOR_BINDING_TYPE")
    name = value.innovation_id
    work.require(type(name) is str and 1 <= len(name) <= 64 and name.isascii(),
                 "FLOOR_INNOVATION_ID")
    digests = [value.output_semantics_digest]
    for pair in (value.encoder_generations, value.generator_generations,
                 value.emission_generations, value.critic_generations):
        _shape(pair, 2, work, "FLOOR_GENERATION_PAIR")
        digests.extend(pair)
    for digest in digests:
        work.require(type(digest) is bytes and len(digest) == 32
                     and digest != bytes(32), "FLOOR_GENERATION_DIGEST")
    source, evidence = (value.upstream_source_identity,
                        value.upstream_evidence_identity)
    work.require((source is None) == (evidence is None), "FLOOR_UPSTREAM_PAIR")
    if source is not None:
        for identity, cap in ((source, 36 * 1024 * 1024),
                              (evidence, 64 * 1024 * 1024)):
            work.require(type(identity) is WireIdentity, "FLOOR_UPSTREAM_TYPE")
            work.require(type(identity.bytes) is int and 0 < identity.bytes <= cap,
                         "FLOOR_UPSTREAM_SIZE")
            digest = identity.sha256
            work.require(type(digest) is str and len(digest) == 64
                         and all(ch in "0123456789abcdef" for ch in digest),
                         "FLOOR_UPSTREAM_DIGEST")


def _probability_count(value, remaining, quantum, work):
    work.require(type(value) is int and 0 <= value <= quantum,
                 "FLOOR_COUNT_RANGE")
    work.bound(value, 62)
    work.require(value <= remaining, "FLOOR_ROW_SUM")
    return work.isub(remaining, value)


def _endpoint(value, n, y, quantum, work):
    work.require(type(value) is CountEndpoint, "FLOOR_ENDPOINT_TYPE")
    _shape(value.belief, n, work, "FLOOR_BELIEF_SHAPE")
    remaining = quantum
    for count in value.belief:
        remaining = _probability_count(count, remaining, quantum, work)
    work.require(remaining == 0, "FLOOR_ROW_SUM")
    _shape(value.kernel, n, work, "FLOOR_KERNEL_SHAPE")
    for matrix in value.kernel:
        _shape(matrix, n, work, "FLOOR_KERNEL_SHAPE")
        remaining = quantum
        for row in matrix:
            _shape(row, y, work, "FLOOR_KERNEL_SHAPE")
            for count in row:
                remaining = _probability_count(count, remaining, quantum, work)
        work.require(remaining == 0, "FLOOR_ROW_SUM")


def _coefficient(base_b, end_b, base_k, end_k, y, square, work):
    a = c = s = 0
    twice_square = work.iadd(square, square)
    for i in range(len(base_b)):
        for j in range(len(base_b)):
            old, new = base_k[i][j][y], end_k[i][j][y]
            a = work.iadd(a, work.imul(base_b[i], old))
            c = work.iadd(c, work.imul(end_b[i], new))
            s = work.iadd(s, work.imul(base_b[i], new))
            s = work.iadd(s, work.imul(end_b[i], old))
            work.require(0 <= a <= square and 0 <= c <= square
                         and 0 <= s <= twice_square, "FLOOR_COEFFICIENT_RANGE")
    work.bound(a, 128)
    work.bound(c, 128)
    work.bound(s, 128)
    return a, c, s


def _branch(name, a, c, s, work):
    basic = work.effect("minimum", lambda: min(a, c))
    twice_a, twice_c = work.iadd(a, a), work.iadd(c, c)
    bernstein = work.effect("minimum", lambda: min(twice_a, s, twice_c))
    improved = work.effect("maximum", lambda: max(basic, bernstein))
    work.bound(improved, 128)
    if a > 0 and c > 0:
        support = SupportKind.CLOSED_SEGMENT_POSITIVE
    elif a == c == s == 0:
        support = SupportKind.IDENTICALLY_ZERO
    elif a == 0 and c > 0:
        support = SupportKind.BIRTH_AT_LEFT
    elif a > 0 and c == 0:
        support = SupportKind.DEATH_AT_RIGHT
    else:
        support = SupportKind.INTERIOR_ONLY
    work.require((improved > 0) == (support is SupportKind.CLOSED_SEGMENT_POSITIVE),
                 "FLOOR_SUPPORT_INVARIANT")
    return BranchFloor(name, support, a, c, s, basic, improved)


def _admit_request(spec, work):
    work.require(type(spec) is FloorRequest, "FLOOR_SPEC_TYPE")
    work.require(type(spec.q) is int and 1 <= spec.q <= 61, "FLOOR_PROFILE_Q")
    work.require(type(spec.r) is int and 0 <= spec.r <= 60, "FLOOR_PROFILE_R")
    work.require(spec.q + spec.r + 3 <= 64, "FLOOR_PROFILE_BITS")
    work.require(type(spec.base) is CountEndpoint, "FLOOR_ENDPOINT_TYPE")
    work.require(type(spec.base.belief) is tuple, "FLOOR_BELIEF_SHAPE")
    n = len(spec.base.belief)
    work.require(1 <= n <= 4, "FLOOR_STATE_COUNT")
    work.require(type(spec.outcome_ids) is tuple, "FLOOR_OUTCOME_TUPLE")
    y = len(spec.outcome_ids)
    work.require(1 <= y <= 4, "FLOOR_OUTCOME_COUNT")
    for name in spec.outcome_ids:
        work.require(type(name) is str and 1 <= len(name) <= 32 and name.isascii()
                     and all(ch.isalnum() or ch in "_-" for ch in name),
                     "FLOOR_OUTCOME_ID")
    work.require(len(set(spec.outcome_ids)) == y, "FLOOR_DUPLICATE_OUTCOME")
    _binding(spec.binding, work)
    quantum = work.shift(1, spec.q)
    _endpoint(spec.base, n, y, quantum, work)
    _endpoint(spec.end, n, y, quantum, work)
    return n, y, quantum


def joint_observation_floor(spec: FloorRequest, *, deadline_ns: int,
                            operation_limit: int = MAX_OPERATIONS) -> FloorResult:
    if type(operation_limit) is not int or not 1 <= operation_limit <= MAX_OPERATIONS:
        raise ValueError("operation_limit outside affine-floor bound")
    work = Work(deadline_ns, operation_limit)
    n, y, quantum = _admit_request(spec, work)
    source_wire, source_identity = encode_source(spec, n, work)
    square = work.imul(quantum, quantum)
    exponent = work.iadd(work.iadd(spec.q, spec.q), 1)
    branches = []
    for index, name in enumerate(spec.outcome_ids):
        a, c, s = _coefficient(spec.base.belief, spec.end.belief,
                               spec.base.kernel, spec.end.kernel, index, square, work)
        branches.append(_branch(name, a, c, s, work))
    branches = tuple(branches)
    basic = work.effect("minimum", lambda: min(b.basic_numerator for b in branches))
    improved = work.effect("minimum", lambda: min(b.improved_numerator for b in branches))
    evidence_wire, evidence_identity = encode_evidence(
        branches, exponent, basic, improved, source_identity, work,
    )
    result = FloorResult(
        outcome_ids=spec.outcome_ids, branches=branches, denominator_exponent=exponent,
        global_basic_numerator=basic, global_improved_numerator=improved,
        all_branches_positive=improved > 0, source_identity=source_identity,
        evidence_identity=evidence_identity, source_wire=source_wire,
        evidence_wire=evidence_wire, binding=spec.binding, work=work.finish(),
    )
    work.clock()
    return result
