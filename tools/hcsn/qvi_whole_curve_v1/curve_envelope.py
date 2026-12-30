"""Whole-region bounds for the real native graph; no model or point jet evaluation."""
from __future__ import annotations
from fractions import Fraction as F

ZERO = (F(0), F(0), F(0))
SIGMOID_FIRST, SIGMOID_SECOND = F(1, 4), F(1, 10)


def add(*values):
    return tuple(sum((v[k] for v in values), F(0)) for k in range(3))


def scale(c, value):
    if c < 0:
        raise ValueError("negative upper-bound scale")
    return tuple(c * x for x in value)


def product(a, b):
    return (a[0] * b[0], a[1] * b[0] + a[0] * b[1],
            a[2] * b[0] + 2 * a[1] * b[1] + a[0] * b[2])


def quadratic_tube(base, first, second, radius):
    if radius <= 0:
        raise ValueError("nonpositive radius")
    return (abs(base) + radius * abs(first) + radius ** 2 * abs(second) / 2,
            abs(first) + radius * abs(second), abs(second))


def softplus_bound(p):
    return (1 + p[0], p[1], p[2] + p[1] ** 2 / 4)


def observation_bound(coefficient, b1, b2, m1, m2):
    c0, c1, c2 = coefficient
    return (c0, c0 * m1 + c1 * b1,
            c0 * m2 + 2 * c1 * b1 * m1 + c1 * b2 + c2 * b1 * b1)


class BoundBudgetExceeded(Exception):
    pass


