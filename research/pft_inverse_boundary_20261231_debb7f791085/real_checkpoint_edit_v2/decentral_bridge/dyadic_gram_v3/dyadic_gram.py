"""Explicit dyadic source-Gram profile with unchanged Typed admission limits.

The integer loop avoids repeated Fraction normalization. Source/context binding,
canonical messages, public dimensions, and all original budgets remain required.
This stricter profile may reject sources accepted by general rational V2.
"""
from fractions import Fraction

from canonical_wire import _parse, _keys, _matrix, _vector, _q
from contexts import validate_context, partition, digest_id, ordered_contributions
from data_axis import DATA_STAT_SCHEMA, stat_object
from exact_reference import scale_matrix, matvec, quadratic, add_matrix, add_vector
from limits_work import MAX_BITS, MAX_ARITHMETIC, operation, canonical_bytes
from records import DataContext, DataNormalStat
from source_gram import _raw, _structure, SourceGramAggregate

PROFILE = "hepta.cell-stats.dyadic-source-gram.v3"


def _scope(trace):
    trace["profile"] = PROFILE
    trace["arithmetic_attempts_interpretation"] = (
        "Original Work calls plus integer-loop multiplication/addition reservations. "
        "A reservation is an upper bound on interrupted loop work; separate completed "
        "counters are exact only when the whole loop returns. Lift shifts, comparisons, "
        "and final Fraction normalizations are separately counted, as original Work "
        "does not count their internal machine instructions.")


def _exponent(value, work):
    work.rational(value)
    denominator = value.denominator
    work.check(denominator & (denominator - 1) == 0,
               "dyadic source denominator required")
    work.count("dyadic_denominators_checked")
    return denominator.bit_length() - 1


def _lift(value, exponent, common, work):
    shift = common - exponent
    work.check(shift >= 0, "negative dyadic lift")
    numerator = value.numerator
    work.check(numerator == 0 or numerator.bit_length() + shift <= MAX_BITS,
               "dyadic lifted integer bit cap")
    lifted = numerator << shift
    work.count("dyadic_integer_lifts")
    work.count("dyadic_lift_shift_bits", shift)
    work.counts["maximum_lifted_integer_bits"] = max(
        work.counts.get("maximum_lifted_integer_bits", 0), lifted.bit_length())
    return lifted


def _reserve(work, multiplies, additions):
    # The unchanged arithmetic budget includes the entire loop before its entry.
    work.arithmetic += multiplies + additions
    work.count("integer_multiplications_reserved", multiplies)
    work.count("integer_additions_reserved", additions)
    work.check(work.arithmetic <= MAX_ARITHMETIC, "arithmetic budget")


