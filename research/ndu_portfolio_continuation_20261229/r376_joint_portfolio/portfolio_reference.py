"""Fixed joint-law output exposures with exact simplex feasibility and value gaps.

This SOURCE_ONLY module does not train a model or optimize nominal probabilities.
It requires separate qualification of the monotone-risk interface and records every
evaluated portfolio. No candidate has been executed by writing this file.
"""
from fractions import Fraction as Q
from simplex_reference import solve

GRID_BITS = 40
RISK_BITS = 112
MAX_UPDATES = 128
GAP_TOLERANCE = Q(1, 1 << 20)


def rational(value):
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError("exact rational input required")
    value = Q(value)
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > 128:
        raise ValueError("input rational budget")
    return value


def wire(value):
    return str(Q(value))


def interval(record):
    lo, hi = map(Q, record["interval"])
    if lo > hi:
        raise ArithmeticError("reversed exact interval")
    return lo, hi


def plus(left, right):
    return left[0] + right[0], left[1] + right[1]


def times_scalar(value, bounds):
    a, b = value * bounds[0], value * bounds[1]
    return min(a, b), max(a, b)


def project_simplex(vector):
    """Euclidean projection using only exact rational comparisons/arithmetic."""
    ordered = sorted(vector, reverse=True)
    subtotal, threshold = Q(0), None
    for count, value in enumerate(ordered, 1):
        subtotal += value
        candidate = (subtotal - 1) / count
        if value > candidate:
            threshold = candidate
    if threshold is None:
        raise ArithmeticError("simplex projection threshold absent")
    result = [max(Q(0), value - threshold) for value in vector]
    if min(result) < 0 or sum(result) != 1:
        raise ArithmeticError("simplex projection lost feasibility")
    return result


