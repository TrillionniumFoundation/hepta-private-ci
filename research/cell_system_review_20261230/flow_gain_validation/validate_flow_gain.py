#!/usr/bin/env python3
"""Finite standard-library checks of the pinned HCSN two-state equations.

Independent scalar reference only. No upstream import, Torch, HIA execution,
dense-model forward, optimizer, Cell owner, or journal operation.
"""
import argparse
import gzip
import hashlib
import json
import math
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
import platform
import random
import sys
import time

COMMIT = "2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b"
SOURCES = {
    "model.py": {
        "sha256": "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3",
        "git_blob": "36f6c71d0b01cfab16bb28f2d6e22041587444cd",
    },
    "config.py": {
        "sha256": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
        "git_blob": "2d8cece354840fc1aa952d3d54ea67e97fe9d892",
    },
}
A = float(Fraction(469, 2474))
U = float(Fraction(2944, 11133))
W = float(Fraction(640, 3711))
K = 3 * A + 4 * U - W
MU = 0.75
DT_MIN = 0.05
DT_MAX = 1.0
SEED = 20261230


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def distance(x, y):
    return max(abs(a - b) for a, b in zip(x, y))


def channels(x):
    require(math.isfinite(x), "finite reference drive required")
    y = max(x, 0.0)
    z = math.exp(-y)
    zz = z * z
    gap = -math.expm1(-y)
    call = gap * gap * (A * (2 + z) + U * (3 + 2 * z + zz))
    call += W * (y * zz * zz - gap)
    put = (1 + 3 * y) * math.exp(-3 * y)
    hit = ((0.625 + 0.5 * y) * zz
           if x >= 0 else 1 - 0.375 * math.exp(2 * x))
    return tuple(min(1.0, max(0.0, v)) for v in (call, put, hit))


def channel_derivatives(x):
    if x < 0:
        return 0.0, 0.0, -0.75 * math.exp(2 * x)
    z = math.exp(-x)
    return (K * z - 3 * A * z ** 3 + (W - 4 * U - 4 * W * x) * z ** 4,
            -9 * x * math.exp(-3 * x),
            -(0.75 + x) * math.exp(-2 * x))


def sigmoid(x):
    if x >= 0:
        return 1 / (1 + math.exp(-x))
    z = math.exp(x)
    return z / (1 + z)


def duration(time_pre):
    return DT_MIN + (DT_MAX - DT_MIN) * sigmoid(time_pre)


def stable_integral(lam, dt):
    """Pinned source's slow-decay scaling and cubic near-gap branch."""
    gap = (lam - MU) * dt
    db = math.exp(-MU * dt)
    if abs(gap) < 1e-4:
        return dt * db * (1 + gap * (-0.5 + gap * (1 / 6 - gap / 24)))
    decay = math.exp(-min(lam, MU) * dt)
    return dt * decay * (-math.expm1(-abs(gap)) / abs(gap))


def flow(state, rates, dt):
    a0, b0 = state
    call, put, hit = rates
    lam = 0.5 + hit
    equilibrium = 0.5 / lam
    steady = (3 * call + 9 * put + 4 * equilibrium * hit) / 16
    da, db = math.exp(-lam * dt), math.exp(-MU * dt)
    integral = stable_integral(lam, dt)
    g = MU * hit * integral / 4
    ra = -math.expm1(-lam * dt) * equilibrium
    rb = -math.expm1(-MU * dt) * steady - g * equilibrium
    return (da * a0 + ra, db * b0 + g * a0 + rb), (da, db, g, integral)


def decimal_reference(state, rates, dt):
    """80-digit solution, independent of the float near-gap algorithm."""
    with localcontext() as ctx:
        ctx.prec = 80
        d = Decimal.from_float
        a0, b0 = map(d, state)
        call, put, hit = map(d, rates)
        t = d(dt)
        half, mu = Decimal("0.5"), Decimal("0.75")
        lam = half + hit
        eq = half / lam
        da, db = (-lam * t).exp(), (-mu * t).exp()
        gap_rate = lam - mu
        if gap_rate == 0:
            integral = t * db
            integral_derivative = -t * t * db / 2
        else:
            integral = (db - da) / gap_rate
            integral_derivative = (t * da * gap_rate - (db - da)) / gap_rate ** 2
        g = mu * hit * integral / 4
        steady = (3 * call + 9 * put + 4 * eq * hit) / 16
        state_out = (eq + (a0 - eq) * da,
                     db * b0 + (1 - db) * steady + g * (a0 - eq))
        return tuple(map(float, state_out)), float(integral), float(integral_derivative)


