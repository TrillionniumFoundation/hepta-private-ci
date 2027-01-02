"""Exact finite-history-tree control for the declared terminal NDU objective.

The input must contain all admissible history actions and net terminal payoffs.
A complete result bounds the declared finite problem, not a neural parameter
family, a statistical model, or an expected-budget constrained problem.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from math import isqrt

MAX_NODES = 32
MAX_ACTIONS = 4
MAX_EDGES = 96
MAX_GRID_POINTS = 256
MAX_BITS = 256
MAX_OPERATIONS = 250000


@dataclass(frozen=True)
class Terminal:
    payoff: F


@dataclass(frozen=True)
class Action:
    name: str
    transitions: tuple


@dataclass(frozen=True)
class Branch:
    actions: tuple


@dataclass(frozen=True)
class Problem:
    nodes: tuple
    beta: F
    delta: F
    lower: F
    upper: F
    lambda_upper: F
    policy_scope: str = "all_pathwise_history"
    payoff_scope: str = "declared_net_terminal"


class Arithmetic:
    def __init__(self, journal):
        self.journal = journal
        self.operations = 0
        self.maximum_bits = 0
        self.stage = "admission"

    def checked(self, x):
        self.journal["current_fraction"] = x
        self.operations += 1
        self.journal["arithmetic_operations"] = self.operations
        if self.operations > MAX_OPERATIONS:
            raise ValueError("arithmetic operation cap")
        if type(x) is not F:
            raise TypeError("exact Fraction required")
        bits = max(abs(x.numerator).bit_length(), x.denominator.bit_length())
        self.maximum_bits = max(self.maximum_bits, bits)
        self.journal["maximum_fraction_bits"] = self.maximum_bits
        if bits > MAX_BITS:
            raise ValueError("fraction bit cap")
        return x

    def binary(self, operation, a, b):
        row = {"operation": operation, "operands": (a, b)}
        self.journal["current_arithmetic"] = row
        if operation == "add":
            result = a + b
        elif operation == "sub":
            result = a - b
        elif operation == "mul":
            result = a * b
        elif operation == "div":
            result = a / b
        else:
            raise ValueError("arithmetic operation")
        row["returned_value"] = result
        return self.checked(result)

    def add(self, a, b):
        return self.binary("add", a, b)

    def sub(self, a, b):
        return self.binary("sub", a, b)

    def mul(self, a, b):
        return self.binary("mul", a, b)

    def div(self, a, b):
        return self.binary("div", a, b)


def admit(problem, arithmetic):
    if type(problem) is not Problem:
        raise TypeError("Problem required")
    if problem.policy_scope != "all_pathwise_history":
        raise ValueError("ordinary Bellman requires all pathwise history policies")
    if problem.payoff_scope != "declared_net_terminal":
        raise ValueError("fees must already enter the declared terminal payoff")
    for value in (problem.beta, problem.delta, problem.lower,
                  problem.upper, problem.lambda_upper):
        arithmetic.checked(value)
    if problem.beta < 0 or problem.delta <= 0 or problem.lower > problem.upper:
        raise ValueError("objective parameters")
    if not F(1) <= problem.lambda_upper <= F(64):
        raise ValueError("fixed auxiliary domain")
    diameter = arithmetic.sub(problem.upper, problem.lower)
    target = arithmetic.add(F(1), arithmetic.div(
        arithmetic.mul(diameter, diameter), arithmetic.mul(F(4), problem.delta)))
    if arithmetic.mul(problem.lambda_upper, problem.lambda_upper) < target:
        raise ValueError("outer domain does not cover all supported contact points")
    if type(problem.nodes) is not tuple or not 1 <= len(problem.nodes) <= MAX_NODES:
        raise ValueError("bounded immutable history tree required")
    parents = [0] * len(problem.nodes)
    edges = 0
    for index, node in enumerate(problem.nodes):
        if type(node) is Terminal:
            arithmetic.checked(node.payoff)
            if not problem.lower <= node.payoff <= problem.upper:
                raise ValueError("terminal outside common support")
            continue
        if type(node) is not Branch or type(node.actions) is not tuple:
            raise TypeError("Terminal or immutable Branch required")
        if not 1 <= len(node.actions) <= MAX_ACTIONS:
            raise ValueError("action count")
        names = set()
        for action in node.actions:
            if type(action) is not Action or type(action.name) is not str:
                raise TypeError("named Action required")
            if not action.name or len(action.name) > 64 or action.name in names:
                raise ValueError("action identity")
            names.add(action.name)
            if type(action.transitions) is not tuple or not action.transitions:
                raise ValueError("immutable positive transition list required")
            mass = F(0)
            for transition in action.transitions:
                if type(transition) is not tuple or len(transition) != 2:
                    raise TypeError("probability and child pair required")
                probability, child = transition
                arithmetic.checked(probability)
                if probability <= 0 or type(child) is not int:
                    raise ValueError("positive probability and integer node required")
                if not index < child < len(problem.nodes):
                    raise ValueError("strict forward topological node identity")
                parents[child] += 1
                edges += 1
                if edges > MAX_EDGES:
                    raise ValueError("edge cap")
                mass = arithmetic.add(mass, probability)
            if mass != 1:
                raise ValueError("each complete action must have probability one")
    if parents[0] != 0 or any(count != 1 for count in parents[1:]):
        raise ValueError("unfolded tree required: every nonroot has one parent edge")
    return diameter


def terminal_utility(y, eta, scale, beta, arithmetic):
    distance = arithmetic.sub(y, eta)
    penalty = arithmetic.div(
        arithmetic.mul(beta, arithmetic.mul(distance, distance)),
        arithmetic.mul(F(2), scale))
    return arithmetic.sub(y, penalty)


def bellman(problem, eta, scale, arithmetic, trace):
    values = [None] * len(problem.nodes)
    choices = {}
    trace["node_values"], trace["choices"] = values, choices
    trace["action_values"] = {}
    for index in range(len(problem.nodes) - 1, -1, -1):
        trace["current_node"] = index
        node = problem.nodes[index]
        if type(node) is Terminal:
            values[index] = terminal_utility(
                node.payoff, eta, scale, problem.beta, arithmetic)
            continue
        best_value, best_action = None, None
        action_rows = []
        trace["action_values"][index] = action_rows
        for action_index, action in enumerate(node.actions):
            row = {"action_index": action_index, "name": action.name, "partial_sums": []}
            action_rows.append(row)
            trace["current_action"] = row
            value = F(0)
            for edge_index, (probability, child) in enumerate(action.transitions):
                row["current_transition"] = (edge_index, probability, child)
                value = arithmetic.add(
                    value, arithmetic.mul(probability, values[child]))
                row["partial_sums"].append(value)
            row["returned_value"], row["current_transition"] = value, None
            if best_value is None or value > best_value:
                best_value, best_action = value, action_index
        values[index], choices[index] = best_value, best_action
    constant = arithmetic.sub(
        arithmetic.mul(problem.beta, problem.delta),
        arithmetic.div(
            arithmetic.mul(arithmetic.mul(problem.beta, problem.delta),
                           arithmetic.add(scale, arithmetic.div(F(1), scale))),
            F(2)))
    result = arithmetic.add(values[0], constant)
    trace["constant"], trace["root_G"] = constant, result
    trace["current_node"], trace["current_action"] = None, None
    return result, choices, tuple(values)


def induced_law(problem, choices, arithmetic):
    masses = [F(0)] * len(problem.nodes)
    masses[0] = F(1)
    atoms = []
    retained = {"masses": masses, "atoms": atoms, "partial_moments": []}
    arithmetic.journal["selected_law"] = retained
    for index, node in enumerate(problem.nodes):
        retained["current_node"] = index
        if masses[index] == 0:
            continue
        if type(node) is Terminal:
            atoms.append((index, masses[index], node.payoff))
            continue
        action = node.actions[choices[index]]
        for probability, child in action.transitions:
            masses[child] = arithmetic.add(
                masses[child], arithmetic.mul(masses[index], probability))
    mass, mean, second = F(0), F(0), F(0)
    running = {"mass": mass, "mean": mean, "second": second}
    retained["running_moments"] = running
    for atom_index, (_, probability, payoff) in enumerate(atoms):
        retained["current_atom"] = atom_index
        mass = arithmetic.add(mass, probability)
        running["mass"] = mass
        mean = arithmetic.add(mean, arithmetic.mul(probability, payoff))
        running["mean"] = mean
        second = arithmetic.add(
            second, arithmetic.mul(probability, arithmetic.mul(payoff, payoff)))
        running["second"] = second
        retained["partial_moments"].append((mass, mean, second))
    if mass != 1:
        raise ValueError("selected law lost probability")
    variance = arithmetic.sub(second, arithmetic.mul(mean, mean))
    retained["variance"] = variance
    if variance < 0:
        raise ValueError("negative exact variance")
    retained.update({"current_node": None, "current_atom": None,
                     "mean": mean, "second": second, "variance": variance})
    return tuple(atoms), mean, second, variance


def square_root_band(value, arithmetic, *, fractional_bits=64):
    arithmetic.checked(value)
    if value < 0 or type(fractional_bits) is not int or not 1 <= fractional_bits <= 64:
        raise ValueError("bounded root enclosure")
    scale = 1 << fractional_bits
    numerator = value.numerator * scale * scale
    if numerator.bit_length() > 384:
        raise ValueError("root integer cap")
    row = {"radicand": value, "fractional_bits": fractional_bits,
           "scaled_numerator": numerator, "denominator": value.denominator,
           "integer_quotient": numerator // value.denominator}
    arithmetic.journal.setdefault("root_calls", []).append(row)
    floor = isqrt(row["integer_quotient"])
    row["returned_isqrt"] = floor
    row["lower_square_times_denominator"] = floor * floor * value.denominator
    row["next_square_times_denominator"] = (floor + 1) ** 2 * value.denominator
    if not row["lower_square_times_denominator"] <= numerator < row["next_square_times_denominator"]:
        raise ValueError("integer root witness")
    lower = arithmetic.checked(F(floor, scale))
    exact = floor * floor * value.denominator == numerator
    upper = lower if exact else arithmetic.checked(F(floor + 1, scale))
    row.update({"lower": lower, "upper": upper, "exact_square": exact})
    if not arithmetic.mul(lower, lower) <= value <= arithmetic.mul(upper, upper):
        raise ValueError("root square witness")
    return lower, upper


def objective_band(mean, variance, problem, arithmetic):
    retained = {"mean": mean, "variance": variance, "beta": problem.beta, "delta": problem.delta}
    arithmetic.journal["objective_band"] = retained
    target = arithmetic.add(F(1), arithmetic.div(variance, problem.delta))
    retained["target"] = target
    root_lower, root_upper = square_root_band(target, arithmetic)
    retained["root_return"] = (root_lower, root_upper)
    coefficient = arithmetic.mul(problem.beta, problem.delta)
    retained["coefficient"] = coefficient
    lower = arithmetic.sub(
        mean, arithmetic.mul(coefficient, arithmetic.sub(root_upper, F(1))))
    retained["lower"] = lower
    upper = arithmetic.sub(
        mean, arithmetic.mul(coefficient, arithmetic.sub(root_lower, F(1))))
    retained["upper"] = upper
    return (lower, upper), (root_lower, root_upper)


def solve(problem, *, eta_intervals, lambda_intervals, journal):
    if type(journal) is not dict or journal:
        raise ValueError("fresh caller-owned journal required")
    journal.update({"schema": "hepta.finite-terminal-control.journal.v1",
                    "status": "ENTERED", "input": problem,
                    "eta_intervals": eta_intervals, "lambda_intervals": lambda_intervals})
    arithmetic = Arithmetic(journal)
    try:
        result = solve_retained(problem, eta_intervals, lambda_intervals, arithmetic, journal)
    except BaseException as error:
        journal["status"] = "FAILED"
        journal["first_error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    journal["returned_result"] = result
    journal["stage"] = arithmetic.stage = "complete"
    journal["status"] = "COMPLETE"
    return result


def solve_retained(problem, eta_intervals, lambda_intervals, arithmetic, journal):
    diameter = admit(problem, arithmetic)
    for count in (eta_intervals, lambda_intervals):
        if type(count) is not int or not 1 <= count <= MAX_GRID_POINTS:
            raise ValueError("positive bounded exact interval count")
    eta_count = eta_intervals + 1 if diameter else 1
    lambda_width = arithmetic.sub(problem.lambda_upper, F(1))
    lambda_count = lambda_intervals + 1 if lambda_width else 1
    if eta_count * lambda_count > MAX_GRID_POINTS:
        raise ValueError("complete Cartesian grid cap")
    h_eta = arithmetic.div(diameter, F(eta_intervals))
    h_lambda = arithmetic.div(lambda_width, F(lambda_intervals))
    points, best = [], None
    journal["grid_points"] = points
    journal["stage"] = arithmetic.stage = "complete_cartesian_bellman"
    for i in range(eta_count):
        journal["active_point"] = {"eta_index": i, "lambda_index": None, "stage": "eta"}
        eta = arithmetic.add(problem.lower, arithmetic.mul(F(i), h_eta))
        journal["active_point"]["eta"] = eta
        for j in range(lambda_count):
            point = {"eta_index": i, "lambda_index": j, "eta": eta,
                     "stage": "lambda", "status": "ENTERED"}
            journal["active_point"] = point
            scale = arithmetic.add(F(1), arithmetic.mul(F(j), h_lambda))
            point["lambda"], point["stage"] = scale, "bellman"
            value, choices, values = bellman(problem, eta, scale, arithmetic, point)
            point.update({"G": value, "choices": choices, "node_values": values,
                          "status": "COMPLETE"})
            points.append(point)
            journal["active_point"] = None
            if best is None or value > best["G"]:
                best = point
    journal["stage"] = arithmetic.stage = "selected_law_and_global_bound"
    journal["selected"] = best
    atoms, mean, second, variance = induced_law(
        problem, best["choices"], arithmetic)
    journal["selected_law_return"] = (atoms, mean, second, variance)
    j_band, root_band = objective_band(mean, variance, problem, arithmetic)
    journal["objective_return"] = (j_band, root_band)
    bounds = {}
    journal["bounds"] = bounds
    first_order = arithmetic.add(
        arithmetic.div(arithmetic.mul(
            arithmetic.mul(problem.beta, diameter), h_eta), F(2)),
        arithmetic.div(arithmetic.mul(
            arithmetic.mul(problem.beta,
                           max(arithmetic.mul(diameter, diameter), problem.delta)),
            h_lambda), F(4)))
    bounds["first_order"] = first_order
    second_order = arithmetic.div(
        arithmetic.mul(problem.beta, arithmetic.add(
            arithmetic.mul(h_eta, h_eta),
            arithmetic.mul(problem.delta, arithmetic.mul(h_lambda, h_lambda)))),
        F(8))
    bounds["second_order"] = second_order
    mesh_error = min(first_order, second_order)
    bounds["mesh_error"] = mesh_error
    global_upper = arithmetic.add(best["G"], mesh_error)
    bounds["global_upper"] = global_upper
    incumbent_lower = max(best["G"], j_band[0])
    bounds["incumbent_lower"] = incumbent_lower
    if incumbent_lower > global_upper or best["G"] > j_band[1]:
        raise ValueError("inconsistent envelope bounds")
    gap_upper = arithmetic.sub(global_upper, incumbent_lower)
    bounds["gap_upper"] = gap_upper
    return {"status": "COMPLETE_FOR_DECLARED_FINITE_TREE",
            "grid_points": tuple(points), "selected": best,
            "selected_atoms": atoms, "mean": mean, "second": second,
            "variance": variance, "root_band": root_band, "J_band": j_band,
            "global_lower": incumbent_lower, "global_upper": global_upper,
            "selected_global_gap_upper": gap_upper,
            "mesh_error_first_order": first_order,
            "mesh_error_second_order": second_order, "mesh_error": mesh_error,
            "arithmetic_operations": arithmetic.operations,
            "maximum_fraction_bits": arithmetic.maximum_bits,
            "policy_scope": problem.policy_scope, "payoff_scope": problem.payoff_scope,
            "physical_law_admitted": False, "statistical_error_admitted": False,
            "model_calls": 0, "parameter_updates": 0}
