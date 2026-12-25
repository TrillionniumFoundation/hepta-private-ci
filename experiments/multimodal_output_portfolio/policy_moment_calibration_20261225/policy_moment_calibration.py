"""Independent finite-policy risk evaluation, with explicit statistical scope.

The outputs are numerical evaluations of real-arithmetic confidence formulas.
They are not outward-rounded machine intervals or evidence of iid sampling.
No critic prediction, target-law fit, or per-context calibration is inferred.
"""
from dataclasses import dataclass
import math


KINDS = ("joint_net_return", "exact_conditional_recursive_value")
METHODS = ("hoeffding", "empirical_bernstein")


@dataclass(frozen=True)
class FrozenProtocol:
    candidate_ids: tuple
    baseline_id: str
    eta: float
    lower: float
    upper: float
    alpha: float
    sample_sizes: tuple
    method: str = "empirical_bernstein"
    score_kind: str = "joint_net_return"

    def __post_init__(self):
        candidates, sizes = tuple(self.candidate_ids), tuple(self.sample_sizes)
        if (not candidates or any(not isinstance(x, str) or not x for x in candidates)
                or len(set(candidates)) != len(candidates)
                or self.baseline_id not in candidates
                or not sizes or any(type(n) is not int or n < 2 for n in sizes)
                or tuple(sorted(set(sizes))) != sizes
                or self.method not in METHODS or self.score_kind not in KINDS
                or not all(math.isfinite(x) for x in
                           (self.eta, self.lower, self.upper, self.alpha))
                or self.eta <= 0 or self.lower >= self.upper
                or not 0 < self.alpha < 1):
            raise ValueError("finite frozen candidates, bounds, risk, and inspection plan required")
        span = self.eta * (self.upper - self.lower)
        if not math.isfinite(span) or not 0 < span <= 700 or math.exp(-span) == 1.0:
            raise ValueError("risk span must yield a distinct positive exponential floor")
        object.__setattr__(self, "candidate_ids", candidates)
        object.__setattr__(self, "sample_sizes", sizes)

    @property
    def floor(self):
        return math.exp(-self.eta * (self.upper - self.lower))

    @property
    def width(self):
        ideal_width = -math.expm1(-self.eta * (self.upper - self.lower))
        # The admitted numerical interval [floor, 1] may be wider than expm1's
        # stable ideal-width estimate near zero. Never use a shorter data range.
        return max(ideal_width, 1.0 - self.floor)

    @property
    def baseline_index(self):
        return self.candidate_ids.index(self.baseline_id)


def normalized_moment(protocol, score):
    """Transform a complete net return or an exact conditional recursive value.

    The caller must use the score kind frozen in the protocol. One terminal
    return is not an unbiased observation of a non-entropic recursive value.
    Bounds are population assumptions; observed minima/maxima cannot replace them.
    """
    score = float(score)
    if not math.isfinite(score) or not protocol.lower <= score <= protocol.upper:
        raise ValueError("score outside the declared population bounds")
    result = math.exp(-protocol.eta * (score - protocol.lower))
    if not protocol.floor <= result <= 1.0:
        raise ArithmeticError("normalized exponential moment outside representable range")
    return result


def net_return(gross_joint_reward, actual_utility_cost):
    """Charge this realized path once before the exponential transformation."""
    gross, cost = float(gross_joint_reward), float(actual_utility_cost)
    if not math.isfinite(gross) or not math.isfinite(cost) or cost < 0:
        raise ValueError("finite joint reward and nonnegative complete path cost required")
    result = gross - cost
    if not math.isfinite(result):
        raise ArithmeticError("nonfinite net return")
    return result


def _radius(n, variance, width, log_inverse_tail, method):
    if method == "hoeffding":
        return width * math.sqrt(log_inverse_tail / (2.0 * n))
    # Maurer--Pontil (COLT 2009), Theorem 4, after affine range scaling.
    logarithm = log_inverse_tail + math.log(2.0)
    return (math.sqrt(2.0 * variance * logarithm / n)
            + 7.0 * width * logarithm / (3.0 * (n - 1)))


