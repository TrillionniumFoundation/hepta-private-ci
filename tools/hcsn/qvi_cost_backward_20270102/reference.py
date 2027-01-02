"""Independent nominal-real Fraction reference; never imports candidate code."""
import csv
import json
import math
import sys
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path

SIZE, ACTIVE, AGE, ESCAPE = 49, 40, 8, 48
DT, DX, DIFFUSION, MU, RESET = F(1, 80), F(1, 20), F(1, 32), F(-1, 2), F(1, 5)
MATRICES = [
    ("center", F(-1, 4), F(0)), ("speed_plus", F(-2, 5), F(3, 5)),
    ("speed_minus", F(-3, 50), F(-3, 5)), ("lower", F(-9, 20), F(0)),
    ("upper", F(-1, 20), F(0)), ("b3_knot", F(-9, 40), F(0)),
    ("new_frame", F(-23, 100), F(2, 5)),
]
def basis(index):
    return [F(int(i == index)) for i in range(SIZE)]
def mixed():
    p = [F(0)] * SIZE
    for index, weight in [(0, F(1, 8)), (39, F(1, 8)), (40, F(1, 4)), (47, F(1, 4)), (48, F(1, 4))]:
        p[index] = weight
    return p
CASES = [
    ("a0_short", F(-1, 4), [F(0)] * 4, F(3, 4), basis(0)),
    ("q0_short", F(-1, 4), [F(0)] * 4, F(3, 4), basis(40)),
    ("mixed_short", F(-1, 4), [F(0)] * 4, F(3, 4), mixed()),
    ("moving_mix", F(-1, 4), [F(1, 5), F(-1, 5), F(2, 5), F(-2, 5)] * 2, F(3, 4), mixed()),
    ("hit_release", F(-1, 20), [F(0)] * 13, F(3, 4), basis(0)),
    ("long80", F(-1, 20), [F(0)] * 80, F(1), basis(0)),
    ("terminal_only", F(-1, 4), [], F(1), mixed()),
]
def matrix(boundary, velocity):
    right = DIFFUSION / DX**2 + (MU-velocity)/(2*DX)
    left = DIFFUSION / DX**2 - (MU-velocity)/(2*DX)
    kill = 2*DIFFUSION/DX**2
    columns = [{} for _ in range(SIZE)]
    for j in range(ACTIVE):
        outgoing = (right if j < 39 else kill) + (left if j else kill)
        columns[j] = {j: 1-DT*outgoing, j+1 if j < 39 else ESCAPE: DT*(right if j < 39 else kill)}
        columns[j][j-1 if j else 47] = DT*(left if j else kill)
    new_boundary = boundary + DT*velocity
    coordinate = (RESET-new_boundary)/DX-F(1, 2)
    base = coordinate.numerator // coordinate.denominator
    t = coordinate-base
    weights = [(1-t)**3/6, (3*t**3-6*t*t+4)/6, (-3*t**3+3*t*t+3*t+1)/6, t**3/6]
    columns[40] = {base-1+j: w for j, w in enumerate(weights) if w}
    for k in range(1, AGE):
        columns[40+k] = {40+k-1: F(1)}
    columns[ESCAPE] = {ESCAPE: F(1)}
    assert all(sum(c.values()) == 1 and min(c.values()) >= 0 for c in columns)
    return columns, new_boundary
def running(n, s):
    return F((s % 7-3)*(n+1), 64)
def fee(n, source, target):
    return F(n+2, 8) if (source, target) == (0, 47) else F(-(n+1), 16) if (source, target) == (39, 48) else F(0)
def terminal():
    return [F(i*3 % 11-5, 16) for i in range(SIZE)]
