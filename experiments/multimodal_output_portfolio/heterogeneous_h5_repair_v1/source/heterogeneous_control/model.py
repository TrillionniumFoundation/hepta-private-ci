"""Full twenty-coordinate objective and explicit one-hot late reduction."""
from fractions import Fraction
import math
import time
from scalar_control import h_slope, implicit_root, target_threshold


def output(s, alpha):
    denominator = -math.expm1(-alpha)
    return -math.expm1(-alpha*s) / denominator, (alpha/denominator)*math.exp(-alpha*s)


def marginal(s, alpha):
    value, derivative = output(s, alpha)
    return 2*(1-value)*derivative


def feasibility(q):
    if len(q) != 5 or any(len(row) != 4 for row in q):
        raise ValueError("five rows of four coordinates required")
    if any(isinstance(v, bool) or not isinstance(v, (int, float))
           or not math.isfinite(v) for row in q for v in row):
        raise ValueError("finite numeric policy required")
    early = math.fsum(q[0])
    slack = [math.fsum([1.0]+[-v for v in q[0]]+[-v for v in row]) for row in q[1:]]
    minimum = min(v for row in q for v in row)
    return {"early_sum": early, "carry": 1-early, "late_slacks": slack,
            "minimum_coordinate": minimum, "observed_feasible": minimum >= 0 and min(slack) >= 0}


def exact_feasibility(q):
    early = sum((Fraction(v) for v in q[0]), Fraction())
    slacks = [1-early-sum((Fraction(v) for v in row), Fraction()) for row in q[1:]]
    return {"dyadic_feasible": min(v for row in q for v in row) >= 0 and min(slacks) >= 0,
            "early_sum_exact": str(early), "carry_slacks_exact": list(map(str, slacks))}


def support_full(gradient):
    return max(max(gradient[0]), math.fsum(max(0.0, *row) for row in gradient[1:]))


class Work:
    def __init__(self, maximum, deadline=None):
        self.maximum = maximum
        self.deadline = deadline
        self.state = {"evaluation_attempts": 0, "evaluation_completions": 0,
                      "implicit_root_calls": 0, "implicit_iterations": 0,
                      "maximum_observed_root_residual": 0.0, "current_query": None}

    def begin(self, q):
        if self.deadline is not None and time.monotonic() >= self.deadline:
            raise TimeoutError("original absolute scientific deadline")
        if self.state["evaluation_attempts"] >= self.maximum:
            raise RuntimeError("EvaluationLimit")
        self.state["evaluation_attempts"] += 1
        self.state["current_query"] = [list(row) for row in q]


def thresholds(profile):
    return [target_threshold(a, d) for a, d in zip(profile.alpha, profile.price)]


def full(profile, q, work, root_tolerance=4e-14, check_feasible=True):
    work.begin(q)
    try:
        feasible = feasibility(q)
        if check_feasible and not feasible["observed_feasible"]:
            raise ValueError("infeasible complete policy")
        first = [output(v, a) for v, a in zip(q[0], profile.alpha)]
        deadline, late, rhs, roots, terminal_derivatives = [], [], [], [], []
        for j in range(4):
            deadline.append(-math.fsum((first[i][0]-(i == j))**2 for i in range(4)))
            last = [output(q[0][i]+q[j+1][i], profile.alpha[i]) for i in range(4)]
            net = -math.fsum((last[i][0]-(i == j))**2 for i in range(4))
            net -= math.fsum(profile.price[i]*q[j+1][i] for i in range(4))
            root = implicit_root(net, profile, work.state, root_tolerance)
            rhs.append(net)
            late.append(root[0])
            roots.append(root)
            terminal_derivatives.append([2*last[i][1]*((i == j)-last[i][0]) for i in range(4)])
        z, p = deadline+late, profile.probability
        mean = math.fsum(p[e]*z[e] for e in range(8))
        variance = math.fsum(p[e]*(z[e]-mean)**2 for e in range(8))
        norm = math.sqrt(variance/profile.dt)
        scale = math.hypot(1, norm)
        root_rhs = mean-profile.dt*profile.risk_weight*(norm*(norm/(scale+1)))
        root_rhs -= math.fsum(profile.price[i]*q[0][i] for i in range(4))
        outer = implicit_root(root_rhs, profile, work.state, root_tolerance)
        slope = h_slope(outer[0], profile)
        weights = [p[e]*(1-profile.risk_weight*(z[e]-mean)/scale)/slope for e in range(8)]
        factors = [weights[j+4]/h_slope(late[j], profile) for j in range(4)]
        gx = [math.fsum(weights[j]*2*first[i][1]*((i == j)-first[i][0])
                        + factors[j]*terminal_derivatives[j][i] for j in range(4))
              - profile.price[i]/slope for i in range(4)]
        gy = [[factors[j]*(terminal_derivatives[j][i]-profile.price[i])
               for i in range(4)] for j in range(4)]
        gradient = [gx]+gy
        gap = support_full(gradient)-math.fsum(gradient[j][i]*q[j][i]
                                             for j in range(5) for i in range(4))
        if (not all(math.isfinite(v) for row in gradient for v in row)
                or not math.isfinite(gap) or min(weights) <= 0):
            raise ArithmeticError("nonfinite or nonmonotone full objective")
        answer = {"value": outer[0], "policy": q, "gradient": gradient, "gamma_full": gap,
                  "feasibility": feasible, "deadline": deadline, "late_rhs": rhs, "late": late,
                  "late_roots": roots, "outer_root": outer, "root_rhs": root_rhs,
                  "weights": weights, "late_factors": factors, "outer_slope": slope,
                  "mean": mean, "variance": variance, "complete_risk_norm": norm}
        work.state["evaluation_completions"] += 1
        work.state["current_query"] = None
        return answer
    except BaseException as error:
        error.diagnostics = {"work": dict(work.state), "cause": getattr(error, "diagnostics", None)}
        raise