def _mean_variance(values):
    n = len(values)
    mean = math.fsum(values) / n
    variance = math.fsum((value - mean) ** 2 for value in values) / (n - 1)
    return mean, variance


def evaluate_moments(protocol, rows):
    """Evaluate one predeclared inspection of complete, paired policy rows.

    Each row is an independent request, with one bounded observation per policy.
    Columns may be dependent. A row may instead contain exact conditional moments
    of the actual policy's joint net return, given that request's independent
    target sample; averaging rewards before exponentiation is invalid.

    This pure function cannot authenticate independence, frozen policies, declared
    population bounds, or inspection history. EvaluationSession prevents common
    duplicate-row/extra-inspection mistakes; it cannot prove these assumptions.
    """
    data = tuple(tuple(float(x) for x in row) for row in rows)
    n, count = len(data), len(protocol.candidate_ids)
    if n not in protocol.sample_sizes:
        raise ValueError("sample count was not in the frozen inspection plan")
    floor, width = protocol.floor, protocol.width
    if any(len(row) != count or any(not math.isfinite(x) or not floor <= x <= 1.0
                                   for x in row) for row in data):
        raise ValueError("complete paired observations in the declared moment range required")
    # Equal allocation across the finite inspection plan, then two event families.
    log_alpha = math.log(protocol.alpha) - math.log(len(protocol.sample_sizes))
    value_log = math.log(4.0 * count) - log_alpha
    baseline = protocol.baseline_index
    estimates, means, intervals = [], [], []
    for column, candidate_id in enumerate(protocol.candidate_ids):
        mean, variance = _mean_variance([row[column] for row in data])
        radius = _radius(n, variance, width, value_log, protocol.method)
        lo, hi = max(floor, mean - radius), min(1.0, mean + radius)
        estimate = protocol.lower - math.log(mean) / protocol.eta
        ce_lower = protocol.lower - math.log(hi) / protocol.eta
        ce_upper = protocol.lower - math.log(lo) / protocol.eta
        means.append(mean)
        intervals.append((lo, hi))
        estimates.append({"candidate_id": candidate_id, "mean_moment": mean,
                          "sample_variance": variance, "moment_interval": [lo, hi],
                          "ce_estimate": estimate, "ce_interval": [ce_lower, ce_upper],
                          "paired_difference_upper": 0.0 if column == baseline else None,
                          "strict_improvement_supported": False})
    supported = []
    if count > 1:
        pair_log = math.log(2.0 * (count - 1)) - log_alpha
        for column in range(count):
            if column == baseline:
                continue
            differences = [row[column] - row[baseline] for row in data]
            mean, variance = _mean_variance(differences)
            radius = _radius(n, variance, 2.0 * width, pair_log, protocol.method)
            upper = min(width, mean + radius)
            estimates[column]["paired_difference_mean"] = mean
            estimates[column]["paired_difference_variance"] = variance
            estimates[column]["paired_difference_upper"] = upper
            if upper < 0.0:
                estimates[column]["strict_improvement_supported"] = True
                supported.append(column)
    # Deterministic ties respect the frozen order. Baseline is a real fallback.
    best_upper = min(range(count), key=lambda k: (intervals[k][1], k))
    selected = min(supported, key=lambda k: (intervals[k][1], k)) if supported else baseline
    # Valid for any data-selected candidate on the simultaneous value event.
    best_possible_moment = min(interval[0] for interval in intervals)
    regret_upper = math.log(intervals[selected][1] / best_possible_moment) / protocol.eta
    result = {
        "profile": "hepta.finite-policy-moment-calibration.v1",
        "score_kind": protocol.score_kind,
        "method": protocol.method,
        "sample_count": n,
        "planned_sample_sizes": list(protocol.sample_sizes),
        "family_failure_probability": protocol.alpha,
        "inspection_failure_probability": protocol.alpha / len(protocol.sample_sizes),
        "baseline_id": protocol.baseline_id,
        "selected_id": protocol.candidate_ids[selected],
        "selection_reason": "paired_population_improvement" if supported else "retain_baseline",
        "minimum_upper_moment_id": protocol.candidate_ids[best_upper],
        "selected_class_regret_upper": max(0.0, regret_upper),
        "candidates": estimates,
        "arithmetic_scope": "real_formula_evaluated_in_binary64_not_outward_rounded",
        "assumptions_checked_by_api": False,
        "pointwise_critic_calibration_claimed": False,
        "population_gain_claimed_without_sampling_assumptions": False,
    }
    return result


