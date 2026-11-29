"""Exact minimum target-hitting mass on the fixed-B Bellman-optimal DAG."""
from fractions import Fraction
from exact_dag_certificate import TERMINAL

MAX_BITS = 8192


def count(work, budget, name, amount=1):
    work[name] = work.get(name, 0) + amount
    budget()


def bounded(value):
    if value < 0 or max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise ValueError("bounded nonnegative exact hitting mass")
    return value


def minimum_hit(profile, target, work, budget=lambda: None):
    """Conditional on a profile independently rebuilt by optimal_support.prepare."""
    n, order, initial, _, _, edges, _, _ = profile["checked"]
    if type(target) is not int or not 0 <= target < n:
        raise ValueError("original target node")
    count(work, budget, "minimum_hit_DPs_attempted")
    values = [Fraction(0)] * n
    for node in reversed(order):
        count(work, budget, "minimum_hit_nodes")
        if node == target:
            values[node] = Fraction(1)  # Already hit: ignore every subsequent action.
            continue
        choices = []
        for action in profile["optimal_actions"][node]:
            value = Fraction(0)
            if action not in TERMINAL:
                for probability, after, _ in edges[node][action - 1]:
                    count(work, budget, "minimum_hit_edges")
                    value = bounded(value + bounded(probability * values[after]))
            choices.append(value)
            count(work, budget, "minimum_hit_action_values")
        if not choices:
            raise ValueError("nonempty independently rebuilt optimal action set")
        values[node] = min(choices)
    count(work, budget, "minimum_hit_DPs_completed")
    return values[initial]
