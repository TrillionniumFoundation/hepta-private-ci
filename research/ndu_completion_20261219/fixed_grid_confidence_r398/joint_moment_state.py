"""Bounded exact joint-moment algebra; reduction supplies a finite joint witness.
No policy, budget, model, filesystem or provider effects are performed.
Directly supplied moments require an independently valid joint-law witness.
"""
from dataclasses import dataclass
from fractions import Fraction as F

MAX_DIMENSION = 8
MAX_ATOMS = 64
MAX_TOTAL_COUNT = 1_000_000
MAX_BITS = 256
MAX_OPERATIONS = 8192


@dataclass(frozen=True)
class Atom:
    count: int
    next_state: int
    discount: F
    fee: F


@dataclass(frozen=True)
class Moments:
    gamma_max: F
    fee_max: F
    m: tuple
    a: tuple
    b: tuple
    c0: F
    d0: F


@dataclass(frozen=True)
class Evaluation:
    mean: F
    second: F
    variance: F


@dataclass(frozen=True)
class DifferenceBound:
    payoff_lower: F
    payoff_upper: F
    mean_error: F
    centered_second_error: F
    variance_error: F
    risk_function_error: F


class Work:
    def __init__(self, journal, mode):
        if type(journal) is not dict or journal:
            raise ValueError("fresh exact dict journal required")
        self.journal = journal
        journal.update(schema="hepta.joint-moment.algebra.v1", mode=mode,
                       status="STARTED", checked_operations=0,
                       maximum_fraction_bits=0, current_operation=None,
                       first_error=None, model_calls=0, provider_calls=0,
                       H_calls=0, budget_mutations=0,
                       physical_law_admitted=False, policy_activation=False)

    def __enter__(self):
        return self

    def __exit__(self, kind, error, traceback):
        if error is not None:
            self.journal["status"] = "REFUSED" if isinstance(error, ValueError) else "FAILED"
            self.journal["first_error"] = {"type": type(error).__name__,
                                           "message": str(error)[:512]}
        elif self.journal["status"] != "COMPLETE":
            raise RuntimeError("missing completion")
        return False

    def number(self, value):
        if type(value) is not F:
            raise ValueError("exact Fraction required")
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.journal["maximum_fraction_bits"] = max(
            bits, self.journal["maximum_fraction_bits"])
        if bits > MAX_BITS:
            raise ValueError("fraction bit bound")
        return value

    def op(self, mode, left, right):
        self.number(left)
        self.number(right)
        self.journal["current_operation"] = [mode, str(left), str(right)]
        if self.journal["checked_operations"] >= MAX_OPERATIONS:
            raise ValueError("checked arithmetic operation bound")
        self.journal["checked_operations"] += 1
        if mode == "add":
            value = left + right
        elif mode == "sub":
            value = left - right
        elif mode == "mul":
            value = left * right
        elif mode == "div":
            if right == 0:
                raise ValueError("zero denominator")
            value = left / right
        else:
            raise ValueError("unknown arithmetic operation")
        self.number(value)
        self.journal["current_operation"] = None
        return value

    def total(self, values):
        value = F(0)
        for item in values:
            value = self.op("add", value, item)
        return value

    def finish(self, value):
        self.journal["status"] = "COMPLETE"
        self.journal["current_operation"] = None
        return value


def support(work, gamma_max, fee_max):
    for value in (gamma_max, fee_max):
        work.number(value)
        if not 0 <= value <= 4:
            raise ValueError("declared support outside [0,4]")


def validate_moments(work, moments):
    if type(moments) is not Moments:
        raise ValueError("exact Moments required")
    support(work, moments.gamma_max, moments.fee_max)
    if any(type(v) is not tuple for v in (moments.m, moments.a, moments.b)):
        raise ValueError("moment vectors must be tuples")
    d = len(moments.m)
    if not 1 <= d <= MAX_DIMENSION or len(moments.a) != d or len(moments.b) != d:
        raise ValueError("moment dimension bound")
    for value in (*moments.m, *moments.a, *moments.b, moments.c0, moments.d0):
        work.number(value)
        if value < 0:
            raise ValueError("negative support moment")
    if work.total(moments.m) > moments.gamma_max or moments.c0 > moments.fee_max:
        raise ValueError("first moment support bound")
    for m, a, b in zip(moments.m, moments.a, moments.b):
        if a > work.op("mul", moments.gamma_max, m):
            raise ValueError("discount second moment support bound")
        if b > work.op("mul", moments.fee_max, m):
            raise ValueError("joint fee moment support bound")
    if moments.d0 > work.op("mul", moments.fee_max, moments.c0):
        raise ValueError("fee second moment support bound")
    return d


