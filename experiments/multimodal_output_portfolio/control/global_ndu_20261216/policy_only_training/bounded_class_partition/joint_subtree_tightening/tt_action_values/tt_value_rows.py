"""Full-count q rows and host selector references; no new CDF or sampling."""
from fractions import Fraction
import math
import time

from strict_intervals import scalar, from_bounds, exp, ln
from partition_rows import B, ETA, packed, payoff_weights, positive_row, sigmoid
from tighten_ttt_pairs import bound, meet, need
from rational_odds_oracle import exact_corner_oracle

H, DELTA = Fraction(7, 1000), Fraction(1, 65535)
TAIL_COUNT = Fraction(1, 5 * (1 << 50))
MASK, ROLES = 23, ("plus_target", "plus_wrong")


def quantized(value):
    # Exact domain intersection BEFORE floor: rounded Decimal(1/3) is not 1/3.
    lower = max(Fraction(1, 3), Fraction(value.lo))
    upper = min(Fraction(1), Fraction(value.hi))
    need(lower <= upper, "empty proved q-domain intersection")
    a, b = lower / DELTA, upper / DELTA
    lo, hi = a.numerator // a.denominator, -((-b.numerator) // b.denominator)
    need(21845 <= lo <= hi <= 65535, "outward q u16 domain")
    return lower, upper, lo, hi


def selector_tuple(result):
    need(result["valid"] and result["vertices"] == 16, "four-action corner reference")
    return [str(result[key]) for key in ("numerator", "denominator", "high_mask", "packed")]


class Values:
    def __init__(self, deadline):
        need(type(deadline) is float and math.isfinite(deadline), "finite local deadline")
        self.deadline = deadline
        self.physical_rows = self.tail_images = self.cached_cdf_reads = 0
        self.lp_calls = self.selector_requests = self.states = 0
        self.check()
        self.weights = {key: [scalar(1)] + value for key, value in payoff_weights().items()}
        a = sigmoid(scalar(-2))
        advantage = (1 - 2 * a) / 4
        self.limit = {ROLES[0]: exp(-scalar(ETA) * advantage),
                      ROLES[1]: exp(scalar(ETA) * advantage)}
        q0 = 1 - ((1 - a) * (1 - a) + 3 * a * a) / 4
        self.C = exp(-scalar(ETA) * q0)
        self.slack3, self.slack1 = exp(-3 * scalar(H)), exp(-scalar(H))

    def check(self):
        if time.monotonic() > self.deadline:
            raise TimeoutError("fixed action-value deadline")

    def full_count(self, row, roles):
        self.check()
        need(self.physical_rows < 160 and roles and set(roles) <= set(ROLES), "row/role scope")
        self.physical_rows += 1
        cache = {}
        for family, offset, argument, value in row["cdf"]:
            key = family, Fraction(offset)
            need(key not in cache, "duplicate cached CDF coordinate")
            cache[key] = value
        gap, m, q = (bound(row[key]) for key in ("gap", "m", "q"))
        need(0 < gap.lo <= gap.hi <= 29 and q.lo > 0, "admitted row input domain")
        image = exp(2 * m * (gap + 7 * B) / q)
        tail_raw = bound(cache[("D", -7 * B)]) + image * (1 - bound(cache[("C", 7 * B)]))
        self.tail_images += 1
        self.cached_cdf_reads += 2
        tail = meet(tail_raw, from_bounds(0, TAIL_COUNT))
        probabilities = [bound(x) for x in row["count_probabilities"]]
        need(len(probabilities) == 8, "original count coordinates 0..7")
        probabilities.append(tail)
        answers, audits = {}, {}
        for role in roles:
            self.check()
            need(self.lp_calls < 168, "fixed nine-probability LP count")
            terminal = self.weights[role]
            if role == ROLES[0]:
                tail_weight = from_bounds(self.limit[role].lo, terminal[7].hi)
                global_range = from_bounds(self.limit[role].lo, 1)
            else:
                tail_weight = from_bounds(terminal[7].lo, self.limit[role].hi)
                global_range = from_bounds(1, self.limit[role].hi)
            joint = positive_row(probabilities, terminal + [tail_weight], scalar(1))
            self.lp_calls += 1
            old = (bound(row["weighted_marginals"]["zero"])
                   + bound(row["weighted_marginals"][role]) + tail * tail_weight)
            value = meet(joint, old, global_range)
            answers[role] = value
            audits[role] = {"tail_weight": packed(tail_weight), "joint": packed(joint),
                            "old_retained_plus_tail": packed(old), "full_M": packed(value)}
        return answers, {"gap": row["gap"], "tail_image": packed(image),
                         "tail_before_analytic_intersection": packed(tail_raw),
                         "probability_boxes_0_to_7_then_tail": [packed(v) for v in probabilities],
                         "mass": "1", "roles": audits}

    def selection(self, catalog, references):
        self.check()
        need(len(references) == 4, "same-state T/A/I/STOP reference order")
        t, a, i, stop = references
        positions = (t, a, i, None, stop)
        lower = tuple(65535 if j is None else int(catalog[j]["lower_word"]) for j in positions)
        upper = tuple(65535 if j is None else int(catalog[j]["upper_word"]) for j in positions)
        optimistic = exact_corner_oracle(lower, MASK, 20086)
        feasible = exact_corner_oracle(upper, MASK, 20085)
        self.selector_requests += 2
        low = DELTA * Fraction(optimistic["numerator"], optimistic["denominator"])
        high = DELTA * Fraction(feasible["numerator"], feasible["denominator"])
        need(Fraction(1, 3) <= low <= high <= 1, "normalized selector value enclosure")
        tau = ln(scalar(high / low)) / scalar(ETA)
        tau = meet(tau, from_bounds(0, max(Fraction(0), Fraction(tau.hi))))
        self.states += 1
        return selector_tuple(optimistic), selector_tuple(feasible), tau, low, high
