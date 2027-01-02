"""Independent hidden-label path-mass oracles; imports no posterior solver."""
from fractions import Fraction
from functools import lru_cache
from itertools import product

ZERO = Fraction(0)
MAX_ENUMERATED_POLICIES = 1002


def _validate(b, h, a, p, eta, cost):
    if any(type(x) is not Fraction for x in (b, p, eta, cost)):
        raise TypeError("exact Fraction inputs required")
    if not 0 <= b <= 1 or not Fraction(1, 2) < p <= 1 or not 0 <= eta <= 1 or cost < 0:
        raise ValueError("invalid observation law")
    if any(max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > 64
           for x in (b, p, eta, cost)):
        raise ValueError("rational profile exceeded")
    if type(h) is not int or type(a) is not int or not 0 <= h <= 3 or not 0 <= a <= 4:
        raise ValueError("bounded finite reference only")


def _branches(w0, w1, p, eta):
    # Each pair is JOINT mass of the original hidden label and this entire path.
    # There is no posterior division, normalized predictive probability, or DP lookup.
    return (
        (w0 * eta * (1 - p), w1 * eta * p),
        (w0 * eta * p, w1 * eta * (1 - p)),
        (w0 * (1 - eta), w1 * (1 - eta)),
    )


def _merge(total, eta, children):
    # Pay one fee per resolved attempt, even on the failure branch.
    return (
        sum((x[0] for x in children), ZERO),
        total + sum((x[1] for x in children), ZERO),
        eta * total + sum((x[2] for x in children), ZERO),
    )


def tree_optimum(b, h, a, p, eta, cost):
    """Visit every resolved ternary history; optimize locally without memoization.

    This is a history-tree oracle, not exhaustive Cartesian policy enumeration.
    Tuple entries are terminal correct-label reward, attempts, and observations.
    """
    _validate(b, h, a, p, eta, cost)
    visited = 0

    def visit(w0, w1, successes, attempts):
        nonlocal visited
        visited += 1
        best = (max(w0, w1), ZERO, ZERO)
        action = "stop_zero" if w0 >= w1 else "stop_one"
        q = None
        if successes and attempts:
            branches = _branches(w0, w1, p, eta)
            children = [
                visit(*branches[0], successes - 1, attempts - 1)[0],
                visit(*branches[1], successes - 1, attempts - 1)[0],
                visit(*branches[2], successes, attempts - 1)[0],
            ]
            continuation = _merge(w0 + w1, eta, children)
            q = continuation[0] - cost * continuation[1]
            if q > best[0]:
                best, action = continuation, "observe"
        return best, action, q

    masses, action, q = visit(1 - b, b, h, a)
    return dict(value=masses[0] - cost * masses[1], action=action, q_observe=q,
                reward=masses[0], attempts=masses[1], observations=masses[2],
                visited_nodes=visited)


@lru_cache(maxsize=None)
def policy_count(h, a):
    if type(h) is not int or type(a) is not int or not 0 <= h <= 3 or not 0 <= a <= 4:
        raise ValueError("bounded policy-count profile only")
    if h == 0 or a == 0:
        return 2
    return 2 + policy_count(h - 1, a - 1) ** 2 * policy_count(h, a - 1)


def exhaustive_optimum(b, h, a, p, eta, cost):
    """Evaluate every complete ternary policy, including zero-mass branches."""
    _validate(b, h, a, p, eta, cost)
    expected_count = policy_count(h, a)
    if expected_count > MAX_ENUMERATED_POLICIES:
        raise ValueError("full-policy Cartesian enumeration budget exceeded")

    def policies(successes, attempts):
        yield ("stop_zero",)
        yield ("stop_one",)
        if successes and attempts:
            successful = tuple(policies(successes - 1, attempts - 1))
            failed = tuple(policies(successes, attempts - 1))
            for plus, minus, failure in product(successful, successful, failed):
                yield ("observe", plus, minus, failure)

    visited = 0

    def score(policy, w0, w1):
        nonlocal visited
        visited += 1
        if policy[0] == "stop_zero":
            return w0, ZERO, ZERO
        if policy[0] == "stop_one":
            return w1, ZERO, ZERO
        children = [
            score(child, *weights)
            for child, weights in zip(policy[1:], _branches(w0, w1, p, eta), strict=True)
        ]
        return _merge(w0 + w1, eta, children)

    best, action, best_masses, count = None, None, None, 0
    for policy in policies(h, a):
        count += 1
        masses = score(policy, 1 - b, b)
        value = masses[0] - cost * masses[1]
        if best is None or value > best:
            best, action, best_masses = value, policy[0], masses
    if count != expected_count:
        raise RuntimeError("complete policy enumeration count differs")
    return dict(value=best, action=action, reward=best_masses[0],
                attempts=best_masses[1], observations=best_masses[2],
                enumerated_policies=count, visited_nodes=visited)