class Budget:
    def __init__(self, max_bits, work):
        if not 1 <= max_bits <= 16384:
            raise ValueError("fixed budget must be within 1..16384 bits")
        self.max_bits, self.observed_bits, self.tick_checks = max_bits, 0, 0
        self.work = work

    def check(self, value):
        if isinstance(value, F):
            size = max(value.numerator.bit_length(), value.denominator.bit_length())
            self.observed_bits = max(self.observed_bits, size)
            self.work["maximum_inspected_rational_bits"] = max(
                self.work.get("maximum_inspected_rational_bits", 0), size)
            if size > self.max_bits:
                raise BoundBudgetExceeded("exact rational bound budget exceeded")
        elif isinstance(value, dict):
            for item in value.values():
                self.check(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                self.check(item)


def bound_native_curve(kernel, p, inputs, max_bits=16384, work=None):
    """p[166], inputs[T][5] contain uniform (abs value,D1,D2) upper bounds.
    Fixed menu inputs cover the whole quadratic interval [-1/16,1/16].
    The algebra also supports independently supplied operator/bilinear bounds;
    it does not promote one direction into an operator norm certificate.
    """
    kernel.validate()
    if len(p) != 166 or not 1 <= len(inputs) <= 16384 or any(len(x) != 5 for x in inputs):
        raise ValueError("native shape/length contract")
    if any(v < 0 for row in [p] + inputs for triple in row for v in triple):
        raise ValueError("negative input bound")
    work = {} if work is None else work
    work["curve_calls_started"] = work.get("curve_calls_started", 0) + 1
    budget = Budget(max_bits, work)
    budget.check((p, inputs))
    b1, b2, m1, m2 = [], [], [], []
    for c in range(8):
        initial = p[68 + c]
        one = kernel.span * SIGMOID_FIRST * initial[1]
        two = kernel.span * (SIGMOID_SECOND * initial[1] ** 2 + SIGMOID_FIRST * initial[2])
        b1.append(one)
        b2.append(two)
        m1.append(kernel.deposit_first * one)
        m2.append(kernel.deposit_second * one * one + kernel.deposit_first * two)
    ages = [[ZERO for _ in range(8)] for _ in range(8)]
    totals = [ZERO for _ in range(8)]
    accumulated = [[F(0), F(0)] for _ in range(4)]
    full_trace = ZERO
    gains = [softplus_bound(p[28 + j]) for j in range(16)]
    c_relax, slope = kernel.relax_fraction, kernel.normalization_slope
    for tick, x in enumerate(inputs):
        work["tick_iterations_started"] = work.get("tick_iterations_started", 0) + 1
        ob1, ob2, om1, om2 = b1, b2, m1, m2
        normal = [(F(1), slope * b1[c], slope * b2[c]) for c in range(8)]
        observations, drives, targets, velocities, events = [], [], [], [], []
        b1, b2, m1, m2, next_ages = [], [], [], [], []
        for c in range(8):
            work["cell_iterations_started"] = work.get("cell_iterations_started", 0) + 1
            call = observation_bound(kernel.call, ob1[c], ob2[c], om1[c], om2[c])
            risk = observation_bound(kernel.risk, ob1[c], ob2[c], om1[c], om2[c])
            observations.extend([call, risk])
            terms = [p[20 + c], product(gains[2 * c], call),
                     product(gains[2 * c + 1], risk), product(p[44 + c], normal[c])]
            if c < 4:
                terms.extend(product(p[5 * c + j], x[j]) for j in range(5))
            else:
                terms.extend(product(p[52 + 4 * (c - 4) + j], normal[j]) for j in range(4))
            drive = add(*terms)
            t1 = kernel.span * SIGMOID_FIRST * drive[1]
            t2 = kernel.span * (SIGMOID_SECOND * drive[1] ** 2 + SIGMOID_FIRST * drive[2])
            nb1 = (1 - c_relax) * ob1[c] + c_relax * t1
            nb2 = (1 - c_relax) * ob2[c] + c_relax * t2
            v1, v2 = kernel.relax * (t1 + ob1[c]), kernel.relax * (t2 + ob2[c])
            q0, q1, _ = ages[c][0]
            if tick < 8 and (q0 != 0 or q1 != 0):
                raise AssertionError("FIFO release must vanish in first eight updates")
            nm1 = om1[c] + kernel.transition_v * v1 + q0 * kernel.deposit_first * nb1
            nm2 = (om2[c] + 2 * kernel.transition_v * v1 * om1[c]
                   + kernel.transition_v * v2 + 2 * kernel.deposit_first * nb1 * q1
                   + q0 * (kernel.deposit_second * nb1 * nb1 + kernel.deposit_first * nb2))
            b1.append(nb1)
            b2.append(nb2)
            m1.append(nm1)
            m2.append(nm2)
            event = scale(kernel.event_coefficient, (F(1), om1[c], om2[c]))
            events.append(event)
            totals[c] = add(totals[c], event)
            next_ages.append(ages[c][1:] + [event])
            drives.append(drive)
            targets.append((kernel.boundary_abs, t1, t2))
            velocities.append((kernel.relax * kernel.span, v1, v2))
            work["cell_iterations_completed"] = work.get("cell_iterations_completed", 0) + 1
        ages = next_ages
        states = [(kernel.boundary_abs, b1[c], b2[c]) for c in range(8)]
        laws = [(F(1), m1[c], m2[c]) for c in range(8)]
        full_trace = add(full_trace, *states, *laws, *observations, *drives,
                         *targets, *velocities, *events)
        for j in range(4):
            accumulated[j][0] += slope * b1[4 + j]
            accumulated[j][1] += slope * b2[4 + j]
        budget.tick_checks += 1
        budget.check((b1, b2, m1, m2, ages, totals, accumulated, full_trace))
        work["tick_iterations_completed"] = work.get("tick_iterations_completed", 0) + 1
    n = F(len(inputs))
    features = [(F(1), a[0] / n, a[1] / n) for a in accumulated]
    features += [(F(1), slope * b1[4 + j], slope * b2[4 + j]) for j in range(4)]
    logits = [add(p[156 + o], *(product(p[76 + 10 * j + o], features[j]) for j in range(8)))
              for o in range(10)]
    tail = add(*features, *logits, *totals)
    final = add(*[(kernel.boundary_abs, b1[c], b2[c]) for c in range(8)],
                *[(F(1), m1[c], m2[c]) for c in range(8)], tail)
    full = add(full_trace, tail)
    # Optional fixed-label CE family only; not a declared global NDU objective.
    logit_one = sum((item[1] for item in logits), F(0))
    logit_two = sum((item[2] for item in logits), F(0))
    result = {"final_l1_bounds": final, "full_trace_l1_bounds": full,
              "boundary_first": b1, "boundary_second": b2,
              "law_first": m1, "law_second": m2,
              "features": features, "logits": logits, "event_counts": totals,
              "optional_cross_entropy_second_bound": logit_two + logit_one ** 2 / 4}
    budget.check(result)
    result["tick_propagations"] = budget.tick_checks
    result["maximum_inspected_rational_bits"] = budget.observed_bits
    result["kernel_kind"] = kernel.kind
    work["curve_calls_completed"] = work.get("curve_calls_completed", 0) + 1
    return result
