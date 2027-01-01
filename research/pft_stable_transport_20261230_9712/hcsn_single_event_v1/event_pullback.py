"""Exact algebra for one deterministic transverse guard/reset event.

This module does not locate events, evaluate a model, integrate an ODE, or
differentiate a Brownian first passage. Inputs are the jets of ONE event on
ONE smooth branch. Builtin finite floats are promoted to their exact rational
values; this does not certify the accuracy of the supplied ODE/root data.
The existing PhaseAdjoint uses lambda=+grad(V), hence p=-lambda.
"""
from fractions import Fraction
import math

SCHEMA = "hepta.hcsn.single-event-pullback.v1"
MAX_STATE = 8
MAX_PARAMETERS = 32
MAX_SEGMENTS = 64
MAX_BITS = 8192
MAX_ARITHMETIC = 20000
ZERO = Fraction(0)
ONE = Fraction(1)

JET_FIELDS = frozenset((
    "segment_left", "time", "segment_right", "guard_value",
    "f_minus", "f_plus", "lambda_plus",
    "guard_q", "guard_t", "reset_q", "reset_t",
    "running_minus", "running_plus", "junction_q", "junction_t",
    "guard_theta", "reset_theta", "junction_theta",
))


class Work:
    """Counts explicit rational primitives, not internal integer/GCD operations."""
    def __init__(self, name, trace):
        if trace is None:
            trace = {}
        if type(trace) is not dict or trace:
            raise ValueError("trace must be an empty builtin dict or None")
        self.trace = trace
        trace.update(api=name, status="started", inputs_attempted=0,
                     inputs_accepted=0, arithmetic_attempted=0,
                     arithmetic_returned=0, arithmetic_accepted=0,
                     maximum_bits_observed=0)

    def bounded(self, value):
        bits = max(abs(value.numerator).bit_length(),
                   value.denominator.bit_length())
        self.trace["maximum_bits_observed"] = max(
            self.trace["maximum_bits_observed"], bits)
        if bits > MAX_BITS:
            raise ValueError("rational exceeds the explicit bit cap")
        return value

    def scalar(self, value):
        self.trace["inputs_attempted"] += 1
        if type(value) is Fraction:
            result = value
        elif type(value) is int:
            if abs(value).bit_length() > MAX_BITS:
                self.trace["maximum_bits_observed"] = max(
                    self.trace["maximum_bits_observed"], abs(value).bit_length())
                raise ValueError("integer input exceeds the explicit bit cap")
            result = Fraction(value)
        elif type(value) is float and math.isfinite(value):
            result = Fraction.from_float(value)
        else:
            raise ValueError("builtin int, finite float, or Fraction required")
        result = self.bounded(result)
        self.trace["inputs_accepted"] += 1
        return result

    def vector(self, value, size=None, *, maximum=MAX_STATE):
        if type(value) not in (list, tuple):
            raise ValueError("builtin vector container required")
        if size is not None and len(value) != size:
            raise ValueError("vector shape mismatch")
        if len(value) > maximum:
            raise ValueError("vector dimension exceeds cap")
        return [self.scalar(v) for v in value]

    def matrix(self, value, rows, columns):
        if type(value) not in (list, tuple) or len(value) != rows:
            raise ValueError("matrix row shape mismatch")
        return [self.vector(row, columns, maximum=MAX_PARAMETERS)
                for row in value]

    def op(self, kind, left, right):
        self.trace["arithmetic_attempted"] += 1
        if self.trace["arithmetic_attempted"] > MAX_ARITHMETIC:
            raise ValueError("explicit arithmetic cap exceeded")
        if kind == "add":
            result = left + right
        elif kind == "sub":
            result = left - right
        elif kind == "mul":
            result = left * right
        elif kind == "div":
            if right == 0:
                raise ValueError("zero rational denominator in operation")
            result = left / right
        else:
            raise ValueError("unknown arithmetic operation")
        self.trace["arithmetic_returned"] += 1
        result = self.bounded(result)
        self.trace["arithmetic_accepted"] += 1
        return result

    def add(self, a, b):
        return self.op("add", a, b)

    def sub(self, a, b):
        return self.op("sub", a, b)

    def mul(self, a, b):
        return self.op("mul", a, b)

    def div(self, a, b):
        return self.op("div", a, b)

    def dot(self, a, b):
        if len(a) != len(b):
            raise ValueError("dot shape mismatch")
        total = ZERO
        for x, y in zip(a, b):
            total = self.add(total, self.mul(x, y))
        return total


def run(name, trace, function):
    work = Work(name, trace)
    try:
        result = function(work)
    except BaseException as error:
        work.trace.update(status="failed", error_type=type(error).__name__)
        raise
    work.trace["status"] = "completed"
    result["schema"] = SCHEMA
    result["work"] = dict(work.trace)
    return result


def column(matrix, index):
    return [row[index] for row in matrix]


