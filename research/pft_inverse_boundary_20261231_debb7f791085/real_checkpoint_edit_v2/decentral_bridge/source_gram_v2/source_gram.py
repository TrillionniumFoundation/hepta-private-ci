"""Source-bound diagonal Gram verification with the frozen Typed limits.

This explicit V2 profile leaves the V1 generic PSD/RREF verifier unchanged.
No solver or admission to a deployed model is provided. Callers independently
admit the context and raw projection before invoking this profile.
"""
from dataclasses import dataclass
from fractions import Fraction

from canonical_wire import _parse, _keys, _matrix, _vector, _q
from contexts import validate_context, partition, digest_id, ordered_contributions
from data_axis import RAW_SCHEMA, DATA_STAT_SCHEMA, stat_object
from exact_reference import ZERO, matrix, vector, scale_matrix, matvec, quadratic
from exact_reference import add_matrix, add_vector
from limits_work import MAX_DIM, operation, canonical_bytes, matrix_wire, vector_wire
from records import DataContext, DataNormalStat

PROFILE = "hepta.cell-stats.diagonal-source-gram.v2"


def _raw(observation, target, weights, work):
    work.check(type(observation) is tuple and 1 <= len(observation) <= MAX_DIM,
               "data row count")
    work.check(type(observation[0]) is tuple and 1 <= len(observation[0]) <= MAX_DIM,
               "data primal width")
    m, n = len(observation), len(observation[0])
    matrix(observation, m, n, work)
    vector(target, m, work)
    vector(weights, m, work)
    for weight in weights:
        work.check(weight >= ZERO, "negative diagonal source weight")
    # Retain exactly V1's raw-source identity. No local weight renormalization.
    omega = tuple(tuple(weights[i] if i == j else ZERO for j in range(m))
                  for i in range(m))
    raw_digest = work.digest({"schema": RAW_SCHEMA, "A": matrix_wire(observation),
                              "r": vector_wire(target), "Omega": matrix_wire(omega)})
    work.count("nonnegative_diagonal_weights_verified", m)
    return raw_digest, m, n


def _recompute(context, tag, observation, target, weights, work, cd, ad):
    item = partition(context, tag, work)
    raw_digest, m, n = _raw(observation, target, weights, work)
    work.check(n == len(context.primal_axis) and m == len(item.sample_ids),
               "data dimensions do not match admitted axes")
    work.check(raw_digest == item.raw_digest, "data source binding")
    normal = [[ZERO for _ in range(n)] for _ in range(n)]
    linear = [ZERO for _ in range(n)]
    constant = ZERO
    for row, residual, weight in zip(observation, target, weights):
        weighted_row = tuple(work.mul(weight, x) for x in row)
        weighted_target = work.mul(weight, residual)
        constant = work.add(constant, work.mul(weighted_target, residual))
        for j in range(n):
            linear[j] = work.add(linear[j], work.mul(weighted_target, row[j]))
            for k in range(j, n):
                normal[j][k] = work.add(normal[j][k], work.mul(weighted_row[j], row[k]))
    for j in range(n):
        for k in range(j):
            normal[j][k] = normal[k][j]
    work.count("diagonal_gram_reconstructions_completed")
    return DataNormalStat(cd, ad, tag, raw_digest, m, tuple(tuple(r) for r in normal),
                          tuple(linear), constant)


def _structure(context, stat, work, cd, ad):
    work.check(type(context) is DataContext and type(stat) is DataNormalStat,
               "exact data statistic family required")
    for value in (stat.context_digest, stat.axis_digest, stat.raw_digest):
        digest_id(value, work)
    item = partition(context, stat.tag, work)
    work.check(stat.context_digest == cd and stat.axis_digest == ad,
               "data context/axis mismatch")
    work.check(stat.raw_digest == item.raw_digest, "data raw binding mismatch")
    work.check(type(stat.sample_count) is int and stat.sample_count == len(item.sample_ids),
               "sample coverage")
    n = len(context.primal_axis)
    matrix(stat.normal_matrix, n, n, work)
    vector(stat.normal_vector, n, work)
    work.rational(stat.constant)


