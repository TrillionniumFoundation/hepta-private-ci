"""Fifteen frozen exact controls. Authoring phase: do not run without review.

Only Python standard-library rational arithmetic is used. There is no model,
training, native compiler, external process, network, or repository-code import.
"""

import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import resource
import signal
import sys
import time
import traceback


KS = tuple(range(1, 13))
TIMES = (0, 1, 2, 4, 8, 16, 64, 128)
RHOS = (F(0), F(1, 2), F(3, 4), F(7, 8))
ASSERTIONS = 0


def check(condition, message):
    global ASSERTIONS
    ASSERTIONS += 1
    if not condition:
        raise AssertionError(message)


def vec_add(a, b):
    return [x + y for x, y in zip(a, b)]


def vec_sub(a, b):
    return [x - y for x, y in zip(a, b)]


def dot(a, b):
    return sum((x * y for x, y in zip(a, b)), F(0))


def mv(a, x):
    return [dot(row, x) for row in a]


def transpose(a):
    return [list(row) for row in zip(*a)]


def mm(a, b):
    return [[dot(row, col) for col in zip(*b)] for row in a]


def ident(n):
    return [[F(i == j) for j in range(n)] for i in range(n)]


def subtract(a, b):
    return [vec_sub(x, y) for x, y in zip(a, b)]


def add(a, b):
    return [vec_add(x, y) for x, y in zip(a, b)]


def scale(c, a):
    return [[c * x for x in row] for row in a]


def mpow(a, n):
    answer = ident(len(a))
    for _ in range(n):
        answer = mm(a, answer)
    return answer


def inverse_gauss(a):
    """Independent exact row elimination, not the resolvent formula."""
    n = len(a)
    work = [list(row) + identity for row, identity in zip(a, ident(n))]
    for col in range(n):
        pivot = next((row for row in range(col, n) if work[row][col]), None)
        if pivot is None:
            raise ValueError("singular matrix")
        work[col], work[pivot] = work[pivot], work[col]
        divisor = work[col][col]
        work[col] = [x / divisor for x in work[col]]
        for row in range(n):
            if row != col:
                multiplier = work[row][col]
                work[row] = [x - multiplier * y for x, y in zip(work[row], work[col])]
    check([row[:n] for row in work] == ident(n), "Gaussian elimination identity")
    return [row[n:] for row in work]


def norm(x, u):
    check(len(x) == len(u) and all(v > 0 for v in u), "positive matching norm")
    return max(abs(a) / b for a, b in zip(x, u))


def geometric(rho, d, t, e0=F(0)):
    return rho**t * e0 + d * (1 - rho**t) / (1 - rho)


def affine_power(rho, d, t, x=F(0)):
    """Compose x -> rho*x+d by binary powering, independently of a geometric sum."""
    coefficient, offset = rho, d
    while t:
        if t & 1:
            x = coefficient * x + offset
        offset = coefficient * offset + offset
        coefficient *= coefficient
        t >>= 1
    return x


def control_01_geometric_stepwise():
    cases = 0
    for k in KS:
        rho, d, e0 = 1 - F(1, 2**k), F(1, 32), F(3, 7)
        state = e0
        for t in range(max(TIMES) + 1):
            if t in TIMES:
                check(state == geometric(rho, d, t, e0), "stepwise/geometric equality")
                check(state == affine_power(rho, d, t, e0), "independent affine composition")
                cases += 1
            state = rho * state + d
    return {"cases": cases, "k": list(KS), "times": list(TIMES)}


def control_02_all_signed_disturbances():
    count, records = 0, []
    for rho in RHOS:
        bound = geometric(rho, F(1, 8), 8)
        observed = F(0)
        for signs in itertools.product((-1, 1), repeat=8):
            state = F(0)
            for sign in signs:
                state = rho * state + F(sign, 8)
            check(abs(state) <= bound, "all disturbance signs bounded")
            observed = max(observed, abs(state))
            count += 1
        check(observed == bound, "bound is attained")
        records.append({"rho": rho, "exact_max": observed})
    check(count == 1024, "four times 256 sign sequences")
    return {"signed_sequences": count, "records": records}


