"""Read-only algebra for recorded E6 semantics. Preparation only, no runner.

No model, graph construction, optimizer, parameter writer or Runtime authority.
Caller-supplied records still require an external trusted execution receipt.
Logical 147 coordinates are [Q1 hidden48,bias; Q2 hidden48,bias; Q3 hidden48,bias].
They are not a physical checkpoint byte layout or a writer contract.
"""

from dataclasses import dataclass
from fractions import Fraction
import json
import math
import struct


DIMENSION = 147
HIDDEN_WORDS = 49
CONTINUATION = (1, 2, 3)
TERMINAL = (0, 4, 5)
MAX_ROWS = 64
MAX_RATIONAL_BITS = 16384
BINDING_KEYS = frozenset({
    "checkpoint_sha256", "actor_source_sha256", "state_schema_sha256",
    "numeric_profile_sha256", "public_sha256", "state_sha256",
})
AUXILIARY_KEYS = frozenset({
    "public43_sha256", "mass33_sha256", "bank9_sha256", "hidden48_sha256",
    "four_head_words_sha256", "belief_word_sha256",
})


class ContractError(ValueError):
    """Malformed input; never a finding that a model failed a quality gate."""


def require(condition, code):
    if not condition:
        raise ContractError(code)


def rational(value):
    require(type(value) in (int, Fraction), "EXACT_RATIONAL_TYPE")
    result = Fraction(value)
    require(result.numerator.bit_length() <= MAX_RATIONAL_BITS
            and result.denominator.bit_length() <= MAX_RATIONAL_BITS,
            "EXACT_RATIONAL_EXTENT")
    return result


def words(raw, count):
    require(type(raw) is bytes and len(raw) == 8 * count, "F64_EXTENT")
    values = struct.unpack("<" + "d" * count, raw)
    require(all(math.isfinite(x) for x in values), "FINITE_F64")
    return tuple(Fraction.from_float(x) for x in values)


def legal_mask(mask):
    require(type(mask) is list and len(mask) == 6
            and all(type(x) is bool for x in mask) and any(mask), "LEGAL_MASK")
    return tuple(mask)


def first_argmax(scores, mask):
    require(type(scores) is tuple and len(scores) == 6, "SIX_EXACT_SCORES")
    values = tuple(rational(x) for x in scores)
    allowed = legal_mask(mask)
    return max((a for a in range(6) if allowed[a]), key=lambda a: (values[a], -a))


def digest_map(value, required):
    require(type(value) is dict and set(value) == required, "DIGEST_KEY_SET")
    require(all(type(x) is str and len(x) == 64
                and all(c in "0123456789abcdef" for c in x)
                for x in value.values()), "SHA256_WORD")
    return dict(value)


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii")


def score_record(record):
    required = {"schema", "binding", "auxiliary", "scores_f64le_hex", "legal", "action"}
    require(type(record) is dict and set(record) == required, "SCORE_RECORD_KEYS")
    require(record["schema"] == "hepta.e6.forward-score-record.v1", "SCORE_SCHEMA")
    digest_map(record["binding"], BINDING_KEYS)
    digest_map(record["auxiliary"], AUXILIARY_KEYS)
    text = record["scores_f64le_hex"]
    require(type(text) is str and len(text) == 96
            and all(c in "0123456789abcdef" for c in text), "SCORE_HEX")
    raw = bytes.fromhex(text)
    scores = words(raw, 6)
    require(type(record["action"]) is int and 0 <= record["action"] < 6,
            "ACTION_TYPE_RANGE")
    require(first_argmax(scores, record["legal"]) == record["action"], "RECORDED_ARGMAX")
    return raw, scores


def check_zero_record_pair(parent, zero_edit):
    """Compare already-recorded bytes; does not authenticate their origin."""
    score_record(parent)
    score_record(zero_edit)
    require(canonical(parent) == canonical(zero_edit), "ZERO_RECORD_NOT_IDENTICAL")
    return {
        "schema": "hepta.e6.recorded-zero-identity.v1",
        "status": "recorded_fields_identical",
        "decision": None,
        "actual_forward_origin_verified": False,
        "scope": "all declared record fields; external trusted source and execution binding required",
    }


@dataclass(frozen=True)
class Halfspace:
    """The ideal condition gap + coefficients @ actual_delta >= 0 (or > 0)."""

    coefficients: tuple
    gap: Fraction
    strict: bool
    desired_action: int
    other_action: int


def check_halfspace(row):
    require(type(row) is Halfspace and type(row.coefficients) is tuple
            and len(row.coefficients) == DIMENSION, "HALFSPACE_SHAPE")
    require(type(row.strict) is bool, "STRICT_TYPE")
    require(type(row.desired_action) is int and type(row.other_action) is int
            and 0 <= row.desired_action < 6 and 0 <= row.other_action < 6
            and row.desired_action != row.other_action, "PAIR_ACTIONS")
    require(row.strict == (row.other_action < row.desired_action), "PAIR_TIE_RELATION")
    rational(row.gap)
    for coefficient in row.coefficients:
        rational(coefficient)
    return row