def _verify(context, stat, observation, target, weights, work, cd, ad):
    _structure(context, stat, work, cd, ad)
    expected = _recompute(context, stat.tag, observation, target, weights, work, cd, ad)
    work.check(stat == expected, "data statistic does not match diagonal raw source")
    # For any z,t: [z;t]' [[G,g],[g',c]] [z;t]
    # = sum_i w_i (a_i'z + r_i t)^2 >= 0. Exact source equality and w_i >= 0
    # establish the same PSD property without Schur elimination or division.
    work.count("augmented_gram_psd_by_exact_source")
    work.count("diagonal_data_statistic_sources_verified")
    return stat


def verify_diagonal_stat(context, stat, observation, target, weights, trace):
    with operation(trace, "verify_diagonal_stat_v2") as work:
        work.check(type(context) is DataContext, "data context required")
        cd, ad, _, _ = validate_context(context, work)
        return _verify(context, stat, observation, target, weights, work, cd, ad)


def decode_verify_diagonal_stat(context, raw, expected_stat_digest,
                                observation, target, weights, trace):
    """Decode V1 canonical bytes using the explicit source-aware profile.

    Neither a wire digest nor the statistic alone substitutes for raw-source
    recomputation. The original generic decode_stat is unchanged.
    """
    with operation(trace, "decode_verify_diagonal_stat_v2") as work:
        work.check(type(context) is DataContext, "data context required")
        cd, ad, _, _ = validate_context(context, work)
        digest_id(expected_stat_digest, work)
        obj = _parse(raw, work)
        work.check(work.digest(obj) == expected_stat_digest, "admitted statistic identity")
        _keys(obj, {"schema", "axis", "context_digest", "axis_digest", "tag", "raw_digest",
                    "sample_count", "normal_matrix", "normal_vector", "constant"}, work)
        work.check(obj["schema"] == DATA_STAT_SCHEMA and obj["axis"] == "shared-primal-coordinate",
                   "data wire family")
        stat = DataNormalStat(obj["context_digest"], obj["axis_digest"], obj["tag"],
            obj["raw_digest"], obj["sample_count"], _matrix(obj["normal_matrix"], work),
            _vector(obj["normal_vector"], work), _q(obj["constant"], work))
        return _verify(context, stat, observation, target, weights, work, cd, ad)


def encode_verified_diagonal_stat(context, stat, observation, target, weights, trace):
    with operation(trace, "encode_verified_diagonal_stat_v2") as work:
        work.check(type(context) is DataContext, "data context required")
        cd, ad, _, _ = validate_context(context, work)
        _verify(context, stat, observation, target, weights, work, cd, ad)
        raw = canonical_bytes(stat_object(stat))
        work.count("wire_output_bytes", len(raw))
        return raw


@dataclass(frozen=True)
class SourceGramAggregate:
    profile: str
    context_digest: str
    axis_digest: str
    contribution_digests: tuple
    normal_matrix: tuple
    normal_vector: tuple
    constant: Fraction


def aggregate_diagonal_sources(context, contributions, raw_blocks, trace):
    """Recheck every source and add the common prior once; does not solve.

    raw_blocks is an ordered tuple of (tag, A, r, weights). Contributions may
    arrive in any order, but exact roster coverage is mandatory. The return
    record is a new family, separate from a V1 solver's accepted output.
    """
    with operation(trace, "aggregate_diagonal_sources_v2") as work:
        work.check(type(context) is DataContext, "data context required")
        cd, ad, tags, _ = validate_context(context, work)
        ordered = ordered_contributions(context, contributions, DataNormalStat, work)
        work.check(type(raw_blocks) is tuple and len(raw_blocks) == len(tags),
                   "complete raw-source tuple required")
        for tag, block in zip(tags, raw_blocks):
            work.check(type(block) is tuple and len(block) == 4 and block[0] == tag,
                       "raw-source roster or order mismatch")
        normal = scale_matrix(context.prior_metric, context.regularizer, work)
        linear = matvec(normal, context.prior_point, work)
        constant = quadratic(context.prior_point, normal, work)
        identities = []
        for stat, (_, a, r, w) in zip(ordered, raw_blocks):
            _verify(context, stat, a, r, w, work, cd, ad)
            normal = add_matrix(normal, stat.normal_matrix, work)
            linear = add_vector(linear, stat.normal_vector, work)
            constant = work.add(constant, stat.constant)
            identities.append((stat.tag, work.digest(stat_object(stat))))
        work.count("common_prior_applications")
        work.count("source_gram_aggregations_completed")
        return SourceGramAggregate(PROFILE, cd, ad, tuple(identities), normal, linear, constant)