def reduced(profile, x, frozen_thresholds, work, root_tolerance=4e-14):
    if len(x) != 4 or min(x) < 0 or math.fsum(x) > 1:
        raise ValueError("early simplex required")
    if len(frozen_thresholds) != 4:
        raise ValueError("four profile-bound thresholds required")
    for i, item in enumerate(frozen_thresholds):
        if item["alpha"] != profile.alpha[i] or item["price"] != profile.price[i]:
            raise ValueError("threshold profile binding mismatch")
    exact_reserve = 1-sum((Fraction(v) for v in x), Fraction())
    if exact_reserve < 0:
        raise ValueError("early dyadic sum exceeds one")
    reserve = float(exact_reserve)
    original_reserve = reserve
    if Fraction(reserve) > exact_reserve:
        reserve = math.nextafter(reserve, 0.0)
    amounts, activity, net_marginals, kkt = [], [], [], []
    for j in range(4):
        free = frozen_thresholds[j]["share"]-x[j]
        amount = min(reserve, max(0.0, free))
        branch = "N" if free <= 0 else ("C" if free >= reserve else "I")
        difference = marginal(x[j]+amount, profile.alpha[j])-profile.price[j]
        upper, lower = max(0.0, difference), max(0.0, -difference)
        amounts.append(amount)
        activity.append(branch)
        net_marginals.append(difference)
        kkt.append({"net_marginal": difference, "upper_multiplier": upper,
                    "lower_multiplier": lower, "upper_product": upper*(reserve-amount),
                    "lower_product": lower*amount})
    q = [list(x)]+[[amounts[j] if i == j else 0.0 for i in range(4)] for j in range(4)]
    row = full(profile, q, work, root_tolerance)
    # Differentiate this floating threshold branch. Keep the interior residual;
    # do not silently pretend an approximate threshold has exact stationarity.
    corrections = [math.fsum(row["late_factors"][j]*net_marginals[j]
                              for j in range(4)
                              if activity[j] == "C" or (activity[j] == "I" and i == j))
                   for i in range(4)]
    derivative = [row["gradient"][0][i]-corrections[i] for i in range(4)]
    simplex_gap = max(0.0, *derivative)-math.fsum(derivative[i]*x[i] for i in range(4))
    weighted_lambda = math.fsum(max(0.0, row["gradient"][j+1][j]) for j in range(4))
    return {**row, "early": list(x), "reserve": reserve, "activity": activity,
            "late_amounts": amounts, "late_kkt": kkt, "reduced_gradient": derivative,
            "gamma_simplex": simplex_gap, "gamma_difference": row["gamma_full"]-simplex_gap,
            "weighted_lambda": weighted_lambda, "carry_round_down": original_reserve-reserve,
            "derivative_scope": "observed branch derivative; relative feasible limit at carry zero"}