def slope(state, rates):
    a, b = state
    call, put, hit = rates
    return (0.5 - (0.5 + hit) * a,
            MU * ((3 * call + 9 * put + 4 * hit * a) / 16 - b))


def rk4(state, rates_at, dt, steps):
    h = dt / steps
    a, b = state
    for index in range(steps):
        t = index * h
        k1 = slope((a, b), rates_at(t))
        k2 = slope((a + h * k1[0] / 2, b + h * k1[1] / 2), rates_at(t + h / 2))
        k3 = slope((a + h * k2[0] / 2, b + h * k2[1] / 2), rates_at(t + h / 2))
        k4 = slope((a + h * k3[0], b + h * k3[1]), rates_at(t + h))
        a += h * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0]) / 6
        b += h * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1]) / 6
    return a, b


def rate_jacobian(state, rates, dt):
    """Analytic partials; lambda-moment uses independent Decimal arithmetic."""
    a0, unused_b0 = state
    unused_call, unused_put, hit = rates
    unused_out, (da, db, g, integral) = flow(state, rates, dt)
    unused_ref, unused_integral, integral_h = decimal_reference(state, rates, dt)
    lam = 0.5 + hit
    eq = 0.5 / lam
    eq_h = -0.5 / lam ** 2
    a_h = eq_h * (1 - da) - dt * da * (a0 - eq)
    g_h = MU * integral / 4 + MU * hit * integral_h / 4
    b_h = (1 - db) / (16 * lam ** 2) + g_h * (a0 - eq) - g * eq_h
    return ((0.0, 0.0, a_h), (3 / 16 * (1 - db), 9 / 16 * (1 - db), b_h))


def state_pre(state, drive, time_pre):
    return flow(state, channels(0.825 - drive), duration(time_pre))[0]