def calibrate_frozen_critic(protocol, observations, predictions, failure_probability):
    """Average error of a frozen visible gate over complete fixed-policy candidates.

    This is a separate confidence family: add its failure probability to other
    guarantees when both are used. No pointwise conditional guarantee is claimed.
    Rows are independent contexts with unbiased actual moment observations, and
    predictions must be functions only of their visible contexts fixed before
    calibration. All candidates must be feasible; the menu is fixed across rows.
    Every gate invocation and chosen execution cost is already inside the scores.
    """
    observed = tuple(tuple(float(x) for x in row) for row in observations)
    predicted = tuple(tuple(float(x) for x in row) for row in predictions)
    n, count = len(observed), len(protocol.candidate_ids)
    if (n not in protocol.sample_sizes or len(predicted) != n
            or not math.isfinite(failure_probability) or not 0 < failure_probability < 1
            or any(len(row) != count or any(not math.isfinite(x)
                   or not protocol.floor <= x <= 1.0 for x in row)
                   for row in observed+predicted)):
        raise ValueError("complete fixed-critic rows and a separate failure budget required")
    squared = [math.fsum((predicted[i][a]-observed[i][a])**2
                         for a in range(count)) for i in range(n)]
    mean, variance = _mean_variance(squared)
    width = count*protocol.width**2
    log_tail = math.log(len(protocol.sample_sizes))-math.log(failure_probability)
    radius = _radius(n, variance, width, log_tail, protocol.method)
    residual_upper = min(width, mean+radius)
    moment_regret = min(protocol.width, 2.0*math.sqrt(residual_upper))
    ce_regret = min(protocol.upper-protocol.lower,
                    math.log1p(moment_regret/protocol.floor)/protocol.eta)
    return {"profile": "hepta.fixed-critic-average-error.v1", "sample_count": n,
            "score_kind": protocol.score_kind, "method": protocol.method,
            "separate_family_failure_probability": failure_probability,
            "mean_sum_squared_moment_residual": mean,
            "population_squared_residual_upper": residual_upper,
            "greedy_gate_moment_regret_upper": moment_regret,
            "greedy_gate_ce_regret_upper": ce_regret,
            "comparison_class": "visible-context choice among complete fixed policies",
            "pointwise_critic_calibration_claimed": False,
            "general_multistep_recursive_bound_claimed": False,
            "assumptions_checked_by_api": False,
            "arithmetic_scope": "real_formula_evaluated_in_binary64_not_outward_rounded"}


class EvaluationSession:
    """Append-only rows and predeclared inspections; IDs do not prove iid."""
    def __init__(self, protocol):
        self.protocol = protocol
        self._rows = []
        self._ids = set()
        self._receipts = {}

    def add(self, sample_ids, rows):
        ids = tuple(sample_ids)
        data = tuple(tuple(float(x) for x in row) for row in rows)
        if (not ids or len(ids) != len(data)
                or any(not isinstance(x, str) or not x for x in ids)
                or len(set(ids)) != len(ids) or any(x in self._ids for x in ids)
                or len(self._rows) + len(ids) > self.protocol.sample_sizes[-1]
                or any(len(row) != len(self.protocol.candidate_ids)
                       or any(not math.isfinite(x) or not self.protocol.floor <= x <= 1.0
                              for x in row) for row in data)):
            raise ValueError("new complete independent-request IDs and bounded paired rows required")
        self._rows.extend(data)
        self._ids.update(ids)

    def inspect(self):
        n = len(self._rows)
        if n not in self.protocol.sample_sizes:
            raise ValueError("inspection not allowed at this sample count")
        if n not in self._receipts:
            self._receipts[n] = evaluate_moments(self.protocol, self._rows)
        # A copy prevents callers from mutating a cached inspection.
        import copy
        return copy.deepcopy(self._receipts[n])