def control_03_minimum_bits_and_finite_violation():
    epsilon, records = F(1, 16), []
    for k in KS:
        rho = 1 - F(1, 2**k)
        feasible = [b for b in range(21) if F(1, 2**b) / (1 - rho) <= epsilon]
        check(bool(feasible) and feasible[0] == 4 + k, "enumerated minimum precision")
        b = feasible[0]
        check(F(1, 2**b) / (1 - rho) == epsilon, "exact admissible limit")
        horizon = 2**k
        bad = affine_power(rho, F(1, 2 ** (b - 1)), horizon)
        check(bad > epsilon, "one fewer bit violates at finite H=2**k")
        good = affine_power(rho, F(1, 2**b), horizon)
        check(good <= epsilon and bad == 2 * good, "qualified finite precision")
        records.append({"k": k, "bits_min": b, "horizon": horizon,
                        "one_bit_short_error": bad, "qualified_error": good})
    return {"records": records, "epsilon": epsilon, "K": 1}


def control_04_memory_horizon():
    records = []
    for k in KS:
        rho, horizon = 1 - F(1, 2**k), 2**k
        retained = rho**horizon
        check(F(1, 4) <= retained <= F(1, 2), "exact memory-horizon interval")
        records.append({"k": k, "horizon": horizon, "retained": retained})
    return {"records": records, "floating_logs_used": False}


def control_05_positive_resolvent():
    records = []
    for n, rho in itertools.product((2, 3, 4), (F(1, 2), F(3, 4), F(7, 8))):
        q, identity = F(1, 3), ident(n)
        pi = [[F(1, n) for _ in range(n)] for _ in range(n)]
        a = scale(rho, add(scale(q, identity), scale(1 - q, pi)))
        expected = add(scale(1 / (1 - rho), pi),
                       scale(1 / (1 - rho * q), subtract(identity, pi)))
        actual = inverse_gauss(subtract(identity, a))
        check(actual == expected, "resolvent/independent elimination")
        check(mm(subtract(identity, a), expected) == identity, "resolvent product")
        d = [F(i + 1, 16) for i in range(n)]
        fixed = mv(actual, d)
        check(vec_add(mv(a, fixed), d) == fixed, "full vector fixed point")
        w, state = [F(1) for _ in range(n)], [F(i + 1, 7) for i in range(n)]
        initial = dot(w, state)
        check(mv(transpose(a), w) == [rho] * n, "exact left eigenvector")
        for t in range(33):
            check(dot(w, state) == geometric(rho, dot(w, d), t, initial),
                  "32-step projected identity")
            state = vec_add(mv(a, state), d)
        records.append({"n": n, "rho": rho, "q": q, "fixed_point": fixed})
    return {"matrix_cases": len(records), "records": records}


def control_06_unobserved_slow_mode():
    gains = []
    for k in KS:
        rho = 1 - F(1, 2**k)
        a = [[rho, F(0)], [F(0), F(0)]]
        resolvent = inverse_gauss(subtract(ident(2), a))
        c = d = [F(0), F(1)]
        check(dot(c, mv(resolvent, d)) == 1, "unobserved slow mode has unit gain")
        check(resolvent[0][0] == 2**k, "hidden direction gain grows")
        gains.append({"k": k, "observed_gain": F(1), "hidden_gain": resolvent[0][0]})
    return {"records": gains}


def control_07_nonnormal_nilpotent():
    records = []
    for length in (2, 8, 32):
        a = [[F(0), F(length)], [F(0), F(0)]]
        check(mm(a, a) == [[F(0)] * 2 for _ in range(2)], "nilpotence")
        resolvent = inverse_gauss(subtract(ident(2), a))
        check(resolvent == add(ident(2), a), "nilpotent inverse")
        gain = max(sum(abs(x) for x in row) for row in resolvent)
        check(gain == 1 + length, "large gain despite zero spectral radius")
        check(mv(a, [F(0), F(1)]) == [F(length), F(0)], "one-step transient")
        records.append({"L": length, "gain_infinity": gain})
    return {"records": records}


