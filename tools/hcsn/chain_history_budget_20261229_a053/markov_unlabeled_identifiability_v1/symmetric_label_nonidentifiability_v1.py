"""SOURCE_ONLY exact witnesses for a symmetric two-state model.

No execution, statistical calibration, or confidence coverage is certified by
this module. The proof supplies assumptions; future tests require their own
frozen plan. Exact rational inputs are a code domain, not a restriction of the
real-parameter theorem. No candidate/filter implementation is imported.
"""
from fractions import Fraction

MAX_STEPS = 32
PARAMETER_BITS = 64
RESULT_BITS = 8192


def _fraction(value, bits=PARAMETER_BITS):
    if type(value) is not Fraction:
        raise ValueError("exact Fraction required")
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > bits:
        raise ValueError("fraction bit cap")
    return value


def _model(p, h):
    p, h = _fraction(p), _fraction(h)
    if not (0 < p < 1 and 0 <= h <= 1):
        raise ValueError("p in (0,1) and h in [0,1] required")
    return p, h


def _signs(values, maximum):
    if type(values) is not tuple or len(values) > maximum:
        raise ValueError("bounded tuple required")
    if any(type(x) is not int or x not in (-1, 1) for x in values):
        raise ValueError("exact binary signs required")
    return values


def _result(value):
    return _fraction(value, RESULT_BITS)


def mirror_model(p, h):
    p, h = _model(p, h)
    return 1 - p, h


def flip_hidden(hidden):
    return tuple(-x for x in _signs(hidden, MAX_STEPS + 1))


def joint_probability(p, h, hidden, observed):
    """P(X_0:n=hidden, Y_1:n=observed), uniform X_0.

    This is a single path weight. Computing a path witness alone is not a proof
    of the all-sequence identity or of population calibration.
    """
    p, h = _model(p, h)
    hidden = _signs(hidden, MAX_STEPS + 1)
    observed = _signs(observed, MAX_STEPS)
    if len(hidden) != len(observed) + 1:
        raise ValueError("one more hidden sign than observed signs required")
    weight = Fraction(1, 2)
    for t, y in enumerate(observed, 1):
        transition = 1 - h if hidden[t] == hidden[t - 1] else h
        emission = p if y == hidden[t] else 1 - p
        weight = _result(weight * transition * emission)
    return weight


def prefix_record(p, h, observed):
    """Exact unnormalized forward probabilities; no enumeration or rounding."""
    p, h = _model(p, h)
    observed = _signs(observed, MAX_STEPS)
    plus, minus = Fraction(1, 2), Fraction(1, 2)
    for y in observed:
        predicted_plus = _result((1 - h) * plus + h * minus)
        predicted_minus = _result(h * plus + (1 - h) * minus)
        plus_likelihood = p if y == 1 else 1 - p
        minus_likelihood = 1 - p if y == 1 else p
        plus = _result(predicted_plus * plus_likelihood)
        minus = _result(predicted_minus * minus_likelihood)
    evidence = _result(plus + minus)
    if evidence <= 0:
        raise ValueError("positive observed-prefix probability required")
    return {"plus_joint": plus, "minus_joint": minus, "evidence": evidence,
            "posterior_plus": _result(plus / evidence), "steps": len(observed)}


def mirror_prefix_witness(p, h, observed):
    """A future finite witness; not run and not a universal qualification."""
    original = prefix_record(p, h, observed)
    mirrored = prefix_record(1 - p, h, observed)
    return {"original": original, "mirrored": mirrored,
            "same_observation_weight": original["evidence"] == mirrored["evidence"],
            "complementary_posterior":
                original["posterior_plus"] + mirrored["posterior_plus"] == 1,
            "scope": "one supplied prefix under declared exact model parameters"}


def conditional_risk(q, action_mean):
    """Same-information randomized action mean in [-1,1].

    Conditional independence of action randomization and hidden X given the
    observation information is an external obligation, not checked here.
    """
    q = _fraction(q, RESULT_BITS)
    action_mean = _fraction(action_mean)
    if not (0 <= q <= 1 and -1 <= action_mean <= 1):
        raise ValueError("posterior and action mean domain")
    return _result((1 - action_mean * (2 * q - 1)) / 2)


def paired_regret(q, action_mean, baseline_mean):
    """Both models must use the same observation-measurable action kernels."""
    first = _result(conditional_risk(q, action_mean)
                    - conditional_risk(q, baseline_mean))
    second = _result(conditional_risk(1 - q, action_mean)
                     - conditional_risk(1 - q, baseline_mean))
    return {"original_regret": first, "mirror_regret": second,
            "sum": _result(first + second),
            "scope": "algebra only; no data-based orientation or calibration"}


def formal_double_coverage_lower_bound(p, alpha):
    """Union-bound consequence conditional on two valid coverage statements.

    Merely supplying alpha is not evidence of either coverage statement.
    At p=1/2 the pair is one parameter and its one-event bound is used.
    """
    p, alpha = _fraction(p), _fraction(alpha)
    if not (0 < p < 1 and 0 <= alpha <= 1):
        raise ValueError("p and alpha domain")
    if p == Fraction(1, 2):
        return 1 - alpha
    return max(Fraction(0), 1 - 2 * alpha)

