"""Exact certificate checks for the declared rational QP, including its box.

No solver status string is accepted as a certificate. Arithmetic limits are
operational refusals, never infeasibility certificates.
"""
from dataclasses import dataclass
from fractions import Fraction as Q
import hashlib
import json
from head_edit_contracts import QP, rational, fractions_json


class Budget:
    """Counts only the arithmetic explicitly routed through this object."""
    def __init__(self, maximum=250000, bits=32768):
        if type(maximum) is not int or not 1 <= maximum <= 250000:
            raise ValueError("Fixed arithmetic budget required")
        if type(bits) is not int or not 4096 <= bits <= 32768:
            raise ValueError("Fixed intermediate bit limit required")
        self.maximum, self.bits, self.attempted = maximum, bits, 0
        self.counts = {"add": 0, "multiply": 0, "divide": 0}
    def _call(self, kind, a, b):
        if type(a) is not Q or type(b) is not Q:
            raise TypeError("Exact arithmetic operands required")
        self.attempted += 1
        self.counts[kind] += 1
        if self.attempted > self.maximum:
            raise RuntimeError("Arithmetic attempt budget exceeded")
        v = a+b if kind == "add" else a*b if kind == "multiply" else a/b
        if max(abs(v.numerator).bit_length(), v.denominator.bit_length()) > self.bits:
            raise RuntimeError("Intermediate rational bit budget exceeded")
        return v
    def add(self, a, b): return self._call("add", a, b)
    def mul(self, a, b): return self._call("multiply", a, b)
    def div(self, a, b): return self._call("divide", a, b)
    def total(self, values):
        answer = Q(0)
        for v in values: answer = self.add(answer, v)
        return answer
    def record(self):
        return {"attempted": self.attempted, "counts": dict(self.counts),
                "maximum": self.maximum, "intermediate_bits": self.bits,
                "scope": "explicit certificate/projection Fraction arithmetic only"}


def problem_sha(qp):
    if type(qp) is not QP: raise TypeError("Exact QP required")
    qp.validate()
    raw = json.dumps(fractions_json(qp), sort_keys=True, separators=(",", ":"),
                     allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class Solution:
    problem_sha256: str
    words: tuple
    inequality_duals: tuple
    lower_duals: tuple
    upper_duals: tuple
    algorithm: str


@dataclass(frozen=True)
class Farkas:
    problem_sha256: str
    inequality_duals: tuple
    lower_duals: tuple
    upper_duals: tuple


def _vector(values, length, name, nonnegative=False):
    if type(values) is not tuple or len(values) != length:
        raise ValueError(name+" length/type")
    for v in values:
        rational(v, name)
        if type(v) is not Q or (nonnegative and v < 0):
            raise ValueError(name+" exact domain")


def _duals(qp, certificate):
    n, m = len(qp.variables), len(qp.constraints)
    if certificate.problem_sha256 != problem_sha(qp):
        raise ValueError("Certificate belongs to a different complete problem")
    _vector(certificate.inequality_duals, m, "inequality duals", True)
    _vector(certificate.lower_duals, n, "lower duals", True)
    _vector(certificate.upper_duals, n, "upper duals", True)
    return n


def _linear(row, words, budget):
    return budget.total(budget.mul(c, words[j]) for j, c in row.terms)


def verify_solution(qp, result, budget):
    if type(result) is not Solution or type(budget) is not Budget:
        raise TypeError("Exact result and explicit budget required")
    n = _duals(qp, result)
    _vector(result.words, n, "candidate words")
    gradient, objective = [], Q(0)
    for j, x in enumerate(result.words):
        if not qp.lower[j] <= x <= qp.upper[j]:
            raise ValueError("Primal box violated")
        change = budget.add(x, -qp.anchor[j])
        gradient.append(budget.mul(qp.metric_diagonal[j], change))
        objective = budget.add(objective, budget.mul(gradient[-1], change))
        if budget.mul(result.lower_duals[j], budget.add(x, -qp.lower[j])) != 0:
            raise ValueError("Lower complementary slackness")
        if budget.mul(result.upper_duals[j], budget.add(qp.upper[j], -x)) != 0:
            raise ValueError("Upper complementary slackness")
    slacks = []
    for row, lam in zip(qp.constraints, result.inequality_duals):
        slack = budget.add(row.rhs, -_linear(row, result.words, budget))
        slacks.append(slack)
        if slack < 0 or budget.mul(lam, slack) != 0:
            raise ValueError("Inequality feasibility/complementarity")
        for j, c in row.terms:
            gradient[j] = budget.add(gradient[j], budget.mul(lam, c))
    for j in range(n):
        gradient[j] = budget.add(gradient[j], -result.lower_duals[j])
        gradient[j] = budget.add(gradient[j], result.upper_duals[j])
    if any(v != 0 for v in gradient):
        raise ValueError("Exact stationarity failed")
    return {"passed": True, "problem_sha256": result.problem_sha256,
            "objective": budget.div(objective, Q(2)), "slacks": tuple(slacks),
            "stationarity": tuple(gradient), "unique_minimum_for_this_closed_QP": True,
            "budget": budget.record()}


def verify_farkas(qp, result, budget):
    if type(result) is not Farkas or type(budget) is not Budget:
        raise TypeError("Exact Farkas certificate and budget required")
    n = _duals(qp, result)
    normal, rhs = [Q(0)]*n, Q(0)
    for row, lam in zip(qp.constraints, result.inequality_duals):
        rhs = budget.add(rhs, budget.mul(lam, row.rhs))
        for j, c in row.terms:
            normal[j] = budget.add(normal[j], budget.mul(lam, c))
    for j in range(n):
        normal[j] = budget.add(normal[j], -result.lower_duals[j])
        normal[j] = budget.add(normal[j], result.upper_duals[j])
        rhs = budget.add(rhs, -budget.mul(result.lower_duals[j], qp.lower[j]))
        rhs = budget.add(rhs, budget.mul(result.upper_duals[j], qp.upper[j]))
    if any(v != 0 for v in normal) or rhs >= 0:
        raise ValueError("No exact Farkas contradiction")
    return {"passed": True, "problem_sha256": result.problem_sha256,
            "normal": tuple(normal), "strict_negative_rhs": rhs,
            "scope": "this exact closed problem only", "budget": budget.record()}