def exact_cost(kernels, initial, beta):
    u = terminal()
    for n in reversed(range(len(kernels))):
        u = [running(n, s)+beta*sum(p*(u[t]+fee(n, s, t)) for t, p in kernels[n][s].items()) for s in range(SIZE)]
    mass, value, hits, escaped = initial[:], F(0), F(0), F(0)
    for n, columns in enumerate(kernels):
        value += beta**n*sum(p*running(n, s) for s, p in enumerate(mass))
        after = [F(0)]*SIZE
        for s, p0 in enumerate(mass):
            for t, p in columns[s].items():
                transfer = p0*p
                after[t] += transfer
                value += beta**(n+1)*transfer*fee(n, s, t)
                hits += transfer if (s, t) == (0, 47) else 0
                escaped += transfer if (s, t) == (39, 48) else 0
        mass = after
    value += beta**len(kernels)*sum(p*g for p, g in zip(mass, terminal()))
    return u, mass, value, hits, escaped
def enumerate_paths(kernels, initial, beta, end_paid=True):
    nodes, leaves, total = 0, 0, F(0)
    def visit(n, state, probability, accumulated):
        nonlocal nodes, leaves, total
        nodes += 1
        if nodes > 20000:
            raise RuntimeError("path enumeration work bound")
        if n == len(kernels):
            leaves += 1
            total += probability*(accumulated+beta**n*terminal()[state])
            return
        current = accumulated+beta**n*running(n, state)
        for target, p in kernels[n][state].items():
            visit(n+1, target, probability*p, current+beta**(n+int(end_paid))*fee(n, state, target))
    for state, p in enumerate(initial):
        if p:
            visit(0, state, p, F(0))
    return total, nodes, leaves
def reach(columns, initial_support, steps):
    current, first = {(0, s) for s in initial_support}, 0
    for n in range(1, steps+1):
        current = {(count+int((s, t) == (0, 47)), t) for count, s in current for t, p in columns[s].items() if p}
        if not first and any(count for count, _ in current):
            first = n
    return first, max(count for count, _ in current)