def event_pullback(jet, *, trace=None):
    """Return saltation, lambda jump and the direct static-parameter term.

    time must be strictly inside its input segment and guard_value exactly zero
    in the supplied numbers. No root/state projection is performed. An
    approximate event locator needs its own residual/error contract before
    claiming that these algebraic results approximate a real event derivative.
    """
    def calculate(w):
        if type(jet) is not dict or set(jet) != JET_FIELDS:
            raise ValueError("exact event-jet field roster required")
        left, time, right, guard_value = [
            w.scalar(jet[k]) for k in
            ("segment_left", "time", "segment_right", "guard_value")]
        if not left < time < right:
            raise ValueError("event must be strictly inside one input segment")
        if guard_value != 0:
            raise ValueError("supplied point is not exactly on the guard")
        fm = w.vector(jet["f_minus"])
        fp = w.vector(jet["f_plus"])
        nm, np = len(fm), len(fp)
        if not nm or not np:
            raise ValueError("nonempty state dimensions required")
        lam = w.vector(jet["lambda_plus"], np)
        normal = w.vector(jet["guard_q"], nm)
        gt = w.scalar(jet["guard_t"])
        aq = w.matrix(jet["reset_q"], np, nm)
        rt = w.vector(jet["reset_t"], np)
        lm = w.scalar(jet["running_minus"])
        lp = w.scalar(jet["running_plus"])
        eq = w.vector(jet["junction_q"], nm)
        et = w.scalar(jet["junction_t"])
        gtheta = w.vector(jet["guard_theta"], maximum=MAX_PARAMETERS)
        p = len(gtheta)
        rtheta = w.matrix(jet["reset_theta"], np, p)
        etheta = w.vector(jet["junction_theta"], p, maximum=MAX_PARAMETERS)
        gamma = w.add(gt, w.dot(normal, fm))
        if gamma == 0:
            raise ValueError("supplied jet is not transverse")
        v = [w.sub(w.sub(fp[i], w.dot(aq[i], fm)), rt[i])
             for i in range(np)]
        b = w.add(w.sub(lm, lp), w.add(et, w.dot(eq, fm)))
        saltation = [
            [w.add(aq[i][j], w.div(w.mul(v[i], normal[j]), gamma))
             for j in range(nm)] for i in range(np)]
        lam_minus = [
            w.sub(w.add(w.dot(column(saltation, j), lam), eq[j]),
                  w.div(w.mul(b, normal[j]), gamma))
            for j in range(nm)]
        mu = w.div(w.sub(b, w.dot(lam, v)), gamma)
        event_gradient = [
            w.sub(w.add(etheta[j], w.dot(column(rtheta, j), lam)),
                  w.mul(mu, gtheta[j])) for j in range(p)]
        state_theta = [
            [w.add(rtheta[i][j], w.div(w.mul(v[i], gtheta[j]), gamma))
             for j in range(p)] for i in range(np)]
        dt_state = [w.div(w.sub(ZERO, x), gamma) for x in normal]
        dt_theta = [w.div(w.sub(ZERO, x), gamma) for x in gtheta]
        hminus = w.sub(w.sub(ZERO, w.dot(lam_minus, fm)), lm)
        hplus = w.sub(w.sub(ZERO, w.dot(lam, fp)), lp)
        time_rhs = w.sub(w.add(w.add(hplus, w.dot(lam, rt)), et),
                         w.mul(mu, gt))
        time_residual = w.sub(hminus, time_rhs)
        if time_residual != 0:
            raise ArithmeticError("internal Hamiltonian time identity failed")
        return dict(
            status="conditional_exact_event_jet_algebra",
            gamma=gamma, v=v, b_junction=b, saltation=saltation,
            lambda_minus=lam_minus, guard_multiplier_mu=mu,
            event_theta_gradient=event_gradient,
            event_state_theta=state_theta,
            event_time_state=dt_state, event_time_theta=dt_theta,
            hamiltonian_time_identity_residual=time_residual,
            actual_root_isolation_verified=False,
            flow_and_reset_provenance_verified=False,
            ode_or_root_numerical_error_certified=False,
            brownian_first_passage_supported=False)
    return run("event_pullback", trace, calculate)


def continuous_parameter_density(f_theta, lambda_state, running_theta, *,
                                 trace=None):
    """L_theta + f_theta^T lambda. Caller integrates on each smooth segment."""
    def calculate(w):
        lam = w.vector(lambda_state)
        if not lam:
            raise ValueError("nonempty state required")
        lt = w.vector(running_theta, maximum=MAX_PARAMETERS)
        ft = w.matrix(f_theta, len(lam), len(lt))
        density = [w.add(lt[j], w.dot(column(ft, j), lam))
                   for j in range(len(lt))]
        return dict(gradient_density=density, integration_performed=False)
    return run("continuous_parameter_density", trace, calculate)


def total_static_gradient(segment_integrals, event_gradient, terminal_theta,
                          initial_jacobian, lambda_initial, *, trace=None):
    """Sum already-integrated segments, ONE event, terminal and initial terms."""
    def calculate(w):
        terminal = w.vector(terminal_theta, maximum=MAX_PARAMETERS)
        p = len(terminal)
        event = w.vector(event_gradient, p, maximum=MAX_PARAMETERS)
        lam = w.vector(lambda_initial)
        if not lam:
            raise ValueError("nonempty initial state required")
        initial = w.matrix(initial_jacobian, len(lam), p)
        if (type(segment_integrals) not in (list, tuple)
                or len(segment_integrals) > MAX_SEGMENTS):
            raise ValueError("bounded segment contribution list required")
        segments = [w.vector(row, p, maximum=MAX_PARAMETERS)
                    for row in segment_integrals]
        total = []
        for j in range(p):
            value = w.add(terminal[j], event[j])
            value = w.add(value, w.dot(column(initial, j), lam))
            for row in segments:
                value = w.add(value, row[j])
            total.append(value)
        return dict(gradient=total, segment_count=len(segments),
                    event_count=1, integration_performed=False)
    return run("total_static_gradient", trace, calculate)


def json_ready(value):
    """Serialize returned exact numbers as canonical decimal numerator pairs."""
    if type(value) is Fraction:
        return [str(value.numerator), str(value.denominator)]
    if type(value) is list:
        return [json_ready(v) for v in value]
    if type(value) is dict:
        return {key: json_ready(v) for key, v in value.items()}
    if value is None or type(value) in (str, bool, int):
        return value
    raise ValueError("unexpected returned wire value")