def control_08_switching_nilpotents():
    records = []
    for length in (F(3, 2), F(2), F(3)):
        a = [[F(0), length], [F(0), F(0)]]
        b = transpose(a)
        check(mpow(a, 2) == mpow(b, 2) == [[F(0)] * 2 for _ in range(2)],
              "individual versions nilpotent")
        check(mm(b, a) == [[F(0), F(0)], [F(0), length**2]], "ordered cycle")
        state = [F(0), F(1)]
        for cycles in range(1, 11):
            state = mv(b, mv(a, state))
            check(state == [F(0), length ** (2 * cycles)], "switching growth")
        check(state[1] > 1, "ten-cycle divergence witness")
        records.append({"L": length, "cycles": 10, "state": state})
    return {"records": records}


def control_09_signed_false_admission():
    check(F(-2) <= F(3, 4), "incorrect signed admission accepts")
    check(abs(F(-2)) > F(3, 4), "absolute-difference envelope rejects")
    state = F(1)
    for _ in range(10):
        state *= -2
    check(state == 1024, "signed false-admission divergent state")
    records = []
    for magnitude in (F(1, 2), F(3, 4), F(7, 8)):
        rho, constant, alternating = -magnitude, F(0), F(0)
        for t in range(8):
            constant = rho * constant + 1
            alternating = rho * alternating + (-1) ** t
        check(constant == geometric(rho, F(1), 8), "negative-rho constant error")
        check(abs(alternating) == geometric(magnitude, F(1), 8), "alternating worst error")
        check(abs(alternating) > abs(constant), "constant cancellation is not a worst bound")
        records.append({"rho": rho, "constant": constant, "alternating": alternating})
    return {"records": records, "false_admission_state": state}


def control_10_dwell_exact_and_sufficient():
    a = [[F(1, 2), F(2)], [F(0), F(1, 2)]]
    b, u1, u2, q = transpose(a), [F(8), F(1)], [F(1), F(8)], F(3, 4)
    check(all(x <= q * y for x, y in zip(mv(a, u1), u1)), "first weighted contraction")
    check(all(x <= q * y for x, y in zip(mv(b, u2), u2)), "second weighted contraction")
    kappa = max(x / y for x, y in zip(u1, u2))
    check(kappa == max(x / y for x, y in zip(u2, u1)) == 8, "norm-switch cost")
    stable, sufficient, records = [], [], []
    for dwell in range(1, 13):
        powered = mpow(a, dwell)
        closed = scale(F(1, 2**dwell), [[F(1), F(4 * dwell)], [F(0), F(1)]])
        check(powered == closed, "special triangular power")
        cycle = mm(mpow(b, dwell), powered)
        check(cycle == mm(transpose(powered), powered), "symmetric positive cycle")
        gap = subtract(ident(2), cycle)
        leading = gap[0][0]
        determinant = gap[0][0] * gap[1][1] - gap[0][1] * gap[1][0]
        exact = leading > 0 and determinant > 0
        conservative = kappa * q**dwell < 1
        if exact:
            stable.append(dwell)
        if conservative:
            sufficient.append(dwell)
        check(not conservative or exact, "general sufficient condition implies exact case")
        records.append({"L": dwell, "first_minor": leading, "determinant": determinant,
                        "exact_stable": exact, "norm_sufficient": conservative})
    check(stable == list(range(5, 13)), "exact equal-dwell threshold five")
    check(sufficient == list(range(8, 13)), "general sufficient threshold eight")
    return {"exact_threshold": 5, "sufficient_threshold": 8, "records": records}