def reduce_atoms(atoms, dimension, gamma_max, fee_max, journal):
    with Work(journal, "finite_joint_law_reduction") as work:
        support(work, gamma_max, fee_max)
        if type(dimension) is not int or not 1 <= dimension <= MAX_DIMENSION:
            raise ValueError("state dimension bound")
        if type(atoms) is not tuple or not 1 <= len(atoms) <= MAX_ATOMS:
            raise ValueError("finite atom count bound")
        total_count = 0
        witness = []
        for atom in atoms:
            if type(atom) is not Atom:
                raise ValueError("exact Atom required")
            if type(atom.count) is not int or not 0 <= atom.count <= MAX_TOTAL_COUNT:
                raise ValueError("nonnegative integer count bound")
            if type(atom.next_state) is not int or not 0 <= atom.next_state < dimension:
                raise ValueError("next state index bound")
            work.number(atom.discount)
            work.number(atom.fee)
            if not 0 <= atom.discount <= gamma_max or not 0 <= atom.fee <= fee_max:
                raise ValueError("atom outside declared support")
            total_count += atom.count
            if total_count > MAX_TOTAL_COUNT:
                raise ValueError("total count bound")
            witness.append([atom.count, atom.next_state, str(atom.discount), str(atom.fee)])
        if total_count == 0:
            raise ValueError("zero total count")
        m, a, b = [[F(0) for _ in range(dimension)] for _ in range(3)]
        c0, d0 = F(0), F(0)
        for atom in atoms:
            p = work.op("div", F(atom.count), F(total_count))
            pg = work.op("mul", p, atom.discount)
            j = atom.next_state
            m[j] = work.op("add", m[j], pg)
            a[j] = work.op("add", a[j], work.op("mul", pg, atom.discount))
            b[j] = work.op("add", b[j], work.op("mul", pg, atom.fee))
            pc = work.op("mul", p, atom.fee)
            c0 = work.op("add", c0, pc)
            d0 = work.op("add", d0, work.op("mul", pc, atom.fee))
        result = Moments(gamma_max, fee_max, tuple(m), tuple(a), tuple(b), c0, d0)
        validate_moments(work, result)
        journal.update(total_count=total_count, dimension=dimension,
                       finite_atoms=witness, supplied_atom_count=len(atoms),
                       synthetic_joint_witness=True)
        return work.finish(result)


def evaluate(moments, values, journal):
    with Work(journal, "fixed_continuation_evaluation") as work:
        d = validate_moments(work, moments)
        if type(values) is not tuple or len(values) != d:
            raise ValueError("continuation dimension")
        for value in values:
            work.number(value)
            if abs(value) > 4:
                raise ValueError("continuation outside [-4,4]")
        mean = work.op("sub", work.total(
            work.op("mul", m, v) for m, v in zip(moments.m, values)), moments.c0)
        diagonal = work.total(work.op("mul", a, work.op("mul", v, v))
                              for a, v in zip(moments.a, values))
        crossing = work.total(work.op("mul", b, v) for b, v in zip(moments.b, values))
        second = work.op("add", work.op("sub", diagonal, work.op("mul", F(2), crossing)),
                         moments.d0)
        variance = work.op("sub", second, work.op("mul", mean, mean))
        if variance < 0:
            raise ValueError("negative variance: supplied moments lack a valid witness")
        journal.update(dimension=d, joint_law_witness_checked=False,
                       variance_clamped=False)
        return work.finish(Evaluation(mean, second, variance))


def difference_bound(left, right, value_box, beta, journal):
    """Conditional algebraic bound; both inputs must represent valid joint laws."""
    with Work(journal, "centered_moment_error_bound") as work:
        d = validate_moments(work, left)
        if validate_moments(work, right) != d:
            raise ValueError("common state coordinates required")
        if type(value_box) is not tuple or len(value_box) != 2:
            raise ValueError("two endpoint value box required")
        lo, hi = value_box
        work.number(lo)
        work.number(hi)
        work.number(beta)
        if not -4 <= lo <= hi <= 4 or not 0 <= beta <= 4:
            raise ValueError("value box or beta outside fixed bounds")
        gamma = max(left.gamma_max, right.gamma_max)
        fee = max(left.fee_max, right.fee_max)
        lower = work.op("sub", min(F(0), work.op("mul", gamma, lo)), fee)
        upper = max(F(0), work.op("mul", gamma, hi))
        width = work.op("sub", upper, lower)
        center = work.op("div", work.op("add", lower, upper), F(2))
        value_bound = max(abs(lo), abs(hi))
        dm = tuple(work.op("sub", x, y) for x, y in zip(left.m, right.m))
        da = tuple(work.op("sub", x, y) for x, y in zip(left.a, right.a))
        db = tuple(work.op("sub", x, y) for x, y in zip(left.b, right.b))
        dc = work.op("sub", left.c0, right.c0)
        dd = work.op("sub", left.d0, right.d0)
        mean_error = work.op("add", work.op("mul", value_bound,
                                          work.total(abs(x) for x in dm)), abs(dc))
        shifted_cross = work.total(abs(work.op("add", b, work.op("mul", center, m)))
                                   for b, m in zip(db, dm))
        constant_error = abs(work.op("add", dd,
                                    work.op("mul", work.op("mul", F(2), center), dc)))
        quadratic_error = work.op("mul", work.op("mul", value_bound, value_bound),
                                  work.total(abs(x) for x in da))
        cross_error = work.op("mul", work.op("mul", F(2), value_bound), shifted_cross)
        second_error = work.op("add", work.op("add", quadratic_error, cross_error),
                               constant_error)
        variance_error = work.op("add", second_error, work.op("mul", width, mean_error))
        risk_error = work.op("add", mean_error,
                            work.op("mul", work.op("div", beta, F(2)), variance_error))
        journal.update(dimension=d, conditional_on_valid_joint_laws=True,
                       joint_law_witness_checked=False,
                       common_physical_units_required=True)
        return work.finish(DifferenceBound(lower, upper, mean_error, second_error,
                                           variance_error, risk_error))

