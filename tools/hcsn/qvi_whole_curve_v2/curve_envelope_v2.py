"""Whole-curve real graph bounds with exact outward dyadic majorants.

The v1 graph recurrence is preserved. Only its nonnegative upper bounds are
rounded; the scientific parameters, constants, curves and model are unchanged.
Optional gain bounds require the caller to establish the signed-curve theorem.
"""
from fractions import Fraction as F
from curve_envelope import (ZERO, SIGMOID_FIRST, SIGMOID_SECOND, Budget,
                            add, scale, product, softplus_bound, observation_bound)
from dyadic_majorant import MajorantRounder


def bound_native_curve(kernel, p, inputs, max_bits=16384, work=None,
                       precision_bits=96, gain_bounds=None):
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
    rounder = MajorantRounder(precision_bits, budget, work)
    b1, b2, m1, m2 = [], [], [], []
    for c in range(8):
        initial = p[68 + c]
        one = kernel.span * SIGMOID_FIRST * initial[1]
        two = kernel.span * (SIGMOID_SECOND * initial[1] ** 2 + SIGMOID_FIRST * initial[2])
        b1.append(one)
        b2.append(two)
        m1.append(kernel.deposit_first * one)
        m2.append(kernel.deposit_second * one * one + kernel.deposit_first * two)
    b1, b2, m1, m2 = rounder.tree((b1, b2, m1, m2))
    ages = [[ZERO for _ in range(8)] for _ in range(8)]
    totals = [ZERO for _ in range(8)]
    accumulated = [[F(0), F(0)] for _ in range(4)]
    full_trace = ZERO
    gains = [softplus_bound(p[28 + j]) for j in range(16)]
    if gain_bounds is not None:
        if len(gain_bounds) != 16 or any(len(x) != 3 for x in gain_bounds):
            raise ValueError("signed gain shape")
        if any(not isinstance(v, F) or v < 0 for row in gain_bounds for v in row):
            raise ValueError("signed gain type/sign")
        if any(a > b for row, old in zip(gain_bounds, gains) for a, b in zip(row, old)):
            raise ValueError("gain refinement expands the original primitive bounds")
        gains = gain_bounds
    gains = rounder.tree(gains)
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
        b1, b2, m1, m2, ages, totals, accumulated, full_trace = rounder.tree(
            (b1, b2, m1, m2, ages, totals, accumulated, full_trace))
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
    result = rounder.tree(result)
    budget.check(result)
    result["tick_propagations"] = budget.tick_checks
    result["maximum_inspected_rational_bits"] = budget.observed_bits
    result["kernel_kind"] = kernel.kind
    result["outward_precision_bits"] = precision_bits
    result["outward_rounding_calls"] = rounder.calls
    result["outward_rounding_changes"] = rounder.changed
    result["pre_round_maximum_inspected_bits"] = rounder.pre_round_max_bits
    work["curve_calls_completed"] = work.get("curve_calls_completed", 0) + 1
    return result
