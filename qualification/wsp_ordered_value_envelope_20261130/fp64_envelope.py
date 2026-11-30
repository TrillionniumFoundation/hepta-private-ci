"""Universal ordered-binary64 value error for a supplied finite acyclic graph.

The graph and original numeric execution profile must be authenticated by an
outer owner. This module performs exact rational arithmetic, no model execution.
It covers stored terminal values and the original subtract/multiply/add order.
"""
from fractions import Fraction
import math
import operator
import sys

TERMINAL = (0, 4, 5)
UNIT = Fraction(1, 1 << 53)
HALF_SUBNORMAL = Fraction(1, 1 << 1075)
MAXIMUM = Fraction.from_float(sys.float_info.max)
MAX_BITS = 32768
MAX_NODES = 20000
MAX_EDGES = 200000


def scalar(value):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("finite stored binary64 value required")
    return Fraction.from_float(value)


def guarded(value):
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise OverflowError("bounded exact value enclosure")
    return value


def rounding(absolute_bound, work):
    """Round-to-nearest, gradual-underflow error; refuse possible overflow."""
    if absolute_bound < 0:
        raise ValueError("nonnegative absolute bound required")
    work["rounding_bounds"] = work.get("rounding_bounds", 0) + 1
    error = guarded(UNIT * absolute_bound + HALF_SUBNORMAL)
    magnitude = guarded(absolute_bound + error)
    if magnitude > MAXIMUM:
        raise OverflowError("finite rounding cannot be certified")
    return magnitude, error


def ordered_value_envelope(graph, work=None, budget=lambda: None):
    """Return uniform bounds valid for every legal policy and the max-value DP.

    E bounds |V_binary64 - V_exact_stored_DAG|. M bounds |V_binary64|.
    No probability renormalization is performed, even for non-unit row sums.
    No mask, score, action, cached graph or parameter is modified.
    """
    if work is None:
        work = {}
    masks, terminal, edges = graph["masks"], graph["terminal"], graph["edges"]
    n = len(masks)
    if not 1 <= n <= MAX_NODES or len(terminal) != n or len(edges) != n:
        raise ValueError("complete bounded graph required")
    order = [operator.index(i) for i in graph["order"]]
    initial = operator.index(graph["initial"])
    if sorted(order) != list(range(n)) or not 0 <= initial < n:
        raise ValueError("complete topological permutation required")
    position = {node: i for i, node in enumerate(order)}
    magnitudes, errors = [Fraction(0)] * n, [Fraction(0)] * n
    local_edges = 0
    work["graphs_attempted"] = work.get("graphs_attempted", 0) + 1
    for node in reversed(order):
        budget()
        if len(masks[node]) != 6 or len(terminal[node]) != 6 or len(edges[node]) != 3:
            raise ValueError("original six-action graph required")
        choices = []
        for action in range(6):
            if not masks[node][action]:
                continue
            if action in TERMINAL:
                choices.append((abs(scalar(terminal[node][action])), Fraction(0)))
                continue
            magnitude, error = Fraction(0), Fraction(0)
            for entry in edges[node][action - 1]:
                budget()
                local_edges += 1
                work["edge_records"] = work.get("edge_records", 0) + 1
                if local_edges > MAX_EDGES or len(entry) != 3:
                    raise ValueError("bounded complete edge records required")
                probability, after, fee = entry
                probability, fee = scalar(probability), scalar(fee)
                after = operator.index(after)
                if (probability < 0 or fee < 0 or not 0 <= after < n
                        or position[after] <= position[node]):
                    raise ValueError("original nonnegative forward DAG edge required")
                if probability == 0:
                    continue
                # Python: total += probability * (float(values[after]) - fee).
                sub_m, sub_round = rounding(guarded(magnitudes[after] + fee), work)
                sub_e = guarded(errors[after] + sub_round)
                product_m, product_round = rounding(guarded(probability * sub_m), work)
                product_e = guarded(probability * sub_e + product_round)
                magnitude, add_round = rounding(guarded(magnitude + product_m), work)
                error = guarded(error + product_e + add_round)
            choices.append((magnitude, error))
        if not choices:
            raise ValueError("at least one legal action required")
        magnitudes[node] = max(pair[0] for pair in choices)
        errors[node] = max(pair[1] for pair in choices)
        work["nodes_enclosed"] = work.get("nodes_enclosed", 0) + 1
    budget()
    work["graphs_completed"] = work.get("graphs_completed", 0) + 1
    return dict(initial_magnitude=magnitudes[initial], initial_error=errors[initial],
        magnitudes=tuple(magnitudes), errors=tuple(errors), nodes=n,
        scope="All legal policies and max DP under original ordered RN binary64 arithmetic.")


def exact_mean_bridge(exact_gap, envelopes):
    """A fixed exact-DAG mean gap remains a binary64-value gap if positive.

    This is the exact arithmetic mean of binary64 utility words. It does NOT
    certify np.mean's additional reduction/division rounding or an argmax head.
    """
    if not isinstance(exact_gap, Fraction) or exact_gap < 0 or not envelopes:
        raise ValueError("exact nonnegative original certificate gap required")
    checked = []
    for entry in envelopes:
        if (not isinstance(entry, dict) or not isinstance(entry.get("initial_error"), Fraction)
                or entry["initial_error"] < 0):
            raise ValueError("nonnegative exact initial error required")
        checked.append(guarded(entry["initial_error"]))
    error = guarded(sum(checked, Fraction(0)) / len(checked))
    lower = guarded(exact_gap - 2 * error)
    return dict(exact_mean_error=error, binary64_utility_mean_gap_lower=lower,
        strictly_positive=lower > 0, numpy_mean_reduction_certified=False,
        numeric_profile_authenticated=False, original_gap_binding_authenticated=False)


def check_scalar_profile():
    """Necessary local controls; outer proof still needs the original profile."""
    if (sys.float_info.radix, sys.float_info.mant_dig, sys.float_info.max_exp) != (2, 53, 1024):
        raise ValueError("binary64 scalar profile required")
    tiny = float.fromhex("0x0.0000000000001p-1022")
    half, one, ulp_half = 0.5, 1.0, float.fromhex("0x1p-53")
    if tiny + tiny != float.fromhex("0x0.0000000000002p-1022") or tiny * half != 0.0:
        raise ValueError("gradual subnormal round-to-nearest control failed")
    if one + ulp_half != one:
        raise ValueError("ties-to-even scalar control failed")
    return dict(necessary_scalar_controls_pass=True,
        rounding_mode_and_contraction_authenticated=False)