def main(root):
    records = []
    def check(name, condition, error=0.0):
        records.append({"check": name, "passed": bool(condition), "absolute_error": error})
    def near(name, observed, expected):
        a, b = float(observed), float(expected)
        error = abs(a-b)
        check(name, math.isfinite(a) and math.isfinite(b) and error <= 2e-12*(1+abs(a)+abs(b)), error)
    def rows(name):
        with (root/name).open(newline="") as f:
            return list(csv.DictReader(f))
    observed = rows("columns.csv")
    indexed = {(r["case"], int(r["source"]), int(r["target"])): r for r in observed}
    check("column_count_and_unique", len(observed) == len(indexed) == 7*49*49)
    for name, b, v in MATRICES:
        columns, _ = matrix(b, v)
        for source in range(SIZE):
            maximum, passed = 0.0, True
            for target in range(SIZE):
                row = indexed[(name, source, target)]
                reference = [columns[source].get(target, F(0)), columns[source].get(47, F(0)) if source == 0 else F(0), columns[source].get(48, F(0)) if source != 48 else F(0)]
                for key, expected in zip(["probability", "lower_mark", "escape_mark"], reference):
                    actual, exact = float(row[key]), float(expected)
                    error = abs(actual-exact)
                    maximum = max(maximum, error)
                    passed &= math.isfinite(actual) and error <= 2e-12*(1+abs(actual)+abs(exact))
            check(f"{name}_independent_column_{source}", passed, maximum)
    cost_rows = rows("costs.csv")
    costs = {r["case"]: r for r in cost_rows}
    check("cost_case_set", set(costs) == {c[0] for c in CASES} and len(cost_rows) == 7)
    native_vectors = rows("vectors.csv")
    saved = {(r["case"], r["kind"], int(r["index"])): r["value"] for r in native_vectors}
    check("vector_count_and_unique", len(saved) == len(native_vectors) == 7*2*49)
    path_records = []
    for name, b, velocities, beta, initial in CASES:
        kernels = []
        for v in velocities:
            kernel, b = matrix(b, v)
            kernels.append(kernel)
        u, mass, value, hits, escaped = exact_cost(kernels, initial, beta)
        check(f"{name}_exact_forward_backward", value == sum(p*x for p, x in zip(initial, u)))
        check(f"{name}_horizon", int(costs[name]["steps"]) == len(velocities))
        for key, expected in [("forward", value), ("backward", value), ("lower_hits", hits), ("escape_entries", escaped)]:
            near(f"{name}_{key}", costs[name][key], expected)
        for kind, vector in [("u0", u), ("final_mass", mass)]:
            for i, value_i in enumerate(vector):
                near(f"{name}_{kind}_{i}", saved[(name, kind, i)], value_i)
        if len(kernels) == 4:
            enumerated, nodes, leaves = enumerate_paths(kernels, initial, beta)
            check(f"{name}_path_enumeration", enumerated == value)
            path_records.append({"case": name, "nodes": nodes, "leaves": leaves, "cost_exact": str(enumerated)})
            if name == "a0_short":
                wrong_clock, _, _ = enumerate_paths(kernels, initial, beta, end_paid=False)
                check("wrong_event_clock_detected", wrong_clock > value)
    scalars = {r["case"]: r["value"] for r in rows("scalars.csv")}
    with localcontext() as ctx:
        ctx.prec = 120
        k = 4*Decimal(5).sqrt()-8
        def psi(y):
            h = (-k*y).exp()
            return h*(2-h)
        delta = (-Decimal(1)/20).exp()
        amp = (1-delta)/(1-delta*psi(Decimal(9)/20))
        legacy = (-Decimal(1)/320).exp()*amp*psi(Decimal(9)/20)
        avg = sum(Decimal(w)*psi(Decimal(a)/b) for a, b, w in [(3, 8, 1), (17, 40, 23), (19, 40, 23), (21, 40, 1)])/48
        paired = (-Decimal(1)/160).exp()*amp*avg
        for name, val in [("q0_legacy", legacy), ("q0_matched", paired), ("q0_residual", legacy-paired)]:
            near(name, scalars[name], val)
        check("strict_q0_counterexample", legacy > paired and Decimal(scalars["q0_residual"]) > 0)
    near("escape_one_step", scalars["escape_one_step"], F(5, 16))
    fast, _ = matrix(F(-1, 20), F(0))
    expected_reach = {"fifo_repeat": reach(fast, {47}, 20)[0], "first_active": reach(fast, {0}, 80)[0],
                      "first_reset": reach(fast, set(fast[40]), 80)[0], "max_events80": reach(fast, {0}, 80)[1]}
    check("exact_support_clock", expected_reach == {"fifo_repeat": 12, "first_active": 1, "first_reset": 4, "max_events80": 7})
    for name, expected in expected_reach.items():
        check(name, int(scalars[name]) == expected)
    native_checks = rows("checks.csv")
    summary = json.loads((root/"NATIVE_SUMMARY.json").read_text())
    check("native_checks_complete", len(native_checks) == len({r["check"] for r in native_checks}) == 734 and all(r["passed"] == "true" for r in native_checks))
    check("native_summary_complete", summary["checks"] == 734 and summary["failed"] == 0 and summary["phase_observation_calls"] == 49
          and summary["law_attempts"] == 6493 and summary["law_successes"] == 6491 and summary["cell_updates"] == 51928
          and summary["scope"] == "conditional-frozen-single-cell-path-cost" and summary["feedback_bellman_solves"] == summary["parameter_gradients"] == 0)
    result = {"schema": "qvi_cost_reference_v1", "reference": "nominal-real Fraction plus Decimal120; independent matrices and exact short paths",
              "checks": len(records), "failed": sum(not r["passed"] for r in records), "path_enumerations": path_records, "records": records}
    with (root/"REFERENCE_RESULT.json").open("x") as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write("\n")
    if result["failed"]:
        raise SystemExit("independent reference failed; retain all records")
if __name__ == "__main__":
    main(Path(sys.argv[1]))