def control_11_versioned_affine_envelope():
    matrices = ([[F(1, 2), F(2)], [F(0), F(1, 2)]],
                [[F(1, 2), F(0)], [F(2), F(1, 2)]])
    weights = ([F(8), F(1)], [F(1), F(8)])
    centers = [[F(t % 3, 16), -F(t % 4, 32)] for t in range(13)]
    q, dwell, d = F(3, 4), 8, F(1, 64)
    state = [F(1), -F(1)]
    bound = norm(vec_sub(state, centers[0]), weights[0])
    records = []
    for version in range(12):
        a, u, center = matrices[version % 2], weights[version % 2], centers[version]
        start_bound = bound
        for step in range(1, dwell + 1):
            disturbance = [((-1) ** (version + step + i)) * d * u[i] for i in range(2)]
            state = vec_add(center, vec_add(mv(a, vec_sub(state, center)), disturbance))
            inside = geometric(q, d, step, start_bound)
            check(norm(vec_sub(state, center), u) <= inside, "each real affine update")
        following_u, following_center = weights[(version + 1) % 2], centers[version + 1]
        kappa = max(x / y for x, y in zip(u, following_u))
        jump = norm(vec_sub(center, following_center), following_u)
        bound = kappa * geometric(q, d, dwell, start_bound) + jump
        actual = norm(vec_sub(state, following_center), following_u)
        check(actual <= bound, "new-version boundary envelope")
        check(kappa * q**dwell < 1, "qualified dwell contraction")
        records.append({"version": version, "next_actual": actual,
                        "next_bound": bound, "fixed_point_jump": jump})
    return {"versions": 12, "actual_updates": 96, "records": records}


def control_12_changing_norm_hides_growth():
    state, records = F(0), []
    for t in range(21):
        u = F(2**t)
        normalized = abs(state) / u
        check(normalized == F(2, 3) * (1 - F(1, 4**t)), "exact normalized state")
        check(normalized < F(2, 3), "changing norm stays bounded")
        if t:
            check(state > records[-1]["physical"], "physical growth")
        records.append({"t": t, "u": u, "physical": state, "normalized": normalized})
        state = F(1, 2) * state + 2**t
    check(records[-1]["physical"] > 2**19, "large physical coordinate")
    return {"records": records, "uniform_norm_equivalence": False}


def control_13_rectangular_state_map():
    matrix = [[F(1), -F(1)], [F(1, 2), F(1)], [F(0), -F(2)]]
    old_u, new_u = [F(2), F(1)], [F(1), F(2), F(4)]
    old_center, new_center = [F(1), -F(1)], [F(0), F(1), -F(1, 2)]
    kappa = max(sum(abs(x) * u for x, u in zip(row, old_u)) / v
                for row, v in zip(matrix, new_u))
    jump = norm(vec_sub(mv(matrix, old_center), new_center), new_u)
    delta, error_radius = F(1, 8), F(1, 3)
    mapping_error = [-delta * new_u[0], delta * new_u[1], -delta * new_u[2]]
    check(norm(mapping_error, new_u) == delta, "explicit map error")
    observed_operator_norm, count = F(0), 0
    for signs in itertools.product((-1, 0, 1), repeat=2):
        direction = [s * u for s, u in zip(signs, old_u)]
        observed_operator_norm = max(observed_operator_norm, norm(mv(matrix, direction), new_u))
        old_state = vec_add(old_center, [error_radius * x for x in direction])
        new_state = vec_add(mv(matrix, old_state), mapping_error)
        actual = norm(vec_sub(new_state, new_center), new_u)
        check(actual <= kappa * error_radius + jump + delta, "rectangular transition bound")
        count += 1
    check(count == 9 and observed_operator_norm == kappa == 3, "nine-grid exact induced norm")
    return {"grid_points": 9, "corners": 4, "matrix": matrix, "kappa": kappa,
            "jump": jump, "delta": delta, "bound": kappa * error_radius + jump + delta}


def control_14_critical_boundary_and_bit_cap():
    records = []
    for rho in (F(1), F(3, 2)):
        check(not 0 <= rho < 1, "critical or unstable value fails contraction gate")
        state = F(0)
        for t in range(17):
            expected = F(t, 16) if rho == 1 else geometric(rho, F(1, 16), t)
            check(state == expected, "finite critical-boundary dynamics")
            state = rho * state + F(1, 16)
        records.append({"rho": rho, "state_at_16": expected})
    cap, epsilon, insufficient = 8, F(1, 16), []
    for k in KS:
        rho = 1 - F(1, 2**k)
        feasible = F(1, 2**cap) / (1 - rho) <= epsilon
        check(feasible == (k <= 4), "fixed bit cap admits only the precise subset")
        if not feasible:
            error = affine_power(rho, F(1, 2**cap), 2**k)
            check(error > epsilon, "insufficient cap has a finite violation")
            insufficient.append(k)
    check(affine_power(F(7, 8), F(0), 100) == 0, "K=0 permits b=0")
    return {"boundary_records": records, "bit_cap": cap, "insufficient_k": insufficient}


