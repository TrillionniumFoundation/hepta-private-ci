"""Independent finite-product, 100-digit coupled-cell reference.

No control candidate, conditional-mixture evaluator, or R19 module is imported.
Physical and cost derivatives are numerical mpmath.diff derivatives of the
complete product partition function. This module has not executed qualification.
"""
from fractions import Fraction
from itertools import product
import math
import mpmath as mp


DIGITS = 100
MAX_CELLS = 4
MAX_EVENTS = 8
MAX_GRID = 4096
MAX_COUNT = 64
MAX_SPAN = 512
MAX_KERNEL_CALLS = 1_000_000
MAX_GRID_VISITS = 1_000_000


def exact_fraction(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(name + " must be a finite binary64 input")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(name + " must be finite")
    return Fraction(value)


def exact_input(value, name):
    ratio = exact_fraction(value, name)
    return mp.mpf(ratio.numerator) / ratio.denominator


def decimal(value):
    if not mp.isfinite(value):
        raise ArithmeticError("nonfinite independent reference output")
    return mp.nstr(value, n=DIGITS, strip_zeros=False)


def replaced(values, index, value):
    result = list(values)
    result[index] = value
    return result


class JointReference:
    def __init__(self, case):
        self.time = exact_input(case["time"], "time")
        self.lam = exact_input(case["temperature"], "temperature")
        self.g = exact_input(case["terminal_cost"], "terminal_cost")
        if self.time < 0 or self.lam <= 0:
            raise ValueError("nonnegative time and positive temperature required")
        source = case["cells"]
        if not isinstance(source, list) or not 1 <= len(source) <= MAX_CELLS:
            raise ValueError("cell count outside reference budget")
        self.cells, self.coordinates, self.bounds, self.prior_counts = [], [], [], []
        time_fraction = exact_fraction(case["time"], "time")
        for item in source:
            cell = {key: exact_input(item[key], key) for key in
                    ("beta", "diffusion", "reset", "refractory", "coordinate")}
            kind, count = item["kind"], item["count"]
            if type(count) is not int or not 0 <= count <= MAX_COUNT:
                raise ValueError("prior count outside reference budget")
            D, a, h, coordinate = (cell[key] for key in
                                  ("diffusion", "reset", "refractory", "coordinate"))
            if min(D, a, h) <= 0:
                raise ValueError("positive diffusion, reset and refractory required")
            h_fraction = exact_fraction(item["refractory"], "refractory")
            if kind == "active" and coordinate > 0:
                duration = time_fraction
            elif kind == "refractory" and 0 <= coordinate < h:
                duration = time_fraction - h_fraction + exact_fraction(item["coordinate"], "coordinate")
            else:
                raise ValueError("invalid physical initial state")
            bound = 0 if duration <= 0 else 1 + duration // h_fraction
            if bound > MAX_EVENTS:
                raise ValueError("complete event bound exceeds reference budget")
            cell["kind"] = kind
            self.cells.append(cell)
            self.coordinates.append(coordinate)
            self.bounds.append(int(bound))
            self.prior_counts.append(count)
        size = math.prod(bound + 1 for bound in self.bounds)
        if size > MAX_GRID:
            raise ValueError("complete joint grid exceeds reference budget")
        if len(case["hit_costs"]) != len(self.cells):
            raise ValueError("one hit cost per cell required")
        self.fees = [exact_input(value, "hit_cost") for value in case["hit_costs"]]
        self.parameter_order = ["kappa:" + str(i) for i in range(len(self.cells))]
        self.pairs = []
        previous = (-1, -1)
        for pair in case["pair_costs"]:
            if not isinstance(pair, list) or len(pair) != 3:
                raise ValueError("pair must be [i,j,J]")
            i, j, fee = pair
            if type(i) is not int or type(j) is not int or not 0 <= i < j < len(self.cells):
                raise ValueError("pair indices must obey 0 <= i < j < cell count")
            if (i, j) <= previous:
                raise ValueError("pair indices must be lexicographic and unique")
            previous = (i, j)
            self.pairs.append((i, j))
            self.fees.append(exact_input(fee, "pair_cost"))
            self.parameter_order.append("J:" + str(i) + ":" + str(j))
        self.grid = list(product(*(range(bound + 1) for bound in self.bounds)))
        self.features = [list(m) + [self.prior_counts[i] * m[j]
            + self.prior_counts[j] * m[i] + m[i] * m[j] for i, j in self.pairs]
            for m in self.grid]
        self.counters = dict(cdf_calls=0, survival_calls=0, probability_calls=0,
            partition_calls=0, value_calls=0, mp_diff_calls=0, grid_visits=0)

    def passage(self, cell, distance, duration, survival=False):
        self.counters["survival_calls" if survival else "cdf_calls"] += 1
        if self.counters["cdf_calls"] + self.counters["survival_calls"] > MAX_KERNEL_CALLS:
            raise ValueError("kernel budget exceeded; no truncated reference")
        if duration <= 0:
            return mp.mpf(1 if survival else 0)
        beta, D = cell["beta"], cell["diffusion"]
        sigma = mp.sqrt(2 * D * duration)
        z, w = (beta * duration - distance) / sigma, (beta * duration + distance) / sigma
        second = mp.exp(beta * distance / D) * mp.erfc(w / mp.sqrt(2)) / 2
        if survival:
            return mp.erfc(z / mp.sqrt(2)) / 2 - second
        return mp.erfc(-z / mp.sqrt(2)) / 2 + second

    def probabilities(self, index, time, coordinate):
        self.counters["probability_calls"] += 1
        cell, bound = self.cells[index], self.bounds[index]
        if bound == 0:
            return [mp.mpf(1)]
        a, h = cell["reset"], cell["refractory"]
        duration = time if cell["kind"] == "active" else time - h + coordinate
        x = coordinate if cell["kind"] == "active" else a
        tails = [mp.mpf(1)] + [self.passage(cell, x + (n - 1) * a,
            duration - (n - 1) * h) for n in range(1, bound + 1)] + [mp.mpf(0)]
        probabilities = [self.passage(cell, x, duration, survival=True)]
        probabilities += [tails[n] - tails[n + 1] for n in range(1, bound + 1)]
        for n, probability in enumerate(probabilities):
            supported = n == 0 or duration > (n - 1) * h
            if not mp.isfinite(probability) or (supported and probability <= 0) or (not supported and probability != 0):
                raise ArithmeticError("count probability violates its exact support")
        if abs(mp.fsum(probabilities) - 1) > 512 * mp.eps:
            raise ArithmeticError("independent count normalization unresolved")
        return probabilities

    def table(self, time=None, coordinates=None, fees=None):
        self.counters["partition_calls"] += 1
        self.counters["grid_visits"] += len(self.grid)
        if self.counters["grid_visits"] > MAX_GRID_VISITS:
            raise ValueError("grid-visit budget exceeded; no truncated reference")
        time = self.time if time is None else time
        coordinates = self.coordinates if coordinates is None else coordinates
        fees = self.fees if fees is None else fees
        costs = [mp.fsum(fee * feature for fee, feature in zip(fees, row)) for row in self.features]
        if (max(costs) - min(costs)) / self.lam > MAX_SPAN:
            raise ValueError("complete log-weight span exceeds reference budget")
        marginal = [self.probabilities(i, time, coordinate) for i, coordinate in enumerate(coordinates)]
        passive = [mp.fprod(marginal[i][n] for i, n in enumerate(m)) for m in self.grid]
        weights = [p * mp.exp(-cost / self.lam) for p, cost in zip(passive, costs)]
        psi = mp.fsum(weights)
        if psi <= 0 or not mp.isfinite(psi):
            raise ArithmeticError("invalid positive joint desirability")
        optimal = [weight / psi for weight in weights]
        if any(p > 0 and q <= 0 for p, q in zip(passive, optimal)):
            raise ArithmeticError("positive joint support was lost")
        return passive, optimal, costs, psi

    def psi_at(self, time=None, coordinates=None, fees=None):
        return self.table(time, coordinates, fees)[3]

    def value_at(self, time=None, coordinates=None, fees=None):
        self.counters["value_calls"] += 1
        return self.g - self.lam * mp.log(self.psi_at(time, coordinates, fees))

    def diff(self, function, point, number=1):
        self.counters["mp_diff_calls"] += 1
        return mp.diff(function, point, number)


def run_reference(case):
    with mp.workdps(DIGITS):
        law = JointReference(case)
        passive, optimal, costs, psi = law.table()
        log_psi = mp.log(psi)
        value = law.g - law.lam * log_psi
        baseline = law.g + mp.fsum(p * cost for p, cost in zip(passive, costs))
        kl = mp.fsum(q * mp.log(q / p) for p, q in zip(passive, optimal) if p > 0)
        reverse_kl = mp.fsum(p * mp.log(p / q) for p, q in zip(passive, optimal) if p > 0)
        energy = law.lam * kl
        objective = law.g + mp.fsum(q * cost for q, cost in zip(optimal, costs)) + energy
        passive_means = [mp.fsum(p * m[i] for p, m in zip(passive, law.grid)) for i in range(len(law.cells))]
        means = [mp.fsum(q * m[i] for q, m in zip(optimal, law.grid)) for i in range(len(law.cells))]
        covariance = [[mp.fsum(q * (m[i] - means[i]) * (m[j] - means[j])
            for q, m in zip(optimal, law.grid)) for j in range(len(law.cells))] for i in range(len(law.cells))]
        psi_T = law.diff(lambda t: law.psi_at(time=t), law.time)
        V_T = law.diff(lambda t: law.value_at(time=t), law.time)
        linear, hjb = psi_T, V_T
        cell_outputs = []
        for i, cell in enumerate(law.cells):
            coordinate = law.coordinates[i]
            psi_function = lambda s: law.psi_at(coordinates=replaced(law.coordinates, i, s))
            value_function = lambda s: law.value_at(coordinates=replaced(law.coordinates, i, s))
            first_psi = law.diff(psi_function, coordinate)
            first_value = law.diff(value_function, coordinate)
            output = dict(kind=cell["kind"], prior_count=law.prior_counts[i],
                psi_x=None, psi_xx=None, psi_z=None, V_x=None, V_xx=None, V_z=None)
            if cell["kind"] == "active":
                second_psi = law.diff(psi_function, coordinate, 2)
                second_value = law.diff(value_function, coordinate, 2)
                u = -2 * cell["diffusion"] * first_value / law.lam
                Z = mp.sqrt(2 * cell["diffusion"]) * first_value
                linear += cell["beta"] * first_psi - cell["diffusion"] * second_psi
                hjb += cell["beta"] * first_value - cell["diffusion"] * second_value
                hjb += cell["diffusion"] * first_value ** 2 / law.lam
                output.update(psi_x=decimal(first_psi), psi_xx=decimal(second_psi),
                              V_x=decimal(first_value), V_xx=decimal(second_value))
            else:
                u, Z = mp.mpf(0), mp.mpf(0)
                linear -= first_psi
                hjb -= first_value
                output.update(psi_z=decimal(first_psi), V_z=decimal(first_value))
            output.update(u_star=decimal(u), Z=decimal(Z))
            cell_outputs.append(output)
        gradient, hessian = [], []
        for i, fee in enumerate(law.fees):
            function = lambda x: law.value_at(fees=replaced(law.fees, i, x))
            gradient.append(law.diff(function, fee))
            row = []
            for j, other in enumerate(law.fees):
                if i == j:
                    item = law.diff(function, fee, 2)
                else:
                    item = law.diff(lambda x: law.diff(lambda y: law.value_at(
                        fees=replaced(replaced(law.fees, i, x), j, y)), other), fee)
                row.append(item)
            hessian.append(row)
        result = dict(id=case["id"], method="mpmath_100_digit_direct_joint_mp_diff",
            precision_digits=DIGITS, complete_event_bounds=list(law.bounds),
            joint=[dict(counts=list(m), passive=decimal(p), optimal=decimal(q), cost=decimal(cost))
                   for m, p, q, cost in zip(law.grid, passive, optimal, costs)],
            passive_means=[decimal(x) for x in passive_means], optimal_means=[decimal(x) for x in means],
            optimal_covariance=[[decimal(x) for x in row] for row in covariance], cells=cell_outputs,
            cost_parameter_order=list(law.parameter_order), cost_gradient=[decimal(x) for x in gradient],
            cost_hessian=[[decimal(x) for x in row] for row in hessian])
        values = dict(psi=psi, log_psi=log_psi, value=value, baseline=baseline, kl=kl,
            energy_cost=energy, objective=objective, passive_regret=law.lam * reverse_kl,
            psi_T=psi_T, V_T=V_T, linear_residual=linear, hjb_residual=hjb)
        result.update({key: decimal(item) for key, item in values.items()})
        result["counters"] = dict(law.counters)
        return result
