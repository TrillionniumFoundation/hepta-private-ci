"""Exact inverse of two specified binary64 RN-even additions.

Pure reference mathematics. No files, model/runtime imports, search, fitting,
parameter writes or policy adoption. Captured u is input, not a claim about
another BLAS invocation. Signed zeros compare as equal real values.
"""

from fractions import Fraction
from rn64_reference import ContractError, _word, decode_word, round_fraction, add_words

SIGN = 1 << 63
MAX_POS = 0x7FEFFFFFFFFFFFFF


def canonical_zero(word):
    word = _word(word)
    return 0 if word in (0, SIGN) else word


def successor(word):
    """Numerical successor, with the two zero encodings identified."""
    word = canonical_zero(word)
    if word == MAX_POS:
        raise ContractError("finite numerical successor unavailable")
    if word == 0:
        return 1
    return canonical_zero(word - 1 if word & SIGN else word + 1)


def predecessor(word):
    """Numerical predecessor, with the two zero encodings identified."""
    word = canonical_zero(word)
    if word == (SIGN | MAX_POS):
        raise ContractError("finite numerical predecessor unavailable")
    if word == 0:
        return SIGN | 1
    return canonical_zero(word + 1 if word & SIGN else word - 1)


def upper_cut(word):
    """Return exact RN upper midpoint and whether equality is admitted."""
    word = canonical_zero(word)
    return ((decode_word(word) + decode_word(successor(word))) / 2,
            not bool(word & 1))


def _fraction(value):
    if type(value) is not Fraction:
        raise ContractError("exact Fraction required")
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > 8192:
        raise ContractError("rational extent exceeded")
    return value


def floor_bound(bound, inclusive):
    """Largest finite word below an interior open or closed exact bound."""
    bound = _fraction(bound)
    if type(inclusive) is not bool:
        raise ContractError("inclusive must be bool")
    word = canonical_zero(round_fraction(bound))
    value = decode_word(word)
    if value > bound or (value == bound and not inclusive):
        word = predecessor(word)
    return word


def ceil_nonnegative_bound(bound, inclusive):
    """Smallest nonnegative finite word above an open/closed bound."""
    bound = _fraction(bound)
    if type(inclusive) is not bool:
        raise ContractError("inclusive must be bool")
    if bound < 0 or (bound == 0 and inclusive):
        return 0, 0
    word = canonical_zero(round_fraction(bound))
    value = decode_word(word)
    if value < bound or (value == bound and not inclusive):
        word = successor(word)
    if word & SIGN:
        raise ArithmeticError("nonnegative ceiling invariant")
    return word, 1


def scale_exponent(words):
    """Smallest e >= 0 bounding all |F(word)| by 2**e; require e <= 1020."""
    if type(words) not in (list, tuple) or not 1 <= len(words) <= 5000:
        raise ContractError("one to 5000 words required")
    maximum = max(Fraction(1), *(abs(decode_word(w)) for w in words))
    exponent = maximum.numerator.bit_length() - maximum.denominator.bit_length()
    if Fraction(1 << exponent) < maximum:
        exponent += 1
    if not 0 <= exponent <= 1020:
        raise ContractError("power-of-two scale exceeds the proved finite domain")
    return exponent


def _scale(exponent):
    if type(exponent) is not int or not 0 <= exponent <= 1020:
        raise ContractError("scale exponent must be integer in [0,1020]")
    return Fraction(1 << exponent), (exponent + 1026) << 52


def specified_q(u, bias, t):
    """Two RN operations, with a separate stored bias subtraction."""
    u, bias, t = _word(u), _word(bias), _word(t)
    if t & SIGN:
        raise ContractError("parameter t must have canonical nonnegative encoding")
    edited_bias = add_words(bias, t ^ SIGN)
    return add_words(u, edited_bias)


