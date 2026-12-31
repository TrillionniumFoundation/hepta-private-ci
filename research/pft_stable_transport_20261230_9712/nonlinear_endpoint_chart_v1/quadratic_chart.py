"""Exact quadratic endpoint construction with explicit finite work accounting.

The example output is polynomial; no model checkpoint or automatic
differentiation is used. Derivative information is still required.
"""
from dataclasses import dataclass
from fractions import Fraction as F


class Rejected(ValueError):
    pass


class Work:
    def __init__(self, max_ops=200000, max_bits=8192):
        if type(max_ops) is not int or not 1 <= max_ops <= 200000:
            raise Rejected("arithmetic budget")
        if type(max_bits) is not int or not 1 <= max_bits <= 8192:
            raise Rejected("fraction bit budget")
        self.max_ops = max_ops
        self.max_bits = max_bits
        self.arithmetic_attempted = 0
        self.arithmetic_executed = 0
        self.arithmetic_completed = 0
        self.fraction_checks = 0
        self.max_bits_observed = 0
        self.forward_attempted = 0
        self.forward_completed = 0
        self.round_attempted = 0
        self.round_completed = 0

    def number(self, x):
        if type(x) not in (int, F):
            raise Rejected("exact integer/Fraction required")
        x = F(x)
        self.fraction_checks += 1
        bits = max(abs(x.numerator).bit_length(), x.denominator.bit_length())
        self.max_bits_observed = max(self.max_bits_observed, bits)
        if bits > self.max_bits:
            raise Rejected("fraction bit budget exceeded")
        return x

    def op(self, kind, a, b):
        a, b = self.number(a), self.number(b)
        self.arithmetic_attempted += 1
        if self.arithmetic_attempted > self.max_ops:
            raise Rejected("arithmetic budget exceeded")
        if kind == "add":
            y = a + b
        elif kind == "sub":
            y = a - b
        elif kind == "mul":
            y = a * b
        elif kind == "div":
            if b == 0:
                raise Rejected("zero divisor")
            y = a / b
        else:
            raise Rejected("operation")
        self.arithmetic_executed += 1
        y = self.number(y)
        self.arithmetic_completed += 1
        return y

    def add(self, a, b):
        return self.op("add", a, b)

    def sub(self, a, b):
        return self.op("sub", a, b)

    def mul(self, a, b):
        return self.op("mul", a, b)

    def div(self, a, b):
        return self.op("div", a, b)

    def total(self, values):
        answer = F(0)
        for value in values:
            answer = self.add(answer, value)
        return answer

    def snapshot(self):
        return dict(vars(self))


def norm(values):
    return max((abs(x) for x in values), default=F(0))


@dataclass(frozen=True)
class Contract:
    beta: F
    gamma: F
    rho: F
    delta: F
    epsilon: F
    q: F
    invariant_slack: F


def derive_contract(A, Q, d, rho, epsilon, work):
    """H_i(z)=sum_j A_ij z_j + sum_jk Q_ijk z_j z_k.

    The induced infinity norm is used throughout. The sum of absolute
    Hessian entries is a sufficient global Jacobian Lipschitz bound.
    """
    if type(A) not in (list, tuple) or not 1 <= len(A) <= 4:
        raise Rejected("dimension")
    n = len(A)
    if type(Q) not in (list, tuple) or len(Q) != n:
        raise Rejected("quadratic output dimension")
    if type(d) not in (list, tuple) or len(d) != n:
        raise Rejected("target dimension")

    def matrix(M):
        if type(M) not in (list, tuple) or len(M) != n:
            raise Rejected("matrix dimension")
        if any(type(row) not in (list, tuple) or len(row) != n for row in M):
            raise Rejected("matrix row dimension")
        return tuple(tuple(work.number(x) for x in row) for row in M)

    A = matrix(A)
    Q = tuple(matrix(m) for m in Q)
    d = tuple(work.number(x) for x in d)
    rho, epsilon = work.number(rho), work.number(epsilon)
    if rho <= 0 or epsilon < 0:
        raise Rejected("radius/error")
    beta = max(work.total(abs(work.sub(int(i == j), A[i][j]))
                          for j in range(n)) for i in range(n))
    gamma = max(work.total(abs(work.add(Q[i][j][k], Q[i][k][j]))
                           for j in range(n) for k in range(n))
                for i in range(n))
    delta = norm(d)
    q = work.add(beta, work.mul(gamma, rho))
    quadratic = work.div(work.mul(gamma, work.mul(rho, rho)), F(2))
    required = work.total((delta, epsilon, work.mul(beta, rho), quadratic))
    slack = work.sub(rho, required)
    if beta >= 1:
        raise Rejected("linear right-inverse condition not qualified")
    if q >= 1:
        raise Rejected("contraction condition not qualified")
    if slack < 0:
        raise Rejected("invariant radius condition not qualified")
    return A, Q, d, Contract(beta, gamma, rho, delta, epsilon, q, slack)