def verify_sources():
    result = []
    for name, expected in SOURCES.items():
        path = Path(__file__).parent / "source_reference" / (name + ".txt")
        raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()
        require(sha == expected["sha256"] and blob == expected["git_blob"], "source identity: " + name)
        result.append(dict(path="tools/hcsn/direct_stem_20261227/upstream/" + name,
                           commit=COMMIT, sha256=sha, git_blob=blob, bytes=len(raw),
                           snapshot=str(path.name), executed=False))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    sources = verify_sources()
    rng = random.Random(SEED)
    records = []

    channel_points = sorted(set(
        [-40, -10, -2, -0.25, -1e-8, 0, 1e-8, 0.01, 0.1, 0.25, 0.5, 1, 2, 5, 10, 40]
        + [rng.uniform(-12, 16) for unused in range(240)]))
    channel_diff_max = 0.0
    previous_call = -1.0
    for x in channel_points:
        values = channels(x)
        deriv = channel_derivatives(x)
        require(all(0 <= v <= 1 for v in values), "channel box")
        require(values[0] + 2e-15 >= previous_call, "sampled Call monotonicity")
        previous_call = values[0]
        require(-2e-15 <= deriv[0] <= K + 2e-15, "Call derivative bound")
        require(-3 / math.e - 2e-15 <= deriv[1] <= 2e-15, "Put derivative bound")
        require(-0.75 - 2e-15 <= deriv[2] <= 2e-15, "Hit derivative bound")
        # At x=0 the channels are C1, not C2: central error is O(h).
        h = 1e-7
        numerical = tuple((p - m) / (2 * h) for p, m in zip(channels(x + h), channels(x - h)))
        channel_diff_max = max(channel_diff_max, distance(deriv, numerical))
        records.append(dict(kind="channels", x=x, values=values, derivatives=deriv))
    require(channel_diff_max < 1e-6, "channel finite differences")

    states = [(0.0, 0.0), (1.0, 1.0), (0.0, 1.0), (1.0, 0.0), (0.3, 0.7)]
    hits = [0.0, 0.1, 0.25 - 1e-12, 0.25, 0.25 + 1e-12, 0.625, 1.0]
    rates_grid = [(c, p, h) for h in hits for c, p in [(0.0, 0.0), (1.0, 1.0), (0.3, 0.8)]]
    times = [0.0, 1e-12, 0.05, 0.5, 1.0, 10.0, 100.0, 2000.0]
    reference_error = integral_error = state_bound_excess = ode_error = semigroup_error = 0.0
    for rates in rates_grid:
        for dt in times:
            for initial in states:
                observed, (da, db, g, integral) = flow(initial, rates, dt)
                reference, reference_integral, unused_derivative = decimal_reference(initial, rates, dt)
                error = distance(observed, reference)
                reference_error = max(reference_error, error)
                integral_error = max(integral_error, abs(integral - reference_integral))
                require(all(-5e-15 <= v <= 1 + 5e-15 for v in observed), "flow box")
                q_exact = max(da, db + g)
                excess = q_exact - math.exp(-dt / 2)
                state_bound_excess = max(state_bound_excess, excess)
                require(excess <= 5e-15, "uniform state contraction")
                first = flow(initial, rates, dt * 0.375)[0]
                split = flow(first, rates, dt * 0.625)[0]
                semigroup_error = max(semigroup_error, distance(split, observed))
                records.append(dict(kind="flow", initial=initial, rates=rates, dt=dt,
                                    state=observed, decimal_error=error, q_exact=q_exact))
    require(reference_error < 5e-13, "80-digit reference")
    require(integral_error < 5e-13, "80-digit integral")
    require(semigroup_error < 5e-13, "semigroup")

    boundary_integral_errors = []
    for gap in [-1.0000001e-4, -0.9999999e-4, -1e-12, 0.0, 1e-12, 0.9999999e-4, 1.0000001e-4]:
        hit = 0.25 + gap
        rates = (0.2, 0.7, hit)
        actual, coef = flow((0.4, 0.6), rates, 1.0)
        ref, ref_i, unused_di = decimal_reference((0.4, 0.6), rates, 1.0)
        boundary_integral_errors.append(dict(gap=gap, state_error=distance(actual, ref),
                                             integral_error=abs(coef[3] - ref_i)))
    require(max(r["state_error"] for r in boundary_integral_errors) < 5e-13, "near-gap branch boundary")

    rk_cases = 0
    for x in [-4.0, -0.1, 0.0, 0.4, 1.5, 6.0]:
        rates = channels(x)
        for dt in [0.05, 0.6, 1.0]:
            for initial in [(0.1, 0.8), (0.7, 0.2)]:
                ref = rk4(initial, lambda t, r=rates: r, dt, 512)
                ode_error = max(ode_error, distance(flow(initial, rates, dt)[0], ref))
                rk_cases += 1
    require(ode_error < 2e-10, "independent RK4")

    jac_error = state_jac_error = gain_excess = 0.0
    jac_cases = 0
    h = 1e-6
    for drive in [-4.0, -0.1, 0.0, 0.825, 1.4, 5.0]:
        for time_pre in [-5.0, 0.0, 5.0]:
            initial = (0.37, 0.64)
            dt = duration(time_pre)
            rates = channels(0.825 - drive)
            out, (da, db, g, unused_integral) = flow(initial, rates, dt)
            derivatives = channel_derivatives(0.825 - drive)
            jac = rate_jacobian(initial, rates, dt)
            drive_jac = tuple(-sum(row[i] * derivatives[i] for i in range(3)) for row in jac)
            numerical_d = tuple((p - m) / (2 * h)
                                for p, m in zip(state_pre(initial, drive + h, time_pre),
                                                state_pre(initial, drive - h, time_pre)))
            dt_derivative = (DT_MAX - DT_MIN) * sigmoid(time_pre) * (1 - sigmoid(time_pre))
            time_jac = tuple(v * dt_derivative for v in slope(out, rates))
            numerical_t = tuple((p - m) / (2 * h)
                                for p, m in zip(state_pre(initial, drive, time_pre + h),
                                                state_pre(initial, drive, time_pre - h)))
            jac_error = max(jac_error, distance(drive_jac, numerical_d), distance(time_jac, numerical_t))
            state_jac = ((da, 0.0), (g, db))
            for column in range(2):
                plus, minus = list(initial), list(initial)
                plus[column] += h
                minus[column] -= h
                numerical = tuple((p - m) / (2 * h)
                                  for p, m in zip(flow(plus, rates, dt)[0], flow(minus, rates, dt)[0]))
                state_jac_error = max(state_jac_error,
                                      distance(numerical, tuple(row[column] for row in state_jac)))
            gain_excess = max(gain_excess,
                              max(map(abs, drive_jac)) - 1.5 * (-math.expm1(-dt / 2)),
                              max(map(abs, time_jac)) - (DT_MAX - DT_MIN) / 4)
            records.append(dict(kind="jacobian", drive=drive, time_pre=time_pre,
                                drive_derivative=drive_jac, time_derivative=time_jac,
                                state_jacobian=state_jac))
            jac_cases += 1
    require(jac_error < 2e-6, "input Jacobian finite differences")
    require(state_jac_error < 2e-9, "state Jacobian finite differences")
    require(gain_excess <= 5e-15, "analytic input gains")

    pair_excess = 0.0
    for unused in range(240):
        initial = (rng.uniform(0.1, 0.9), rng.uniform(0.1, 0.9))
        other = tuple(v + rng.uniform(-1e-4, 1e-4) for v in initial)
        drive, time_pre = rng.uniform(-5, 5), rng.uniform(-8, 8)
        drive2, time2 = drive + rng.uniform(-1e-3, 1e-3), time_pre + rng.uniform(-1e-3, 1e-3)
        observed = distance(state_pre(initial, drive, time_pre), state_pre(other, drive2, time2))
        bound = (math.exp(-DT_MIN / 2) * distance(initial, other)
                 + 1.5 * (-math.expm1(-DT_MAX / 2)) * abs(drive - drive2)
                 + (DT_MAX - DT_MIN) / 4 * abs(time_pre - time2))
        pair_excess = max(pair_excess, observed - bound)
    require(pair_excess < 5e-15, "finite pair bound")

    variable = []
    for name, x_at in [
        ("smooth_positive_channel_argument", lambda t: 1.0 + 0.6 * math.sin(4 * t)),
        ("crossing_zero_channel_argument", lambda t: 0.2 + 1.1 * math.sin(5 * t) + 0.3 * t),
    ]:
        dt = 1.4
        initial, other = (0.3, 0.65), (0.3001, 0.6498)
        rates_at = lambda t, fn=x_at: channels(fn(t))
        n256 = rk4(initial, rates_at, dt, 256)
        n512 = rk4(initial, rates_at, dt, 512)
        n1024 = rk4(initial, rates_at, dt, 1024)
        ref = rk4(initial, rates_at, dt, 4096)
        ref_other = rk4(other, rates_at, dt, 4096)
        shifted = rk4(initial, lambda t, fn=x_at: channels(fn(t) + 1e-4), dt, 4096)
        contraction_observed = distance(ref, ref_other)
        contraction_bound = math.exp(-dt / 2) * distance(initial, other)
        shift_observed = distance(ref, shifted)
        shift_bound = 1.5 * (-math.expm1(-dt / 2)) * 1e-4
        require(distance(n1024, ref) < 2e-9, "time-varying RK refinement")
        require(contraction_observed <= contraction_bound + 2e-12, "time-varying state bound")
        require(shift_observed <= shift_bound + 2e-12, "time-varying drive bound")
        variable.append(dict(name=name, state=ref,
                             errors_against_4096=[distance(v, ref) for v in (n256, n512, n1024)],
                             same_drive_state_difference=contraction_observed,
                             same_drive_state_bound=contraction_bound,
                             shifted_drive_state_difference=shift_observed,
                             shifted_drive_state_bound=shift_bound))

    r1, r2 = channels(-0.8), channels(1.2)
    initial = (0.35, 0.65)
    r1_then_r2 = flow(flow(initial, r1, 0.5)[0], r2, 0.5)[0]
    r2_then_r1 = flow(flow(initial, r2, 0.5)[0], r1, 0.5)[0]
    average_rates = tuple((a + b) / 2 for a, b in zip(r1, r2))
    frozen_average = flow(initial, average_rates, 1.0)[0]
    order_gap = distance(r1_then_r2, r2_then_r1)
    require(order_gap > 1e-3, "noncommuting input order counterexample")
    order_example = dict(initial=initial, first_rates=r1, second_rates=r2,
                         first_then_second=r1_then_r2, second_then_first=r2_then_r1,
                         frozen_average=frozen_average, order_gap=order_gap,
                         average_error=distance(r1_then_r2, frozen_average))

    try:
        math.exp(-MU * 4000.0) * (-math.expm1(1000.0) / -1000.0)
        old_overflow = False
    except OverflowError:
        old_overflow = True
    large_dt_state, large_dt_coef = flow((0.3, 0.7), (0.3, 0.8, 0.0), 4000.0)
    require(old_overflow, "old negative-gap expression expected to overflow")
    require(all(math.isfinite(v) for v in large_dt_state + large_dt_coef), "stable large negative gap")
    require(stable_integral(MU, 1.0) == math.exp(-MU), "equal-rate limiting value")

    rows_path = args.output / "CASES.jsonl.gz"
    rows_bytes = b"".join((json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False)
                            + "\n").encode("utf-8") for row in records)
    rows_path.write_bytes(gzip.compress(rows_bytes, mtime=0))
    result = dict(
        schema="hepta.hcsn.flow-gain-finite-validation.v1", passed=True,
        scope="independent scalar reference and analytic-bound checks; not model or native execution",
        source_commit=COMMIT, source_identity=sources,
        implementation_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        python=platform.python_version(), platform=platform.platform(),
        float_mantissa_bits=sys.float_info.mant_dig, decimal_precision=80, seed=SEED,
        counts=dict(channel_points=len(channel_points), flow_reference_cases=len(rates_grid) * len(times) * len(states),
                    branch_boundary_cases=len(boundary_integral_errors), independent_rk4_cases=rk_cases,
                    jacobian_cases=jac_cases, paired_input_cases=240, varying_input_profiles=len(variable)),
        errors=dict(channel_finite_difference=channel_diff_max, decimal_state=reference_error,
                    decimal_integral=integral_error, same_rate_semigroup=semigroup_error,
                    independent_rk4=ode_error, input_jacobian_finite_difference=jac_error,
                    state_jacobian_finite_difference=state_jac_error, state_gain_excess=state_bound_excess,
                    input_gain_excess=gain_excess, finite_pair_bound_excess=pair_excess),
        default_bounds=dict(q_local=math.exp(-DT_MIN / 2),
                            drive_gain=1.5 * (-math.expm1(-DT_MAX / 2)),
                            time_pre_gain=(DT_MAX - DT_MIN) / 4),
        branch_boundary=boundary_integral_errors, variable_input=variable,
        input_order_counterexample=order_example,
        extreme_negative_gap=dict(dt=4000.0, hit=0.0, old_expression_overflowed=old_overflow,
                                  stable_state=large_dt_state, stable_coefficients=large_dt_coef,
                                  note="exponentials underflow to zero; finite reference stability check only"),
        actual_execution=dict(model_forwards=0, torch_imports=0, native_calls=0, backward_calls=0,
                              optimizer_steps=0, full_model_gains_measured=False,
                              cell_owner_or_journal_calls=0),
        evidence=dict(cases=rows_path.name, cases_rows=len(records),
                      cases_sha256=hashlib.sha256(rows_path.read_bytes()).hexdigest(),
                      cases_uncompressed_bytes=len(rows_bytes)),
        limitations=[
            "Real-domain inequalities are proved in the derivation; finite samples do not prove them.",
            "No full dense-model, learned-weight, feedback, optimizer, adopted-update or HIA gain is measured.",
            "RK4 refinement is a consistency check, not a certified time-varying interval enclosure.",
            "Binary64 and Decimal checks do not qualify Float32/BFloat16/Q24 deployment behavior.",
            "Snapshots are read and hashed only; upstream source is not imported or executed.",
        ],
        elapsed_seconds=time.perf_counter() - started)
    path = args.output / "RESULT.json"
    path.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(dict(passed=True, result=str(path), counts=result["counts"],
                          errors=result["errors"], elapsed_seconds=result["elapsed_seconds"]),
                     sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