def _integer_gram(observation, target, weights, work):
    rows = tuple(a + (r,) for a, r in zip(observation, target))
    exponents = tuple(tuple(_exponent(x, work) for x in row) for row in rows)
    weight_exponents = tuple(_exponent(w, work) for w in weights)
    source_exponent = max(max(row) for row in exponents)
    weight_exponent = max(weight_exponents)
    gram_exponent = 2 * source_exponent + weight_exponent
    work.check(gram_exponent < MAX_BITS, "dyadic common Gram denominator bit cap")
    z = tuple(tuple(_lift(x, e, source_exponent, work) for x, e in zip(row, ers))
              for row, ers in zip(rows, exponents))
    integers_w = tuple(_lift(w, e, weight_exponent, work)
                       for w, e in zip(weights, weight_exponents))
    work.check(all(w >= 0 for w in integers_w), "negative integer source weight")

    # B is computed by the original bounded Fraction operations, not an unchecked
    # assertion. Every signed partial Gram sum is <= B in absolute value. If
    # L_i=max|Z_ij|>=1, the first intermediate N_i*Z_ij is also <=N_i*L_i^2.
    bound = Fraction(0)
    for row, weight in zip(z, integers_w):
        largest = Fraction(max(abs(x) for x in row))
        row_bound = work.mul(Fraction(weight), work.mul(largest, largest))
        bound = work.add(bound, row_bound)
    work.check(bound.denominator == 1 and bound >= 0, "integer Gram majorant")
    bound_integer = bound.numerator
    work.counts["integer_majorant_bits"] = bound_integer.bit_length()
    work.counts["common_source_exponent"] = source_exponent
    work.counts["common_weight_exponent"] = weight_exponent
    work.counts["common_gram_exponent"] = gram_exponent

    width, count = len(rows[0]), len(rows)
    triangular = width * (width + 1) // 2
    multiplies = count * (width + triangular)
    additions = count * triangular
    _reserve(work, multiplies, additions)
    gram = [[0 for _ in range(width)] for _ in range(width)]
    for row, weight in zip(z, integers_w):
        weighted = [weight * value for value in row]
        for j in range(width):
            for k in range(j, width):
                gram[j][k] += weighted[j] * row[k]
    work.count("integer_multiplications_completed", multiplies)
    work.count("integer_additions_completed", additions)
    denominator = 1 << gram_exponent
    for j in range(width):
        for k in range(j, width):
            work.check(abs(gram[j][k]) <= bound_integer, "integer majorant violated")
            value = work.rational(Fraction(gram[j][k], denominator))
            work.count("gram_entry_fraction_normalizations")
            gram[j][k] = value
            gram[k][j] = value
    work.count("integer_gram_reconstructions_completed")
    n = width - 1
    return (tuple(tuple(row[:n]) for row in gram[:n]),
            tuple(gram[j][n] for j in range(n)), gram[n][n])


def _build(context, tag, observation, target, weights, work, cd, ad):
    item = partition(context, tag, work)
    raw_digest, m, n = _raw(observation, target, weights, work)
    work.check(n == len(context.primal_axis) and m == len(item.sample_ids),
               "data dimensions do not match admitted axes")
    work.check(raw_digest == item.raw_digest, "data source binding")
    normal, linear, constant = _integer_gram(observation, target, weights, work)
    return DataNormalStat(cd, ad, tag, raw_digest, m, normal, linear, constant)


def _verify(context, stat, observation, target, weights, work, cd, ad):
    _structure(context, stat, work, cd, ad)
    expected = _build(context, stat.tag, observation, target, weights, work, cd, ad)
    work.check(stat == expected, "data statistic does not match dyadic raw source")
    work.count("augmented_gram_psd_by_exact_source")
    work.count("dyadic_data_statistic_sources_verified")
    return stat


def make_dyadic_stat(context, tag, observation, target, weights, trace):
    with operation(trace, "make_dyadic_stat_v3") as work:
        _scope(trace)
        work.check(type(context) is DataContext, "data context required")
        cd, ad, _, _ = validate_context(context, work)
        stat = _build(context, tag, observation, target, weights, work, cd, ad)
        work.count("augmented_gram_psd_by_exact_source")
        return stat


def verify_dyadic_stat(context, stat, observation, target, weights, trace):
    with operation(trace, "verify_dyadic_stat_v3") as work:
        _scope(trace)
        work.check(type(context) is DataContext, "data context required")
        cd, ad, _, _ = validate_context(context, work)
        return _verify(context, stat, observation, target, weights, work, cd, ad)


def decode_verify_dyadic_stat(context, raw, expected_stat_digest,
                            observation, target, weights, trace):
    with operation(trace, "decode_verify_dyadic_stat_v3") as work:
        _scope(trace)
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


def encode_verified_dyadic_stat(context, stat, observation, target, weights, trace):
    with operation(trace, "encode_verified_dyadic_stat_v3") as work:
        _scope(trace)
        work.check(type(context) is DataContext, "data context required")
        cd, ad, _, _ = validate_context(context, work)
        _verify(context, stat, observation, target, weights, work, cd, ad)
        raw = canonical_bytes(stat_object(stat))
        work.count("wire_output_bytes", len(raw))
        return raw


def aggregate_dyadic_sources(context, contributions, raw_blocks, trace):
    with operation(trace, "aggregate_dyadic_sources_v3") as work:
        _scope(trace)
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