def forward(A, Q, z, work):
    """Exact polynomial evaluation; every arithmetic result is counted."""
    work.forward_attempted += 1
    n = len(A)
    if type(z) not in (list, tuple) or len(z) != n:
        raise Rejected("coordinate dimension")
    z = tuple(work.number(x) for x in z)
    values = []
    for i in range(n):
        linear = work.total(work.mul(A[i][j], z[j]) for j in range(n))
        quadratic = work.total(work.mul(Q[i][j][k], work.mul(z[j], z[k]))
                               for j in range(n) for k in range(n))
        values.append(work.add(linear, quadratic))
    work.forward_completed += 1
    return tuple(values)


def dyadic_round(x, bits, work):
    """Nearest multiple of 2**(-bits), ties to even, including negatives."""
    if type(bits) is not int or not 1 <= bits <= 256:
        raise Rejected("rounding grid")
    work.round_attempted += 1
    x = work.number(x)
    scale = 1 << bits
    scaled = work.mul(x, scale)
    lower, remainder = divmod(scaled.numerator, scaled.denominator)
    twice = 2 * remainder
    if twice > scaled.denominator or (twice == scaled.denominator and lower % 2):
        lower += 1
    answer = work.div(lower, scale)
    error = abs(work.sub(answer, x))
    if error > F(1, 1 << (bits + 1)):
        raise Rejected("rounding implementation error")
    work.round_completed += 1
    return answer


def solve(A, Q, d, *, rho=F(1, 4), bits=80,
          tolerance=F(1, 10**18), max_steps=64, work=None):
    if type(bits) is not int or not 1 <= bits <= 256:
        raise Rejected("rounding grid")
    if type(max_steps) is not int or not 0 <= max_steps <= 128:
        raise Rejected("step budget")
    if work is None:
        work = Work()
    elif type(work) is not Work:
        raise Rejected("work object")
    tolerance = work.number(tolerance)
    if tolerance <= 0:
        raise Rejected("tolerance")
    epsilon = F(1, 1 << (bits + 1))
    A, Q, d, contract = derive_contract(A, Q, d, rho, epsilon, work)
    z = tuple(F(0) for _ in d)
    history = []
    reason = "step_budget"
    for iteration in range(max_steps + 1):
        if norm(z) > contract.rho:
            raise Rejected("iterate outside proved domain")
        value = forward(A, Q, z, work)
        residual_vector = tuple(work.sub(value[i], d[i]) for i in range(len(d)))
        residual = norm(residual_vector)
        denominator = work.sub(1, contract.q)
        posterior = work.div(residual, denominator)
        history.append({"iteration": iteration, "z": z, "value": value,
                        "residual_inf": residual, "distance_bound_inf": posterior})
        if residual <= tolerance:
            reason = "target_met"
            break
        if iteration == max_steps:
            break
        raw = tuple(work.sub(z[i], residual_vector[i]) for i in range(len(d)))
        next_z = tuple(dyadic_round(x, bits, work) for x in raw)
        if next_z == z:
            reason = "quantization_stall"
            break
        z = next_z
    return {"status": reason, "target_met": reason == "target_met",
            "contract": contract, "history": history, "z": z,
            "work": work.snapshot(), "synthetic_polynomial": True,
            "arbitrary_LLM_qualification": False, "autograd_calls": 0,
            "derivative_information_used": True, "model_checkpoint_reads": 0,
            "physical_network_measured": False}