def action_response(action, hidden):
    require(type(action) is int and 0 <= action < 6, "RESPONSE_ACTION")
    result = [Fraction()] * DIMENSION
    if action in CONTINUATION:
        start = (action - 1) * HIDDEN_WORDS
        result[start:start + HIDDEN_WORDS] = hidden
    return tuple(result)


def ideal_policy_halfspaces(scores_f64le, hidden49_f64le, mask, desired_action):
    """Build a proposal model only; no claim about actual BLAS rounding."""
    scores = words(scores_f64le, 6)
    hidden = words(hidden49_f64le, HIDDEN_WORDS)
    require(hidden[-1] == 1, "BIAS_COORDINATE_ONE")
    allowed = legal_mask(mask)
    require(type(desired_action) is int and 0 <= desired_action < 6
            and allowed[desired_action], "DESIRED_LEGAL_ACTION")
    desired = action_response(desired_action, hidden)
    rows = []
    for other_action in range(6):
        if not allowed[other_action] or other_action == desired_action:
            continue
        other = action_response(other_action, hidden)
        rows.append(Halfspace(
            tuple(a - b for a, b in zip(desired, other, strict=True)),
            scores[desired_action] - scores[other_action],
            other_action < desired_action, desired_action, other_action,
        ))
    return tuple(rows)


def pair_ball_obstruction(row, radius):
    """Exact single-row obstruction. No obstruction does not mean feasibility."""
    row = check_halfspace(row)
    radius = rational(radius)
    require(radius >= 0, "NONNEGATIVE_RADIUS")
    gap = rational(row.gap)
    norm2 = sum((rational(x) ** 2 for x in row.coefficients), Fraction())
    reach2 = radius ** 2 * norm2
    if norm2 == 0:
        impossible = gap < 0 or (gap == 0 and row.strict)
    elif gap < 0:
        impossible = gap ** 2 > reach2 or (row.strict and gap ** 2 == reach2)
    else:
        impossible = gap == 0 and row.strict and radius == 0
    return {
        "status": "ideal_pair_unreachable" if impossible else "no_pair_obstruction",
        "decision": None,
        "gap": gap, "coefficient_norm_squared": norm2,
        "radius_squared": radius ** 2, "maximum_linear_response_squared": reach2,
        "strict": row.strict, "machine_arithmetic_certified": False,
        "joint_feasibility_claim": False,
    }


def nonnegative_combination_contradiction(rows, multipliers):
    """Check an offered exact witness; never search for multipliers."""
    require(type(rows) is tuple and type(multipliers) is tuple
            and 0 < len(rows) == len(multipliers) <= MAX_ROWS, "WITNESS_EXTENT")
    for row in rows:
        check_halfspace(row)
    weights = tuple(rational(x) for x in multipliers)
    require(all(x >= 0 for x in weights), "NONNEGATIVE_MULTIPLIERS")
    columns = tuple(sum((w * rational(row.coefficients[j])
                         for w, row in zip(weights, rows, strict=True)), Fraction())
                    for j in range(DIMENSION))
    constant = sum((w * rational(row.gap)
                    for w, row in zip(weights, rows, strict=True)), Fraction())
    strict_weight = any(w > 0 and row.strict for w, row in zip(weights, rows, strict=True))
    eliminated = all(x == 0 for x in columns)
    contradiction = eliminated and (constant < 0 or (constant == 0 and strict_weight))
    return {
        "status": "ideal_linear_contradiction" if contradiction else "no_certificate",
        "decision": None, "summed_coefficients": columns,
        "summed_gap": constant, "positive_weight_on_strict_row": strict_weight,
        "machine_arithmetic_certified": False,
        "feasibility_claim_when_no_certificate": False,
    }


def anchored_continuation_score(terminal_word, terminal_utility, expected_child_value, scale):
    """U excludes the current call; child V includes its own and future calls."""
    terminal_word, terminal_utility, expected_child_value, scale = (
        rational(x) for x in (terminal_word, terminal_utility, expected_child_value, scale)
    )
    require(scale > 0, "POSITIVE_SCORE_SCALE")
    return {
        "status": "conditional_exact_coordinate",
        "decision": None,
        "score": terminal_word + (expected_child_value - terminal_utility) / scale,
        "baseline_or_bellman_values_verified": False,
    }


def first_divergence_bounds(probability_upper):
    """Conditional bounds for the fixed [-3,1] reward and [1,7] call domain."""
    p = rational(probability_upper)
    require(0 <= p <= 1, "PROBABILITY_UPPER_DOMAIN")
    return {
        "status": "conditional_impact_bound",
        "decision": None,
        "probability_upper": p,
        "absolute_mean_difference_upper": 4 * p,
        "absolute_calls_difference_upper": 6 * p,
        "absolute_CVaR95_difference_upper": min(Fraction(4), 80 * p),
        "absolute_NDU_difference_upper": Fraction(203, 50) * p + min(Fraction(1), 20 * p),
        "coupling_and_support_verified": False,
        "improvement_direction_claim": False,
    }