def control_15_minimum_recovery_steps():
    records = []
    for rho, expected in ((F(1, 2), 4), (F(3, 4), 10), (F(7, 8), 21)):
        state, steps = F(1), 0
        while state > F(1, 16):
            state *= rho
            steps += 1
        check(steps == expected, "exact minimum recovery steps")
        check(rho**steps <= F(1, 16) < rho ** (steps - 1), "minimality on both sides")
        records.append({"rho": rho, "steps": steps, "retained": state})
    return {"records": records}


CONTROLS = (control_01_geometric_stepwise, control_02_all_signed_disturbances,
            control_03_minimum_bits_and_finite_violation, control_04_memory_horizon,
            control_05_positive_resolvent, control_06_unobserved_slow_mode,
            control_07_nonnormal_nilpotent, control_08_switching_nilpotents,
            control_09_signed_false_admission, control_10_dwell_exact_and_sufficient,
            control_11_versioned_affine_envelope, control_12_changing_norm_hides_growth,
            control_13_rectangular_state_map, control_14_critical_boundary_and_bit_cap,
            control_15_minimum_recovery_steps)


def encode(value):
    if isinstance(value, F):
        if max(value.numerator.bit_length(), value.denominator.bit_length()) > 2048:
            return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator)}
        return [str(value.numerator), str(value.denominator)]
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(x) for x in value]
    return value


def write_new(path, document):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(encode(document), stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).resolve()
    directory = source.parent
    before = {name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
              for name in (source.name, "PROTOCOL.json", "CIRCUIT_MEMORY_COMMUNICATION_ZH.md")}
    protocol = json.loads((directory / "PROTOCOL.json").read_text())
    if protocol["groups"] != 15 or protocol["automatic_retries"] != 0:
        raise ValueError("frozen protocol mismatch")
    resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024**2, 4 * 1024**2))
    signal.alarm(30)
    started = time.perf_counter_ns()
    cpu_started = time.process_time_ns()
    write_new(output / "STARTED.json", {"source_sha256": before, "attempt": 1,
                                        "source_controls": len(CONTROLS), "pid": __import__("os").getpid()})
    records = []
    for number, control in enumerate(CONTROLS, 1):
        assertions_before = ASSERTIONS
        tick = time.perf_counter_ns()
        record = {"number": number, "name": control.__name__}
        try:
            record["result"] = control()
            record["passed"] = True
        except Exception:
            record["passed"] = False
            record["error"] = traceback.format_exc()
        record["assertions"] = ASSERTIONS - assertions_before
        record["wall_ns"] = time.perf_counter_ns() - tick
        write_new(output / ("group_%02d.json" % number), record)
        records.append(record)
        print(json.dumps({k: record[k] for k in ("number", "name", "passed", "assertions", "wall_ns")}), flush=True)
    after = {name: hashlib.sha256((directory / name).read_bytes()).hexdigest() for name in before}
    report = {"schema": "hepta.circuit-memory-switching.fraction-controls.v1",
              "passed": all(r["passed"] for r in records) and before == after,
              "groups": len(records), "groups_passed": sum(r["passed"] for r in records),
              "assertions": ASSERTIONS, "source_before": before, "source_after": after,
              "source_unchanged": before == after, "wall_ns": time.perf_counter_ns() - started,
              "cpu_ns": time.process_time_ns() - cpu_started,
              "maxrss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "maxrss_unit": "KiB on this required Linux execution profile",
              "python": sys.version, "limits": protocol["limits"], "attempts": 1,
              "model_runs": 0, "training_runs": 0, "native_compilations": 0,
              "network_calls": 0, "experiments_reproducing_external_papers": 0,
              "records": records}
    write_new(output / "RESULTS.json", report)
    signal.alarm(0)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