def single_threshold(u, bias, terminal, strict, exponent):
    """First nonnegative binary64 t for q(t) <= T or q(t) < T.

    The parameter is restricted to [0,8*A]. This directed rounding construction
    uses no bisection. Final predicates verify its endpoint and immediate prior
    nonnegative word, when that word exists.
    """
    u, bias, terminal = _word(u), _word(bias), _word(terminal)
    if type(strict) is not bool:
        raise ContractError("strict must be bool")
    A, last_word = _scale(exponent)
    if abs(decode_word(u)) > A or abs(decode_word(bias)) > A:
        raise ContractError("u or original bias exceeds supplied scale")
    T = decode_word(terminal)
    if not 0 <= T <= 1:
        raise ContractError("terminal value must lie in [0,1]")
    terminal = canonical_zero(terminal)
    target = predecessor(terminal) if strict else terminal
    first_cut, first_closed = upper_cut(target)
    bias_bound = first_cut - decode_word(u)
    last_bias = floor_bound(bias_bound, first_closed)
    second_cut, second_closed = upper_cut(last_bias)
    lower_t = decode_word(bias) - second_cut
    first_t, ceil_rn = ceil_nonnegative_bound(lower_t, second_closed)
    if not 0 <= first_t <= last_word:
        raise ArithmeticError("8*A endpoint and direct inverse disagree")
    def satisfied(t):
        q = decode_word(specified_q(u, bias, t))
        return q < T if strict else q <= T
    if not satisfied(first_t):
        raise ArithmeticError("constructed endpoint does not satisfy predicate")
    prior_false = None
    if first_t:
        prior_false = not satisfied(first_t - 1)
        if not prior_false:
            raise ArithmeticError("constructed endpoint is not first")
    return {
        "threshold_word": first_t,
        "last_parameter_word": last_word,
        "strict": strict,
        "target_word": target,
        "first_cut": first_cut,
        "first_cut_inclusive": first_closed,
        "stored_bias_bound": bias_bound,
        "greatest_allowed_bias_word": last_bias,
        "second_cut": second_cut,
        "second_cut_inclusive": second_closed,
        "parameter_lower_bound": lower_t,
        "threshold_predicate": True,
        "prior_predicate_false": prior_false,
        "rn_fraction_conversions": 1 + ceil_rn,
        "verification_predicates": 1 + int(bool(first_t)),
        "verification_rn_additions": 2 + 2 * int(bool(first_t)),
        "search_queries": 0,
        "model_calls": 0,
        "native_calls": 0,
        "core_calls": 0,
        "parameter_writes": 0,
        "quality_evaluated": False,
        "adoption_authorized": False,
    }


def state_threshold(u3, bias3, terminal, terminal_action, legal_q, exponent):
    """Intersect legal continuation upper sets using their maximum threshold.

    out[0:3] maps to WAIT=1, READ=2, REPAIR=3. Terminal action is the low-index
    argmax among legal STOP=0, CALL=4, PUT=5, supplied by an independently
    checked record. This function does not establish that record.
    """
    if (type(u3) is not tuple or type(bias3) is not tuple
            or len(u3) != 3 or len(bias3) != 3):
        raise ContractError("three u and bias words required as tuples")
    tuple(_word(w) for w in u3 + bias3)
    if type(terminal_action) is not int or terminal_action not in (0, 4, 5):
        raise ContractError("terminal action must be STOP, CALL or PUT")
    if (type(legal_q) is not tuple or not 1 <= len(legal_q) <= 3
            or any(type(i) is not int or i not in (1, 2, 3) for i in legal_q)
            or tuple(sorted(set(legal_q))) != legal_q):
        raise ContractError("legal Q actions require a nonempty sorted unique tuple")
    if terminal_action == 0 and terminal != 0:
        raise ContractError("STOP terminal score must be canonical +0")
    if terminal_action != 0 and decode_word(terminal) <= 0:
        raise ContractError("CALL/PUT terminal winner must beat legal STOP=+0")
    pieces = tuple(single_threshold(u3[i - 1], bias3[i - 1], terminal,
                                    terminal_action != 0, exponent)
                   for i in legal_q)
    return {"threshold_word": max(row["threshold_word"] for row in pieces),
            "pieces": pieces, "legal_q": legal_q,
            "terminal_action": terminal_action,
            "policy_or_prefix_qualification": False,
            "quality_evaluated": False, "adoption_authorized": False}
