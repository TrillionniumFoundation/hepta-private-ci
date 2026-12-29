"""Bounded exact certificate for one declared concave quadratic allocation.

No model, derivative estimator, solver, hardware tariff, controller or normal
entry point is implemented here. A caller supplies a Gram representation of
M and a proposed KKT witness. Acceptance concerns that quadratic only.
"""
from fractions import Fraction

SCHEMA = "ndu.joint-allocation.quadratic-certificate.v1"
MAX_MODES = 4
MAX_GRAM_ROWS = 8
INPUT_BITS = 256
RESULT_BITS = 4096
MAX_OPERATIONS = 1024
FIELDS = frozenset(("schema", "g", "gram", "diagonal", "lower", "upper",
                    "cost", "budget", "allocation", "lambda", "mu", "nu"))


def _need(ok, message):
    if not ok:
        raise ValueError(message)


def _word(value):
    _need(type(value) is list and len(value) == 2, "Exact [numerator, denominator]")
    n, d = value
    _need(type(n) is int and type(d) is int and d > 0,
          "Integer numerator and positive integer denominator; no bool/float")
    _need(n.bit_length() <= INPUT_BITS and d.bit_length() <= INPUT_BITS,
          "Predeclared operand bit bound")
    return Fraction(n, d)


def _vector(value, n):
    _need(type(value) is list and len(value) == n, "Exact finite vector width")
    return tuple(_word(x) for x in value)


def _out(value):
    return [value.numerator, value.denominator]


class _Arithmetic:
    def __init__(self):
        self.operations = 0

    def record(self, value):
        self.operations += 1
        _need(self.operations <= MAX_OPERATIONS, "Finite arithmetic operation cap")
        _need(value.numerator.bit_length() <= RESULT_BITS
              and value.denominator.bit_length() <= RESULT_BITS,
              "Bounded exact intermediate; no unbounded Fraction growth")
        return value

    def add(self, a, b):
        return self.record(a + b)

    def sub(self, a, b):
        return self.record(a - b)

    def mul(self, a, b):
        return self.record(a * b)

    def dot(self, a, b):
        value = Fraction()
        for x, y in zip(a, b):
            value = self.add(value, self.mul(x, y))
        return value


def certify(payload):
    """Check max g.r - r'Mr/2 over lower<=r<=upper, cost.r<=budget.

    M = gram.T @ gram + diag(diagonal), diagonal >= 0. The lower/upper
    multipliers are mu/nu. The budget multiplier is lambda. No approximate
    equality or tolerance occurs; inputs are bounded exact rational numbers.
    The payload does not authenticate an actual Hamiltonian or its Hessian.
    """
    _need(type(payload) is dict and len(payload) == len(FIELDS) and set(payload) == FIELDS
          and payload["schema"] == SCHEMA, "Complete fixed certificate schema")
    _need(type(payload["g"]) is list and 1 <= len(payload["g"]) <= MAX_MODES,
          "One to four declared allocation coordinates")
    n = len(payload["g"])
    keys = ("g", "diagonal", "lower", "upper", "cost", "allocation", "mu", "nu")
    vectors = {key: _vector(payload[key], n) for key in keys}
    g, diagonal, lower, upper, cost, r, mu, nu = (vectors[k] for k in keys)
    _need(type(payload["gram"]) is list and len(payload["gram"]) <= MAX_GRAM_ROWS,
          "Zero to eight Gram rows")
    gram = tuple(_vector(row, n) for row in payload["gram"])
    budget, lam = _word(payload["budget"]), _word(payload["lambda"])
    _need(budget >= 0 and all(x > 0 for x in cost)
          and all(d >= 0 for d in diagonal)
          and all(0 <= a <= b for a, b in zip(lower, upper)),
          "Nonnegative box/budget and PSD Gram representation")
    arithmetic = _Arithmetic()
    matrix = []
    for i in range(n):
        row = []
        for j in range(n):
            entry = arithmetic.dot(tuple(x[i] for x in gram), tuple(x[j] for x in gram))
            if i == j:
                entry = arithmetic.add(entry, diagonal[i])
            row.append(entry)
        matrix.append(tuple(row))
    mr = tuple(arithmetic.dot(row, r) for row in matrix)
    gradient = tuple(arithmetic.sub(g[i], mr[i]) for i in range(n))
    slack = arithmetic.sub(budget, arithmetic.dot(cost, r))
    lower_slack = tuple(arithmetic.sub(r[i], lower[i]) for i in range(n))
    upper_slack = tuple(arithmetic.sub(upper[i], r[i]) for i in range(n))
    stationarity = tuple(arithmetic.sub(arithmetic.add(arithmetic.sub(gradient[i],
        arithmetic.mul(lam, cost[i])), mu[i]), nu[i]) for i in range(n))
    complements = (arithmetic.mul(lam, slack),) + tuple(
        arithmetic.mul(mu[i], lower_slack[i]) for i in range(n)) + tuple(
        arithmetic.mul(nu[i], upper_slack[i]) for i in range(n))
    primal = slack >= 0 and all(x >= 0 for x in lower_slack + upper_slack)
    dual = lam >= 0 and all(x >= 0 for x in mu + nu)
    kkt = all(x == 0 for x in stationarity + complements)
    objective = arithmetic.sub(arithmetic.dot(g, r),
                               arithmetic.mul(Fraction(1, 2), arithmetic.dot(r, mr)))
    accepted = primal and dual and kkt
    return {"schema": SCHEMA + ".return", "accepted": accepted,
        "primal_feasible": primal, "dual_feasible": dual,
        "stationarity_and_complementarity_exact": kkt,
        "matrix": [[_out(x) for x in row] for row in matrix],
        "allocation": [_out(x) for x in r], "quadratic_value_without_constant": _out(objective),
        "gradient": [_out(x) for x in gradient], "budget_slack": _out(slack),
        "lower_slack": [_out(x) for x in lower_slack],
        "upper_slack": [_out(x) for x in upper_slack],
        "stationarity_residuals": [_out(x) for x in stationarity],
        "complementarity_products": [_out(x) for x in complements],
        "arithmetic_operations": arithmetic.operations,
        "global_maximum_of_declared_quadratic_certified": accepted,
        "unique_by_positive_diagonal_sufficient_condition": accepted and all(x > 0 for x in diagonal),
        "actual_Hamiltonian_identity_checked": False,
        "global_dynamic_NDU_optimality_checked": False,
        "hardware_cost_or_joint_transition_checked": False,
        "model_or_control_transition_called": False}