def quantize_simplex(vector):
    """Largest remainder rounding preserves the simplex on a fixed dyadic grid."""
    scale = 1 << GRID_BITS
    scaled = [x * scale for x in vector]
    integers = [x.numerator // x.denominator for x in scaled]
    remainder = scale - sum(integers)
    if not 0 <= remainder < len(vector):
        raise ArithmeticError("simplex rounding remainder")
    order = sorted(range(len(vector)), key=lambda j: (-(scaled[j] - integers[j]), j))
    for j in order[:remainder]:
        integers[j] += 1
    rounded = [Q(x, scale) for x in integers]
    if min(rounded) < 0 or sum(rounded) != 1 or max(abs(x-y) for x, y in zip(rounded, vector)) > Q(1, scale):
        raise ArithmeticError("exact feasible rounding failed")
    return rounded


class Portfolio:
    def __init__(self, case):
        required = {"id", "p", "quality", "random_cost", "beta", "delta", "kappa", "initial", "provenance", "expect"}
        if set(case) != required or case["provenance"] != "synthetic_joint_given_explicitly":
            raise ValueError("complete explicit joint-law case required")
        self.case = case
        self.p = list(map(rational, case["p"]))
        self.x = [list(map(rational, row)) for row in case["quality"]]
        self.cost = list(map(rational, case["random_cost"]))
        self.beta, self.delta, self.kappa = map(rational, (case["beta"], case["delta"], case["kappa"]))
        self.initial = list(map(rational, case["initial"]))
        self.n, self.m = len(self.p), len(self.initial)
        if not 1 <= self.n <= 16 or not 2 <= self.m <= 4 or len(self.x) != self.n or len(self.cost) != self.n:
            raise ValueError("bounded scenario/portfolio dimensions")
        if any(len(row) != self.m for row in self.x) or min(self.p) <= 0 or sum(self.p) != 1:
            raise ValueError("positive fixed nominal law and rectangular payoffs")
        if min(self.cost) < 0 or any(not -16 <= value <= 0 for row in self.x for value in row):
            raise ValueError("fixed negative quality/nonnegative cost bounds")
        if not 0 <= self.beta <= 4 or not Q(1,16) <= self.delta <= 4 or not Q(1,16) <= self.kappa <= 4:
            raise ValueError("fixed risk and strongly convex fee profile")
        if min(self.initial) < 0 or sum(self.initial) != 1:
            raise ValueError("initial portfolio infeasible")
        self.mean_x = [sum(self.p[i]*self.x[i][j] for i in range(self.n)) for j in range(self.m)]
        trace = sum(self.p[i]*(self.x[i][j]-self.mean_x[j])**2 for i in range(self.n) for j in range(self.m))
        self.lipschitz = self.beta*trace + self.kappa
        self.evaluations = []
        self.moves = []

    def evaluate(self, alpha):
        if len(alpha) != self.m or min(alpha) < 0 or sum(alpha) != 1:
            raise ArithmeticError("attempt to evaluate infeasible portfolio")
        y = [sum(self.x[i][j]*alpha[j] for j in range(self.m))-self.cost[i] for i in range(self.n)]
        record = {"index": len(self.evaluations), "alpha": list(map(wire, alpha)), "y": list(map(wire, y)),
                  "status": "STARTED", "risk": None}
        self.evaluations.append(record)
        risk = solve(self.p, y, self.beta, self.delta, RISK_BITS)
        record["risk"] = risk
        q = [interval(row) for row in risk["q"]]
        penalty = self.kappa * sum(a*a for a in alpha) / 2
        lo, hi = interval(risk["value"])
        value = (lo-penalty, hi-penalty)
        gradient = []
        for j in range(self.m):
            bounds = (Q(0), Q(0))
            for i in range(self.n):
                bounds = plus(bounds, times_scalar(self.x[i][j], q[i]))
            gradient.append((bounds[0]-self.kappa*alpha[j], bounds[1]-self.kappa*alpha[j]))
        gap = max(g[1] for g in gradient) - sum(a*g[0] for a, g in zip(alpha, gradient))
        if gap < 0:
            raise ArithmeticError("negative claimed upper value gap")
        record.update({"status": "COMPLETE", "quadratic_fee": wire(penalty),
                       "value_interval": list(map(wire, value)),
                       "gradient_intervals": [list(map(wire, g)) for g in gradient],
                       "global_value_gap_upper": wire(gap),
                       "optimal_alpha_distance_squared_upper": wire(2*gap/self.kappa)})
        return {"index": record["index"], "alpha": alpha, "value": value, "gradient": gradient, "gap": gap}

    def run(self):
        current = self.evaluate(self.initial)
        status = "UPDATE_BUDGET_REACHED"
        for step in range(MAX_UPDATES + 1):
            if current["gap"] <= GAP_TOLERANCE:
                status = "GLOBAL_GAP_REACHED"
                break
            if step == MAX_UPDATES:
                break
            approximate = [(g[0]+g[1])/2 for g in current["gradient"]]
            before_projection = [a+g/self.lipschitz for a, g in zip(current["alpha"], approximate)]
            projected = project_simplex(before_projection)
            proposed = quantize_simplex(projected)
            move = {"step": step, "from_evaluation": current["index"], "to_evaluation": None,
                    "gradient_midpoints": list(map(wire, approximate)),
                    "unprojected": list(map(wire, before_projection)),
                    "projected": list(map(wire, projected)), "proposed": list(map(wire, proposed)),
                    "accepted": False, "status": "PROPOSED"}
            self.moves.append(move)
            if proposed == current["alpha"]:
                move["status"] = "GRID_STALL_UNRESOLVED"
                status = "GRID_STALL_UNRESOLVED"
                break
            candidate = self.evaluate(proposed)
            move["to_evaluation"] = candidate["index"]
            gain = candidate["value"][0]-current["value"][1]
            move["strict_value_gain_lower"] = wire(gain)
            if gain <= 0:
                move["status"] = "VALUE_IMPROVEMENT_UNRESOLVED"
                status = "VALUE_IMPROVEMENT_UNRESOLVED"
                break
            move["accepted"] = True
            move["status"] = "ACCEPTED_STRICT_VALUE_GAIN"
            current = candidate
        return {"id": self.case["id"], "status": status, "problem": self.case,
                "initial_evaluation": 0, "final_evaluation": current["index"],
                "lipschitz_upper": wire(self.lipschitz), "gap_tolerance": wire(GAP_TOLERANCE),
                "grid_bits": GRID_BITS, "risk_bits": RISK_BITS, "maximum_updates": MAX_UPDATES,
                "evaluations": self.evaluations, "moves": self.moves,
                "accepted_updates": sum(m["accepted"] for m in self.moves),
                "nominal_law_changed": False, "whole_neural_network_optimized": False,
                "physical_cost_completeness_claim": False, "global_value_gap_reached": current["gap"] <= GAP_TOLERANCE,
                "completed_risk_calls": sum(e["status"] == "COMPLETE" for e in self.evaluations),
                "returned_isqrt_calls": sum(e["risk"]["isqrt_calls"] for e in self.evaluations if e["risk"] is not None)}
