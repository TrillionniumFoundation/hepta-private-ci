"""Exact rational circuit-gain certificates and counterexamples; no ML imports."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import resource
import time

HERE = Path(__file__).resolve().parent
SOURCES = ("certificate_study.py", "PROTOCOL.json", "CERTIFICATE.zh-CN.md")


def enc(value):
    if isinstance(value, F):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {str(k): enc(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [enc(v) for v in value]
    return value


def dot(a, b):
    return sum((x * y for x, y in zip(a, b, strict=True)), F(0))


def mv(a, v):
    return [dot(row, v) for row in a]


def eye(n):
    return [[F(i == j) for j in range(n)] for i in range(n)]


def mm(a, b):
    return [[dot(row, col) for col in zip(*b, strict=True)] for row in a]


def inverse(a):
    n = len(a)
    rows = [list(row) + unit for row, unit in zip(a, eye(n), strict=True)]
    for column in range(n):
        pivot = next(index for index in range(column, n) if rows[index][column])
        rows[column], rows[pivot] = rows[pivot], rows[column]
        factor = rows[column][column]
        rows[column] = [x / factor for x in rows[column]]
        for index in range(n):
            if index != column:
                factor = rows[index][column]
                rows[index] = [x - factor * y for x, y in zip(rows[index], rows[column], strict=True)]
    result = [row[n:] for row in rows]
    assert mm(a, result) == eye(n) == mm(result, a)
    return result


def certificate(a, v, q):
    assert len(a) == len(v) and all(len(row) == len(v) for row in a)
    assert all(x >= 0 for row in a for x in row)
    assert all(x > 0 for x in v) and F(0) <= q < 1
    av = mv(a, v)
    slack = [q * x - y for x, y in zip(v, av, strict=True)]
    assert all(x >= 0 for x in slack)
    return dict(matrix=a, weights=v, q=q, row_slack=slack, weight_condition=max(v) / min(v))


def append_cell(a, b, c, d):
    n = len(a)
    assert len(b) == len(c) == n
    assert all(x >= 0 for row in a for x in row) and all(x >= 0 for x in [*b, *c, d])
    resolvent = inverse([[F(i == j) - a[i][j] for j in range(n)] for i in range(n)])
    w = mv(resolvent, [F(1)] * n)
    assert all(x > 0 for x in w)
    certificate(a, w, max(x / y for x, y in zip(mv(a, w), w, strict=True)))
    r = mv(resolvent, b)
    assert all(x >= 0 for x in r)
    margin = 1 - d - dot(c, r)
    enlarged = [row + [entry] for row, entry in zip(a, b, strict=True)] + [c + [d]]
    report = dict(matrix=enlarged, resolvent=resolvent, response=r, base_witness=w, margin=margin)
    if margin <= 0:
        return dict(**report, accepted=False, reason="nonnegative gain matrix does not satisfy the strict closed-loop condition")
    epsilon = margin / (2 * (1 + dot(c, w)))
    v = [x + epsilon * y for x, y in zip(r, w, strict=True)] + [F(1)]
    q = max(x / y for x, y in zip(mv(enlarged, v), v, strict=True))
    return dict(**report, accepted=True, epsilon=epsilon, witness=certificate(enlarged, v, q))


def retain_common_weights(a, v, q, b, c, d):
    certificate(a, v, q)
    assert 0 <= d < q and all(x >= 0 for x in b + c)
    slack = [q * x - y for x, y in zip(v, mv(a, v), strict=True)]
    upper = min((room / gain for room, gain in zip(slack, b, strict=True) if gain), default=None)
    lower = dot(c, v) / (q - d)
    if upper is not None and (upper <= 0 or upper < lower):
        return dict(accepted=False, lower=lower, upper=upper)
    z = lower + 1 if upper is None else (lower + upper) / 2
    assert z > 0
    enlarged = [row + [entry] for row, entry in zip(a, b, strict=True)] + [c + [d]]
    return dict(accepted=True, lower=lower, upper=upper, appended_weight=z,
                witness=certificate(enlarged, v + [z], q))


def norm(value, weights):
    return max(abs(x) / y for x, y in zip(value, weights, strict=True))


def stale_envelope(a, v, q, delay, disturbance, horizon=64):
    certificate(a, v, q)
    assert isinstance(delay, int) and not isinstance(delay, bool) and delay >= 0 and disturbance >= 0
    history = [v.copy() for _ in range(delay + 1)]
    floor = disturbance / (1 - q)
    rows = [dict(t=0, state=v.copy(), history_norm=F(1), bound=floor + max(F(0), 1 - floor))]
    for t in range(1, horizon + 1):
        maxima = [max(row[j] for row in history[-delay - 1:]) for j in range(len(v))]
        next_value = [x + disturbance * y for x, y in zip(mv(a, maxima), v, strict=True)]
        history.append(next_value)
        observed = max(norm(row, v) for row in history[-delay - 1:])
        bound = floor + q ** (t // (delay + 1)) * max(F(0), 1 - floor)
        assert observed <= bound
        rows.append(dict(t=t, state=next_value, history_norm=observed, bound=bound))
    return dict(delay=delay, disturbance=disturbance, floor=floor, horizon=horizon, rows=rows)


def ordered_product(sequence, dimension):
    result = eye(dimension)
    for a in sequence:
        result = mm(a, result)
    return result


def study():
    a = [[F(1, 4), F(1, 8)], [F(1, 8), F(1, 4)]]
    b, c, d = [F(1, 4), F(1, 8)], [F(1, 4), F(1, 8)], F(1, 4)
    safe = append_cell(a, b, c, d)
    assert safe["margin"] == F(22, 35)
    assert safe["witness"]["weights"] == [F(24, 35), F(19, 35), F(1)]
    assert safe["witness"]["q"] == F(137, 192)
    common = retain_common_weights(a, [F(1), F(1)], F(3, 4), b, c, d)
    assert common["appended_weight"] == F(9, 8)
    rejected_common = retain_common_weights(a, [F(1), F(1)], F(3, 4),
                                            [F(2), F(2)], [F(1), F(1)], F(1, 4))
    assert not rejected_common["accepted"]
    unsafe = append_cell([[F(1, 2)]], [F(3, 4)], [F(3, 4)], F(1, 2))
    assert not unsafe["accepted"] and unsafe["margin"] == -F(5, 8)
    local_growth, value = [], [F(1), F(1)]
    for t in range(33):
        assert value == [F(5, 4)**t] * 2
        local_growth.append(dict(t=t, state=value.copy()))
        value = mv(unsafe["matrix"], value)

    first = [[F(1, 2), F(1)], [F(0), F(1, 2)]]
    second = [[F(1, 2), F(0)], [F(1), F(1, 2)]]
    individual = [certificate(first, [F(4), F(1)], F(3, 4)),
                  certificate(second, [F(1), F(4)], F(3, 4))]
    product = mm(second, first)
    initial, value, switching = [F(1), F(2)], [F(1), F(2)], []
    for cycles in range(33):
        lower = [F(5, 4)**cycles * x for x in initial]
        assert all(x >= y for x, y in zip(value, lower, strict=True))
        switching.append(dict(cycles=cycles, state=value.copy(), growing_lower_bound=lower))
        value = mv(product, value)

    alternative = [
        [[F(9, 20), F(9, 10)], [F(0), F(0)]],
        [[F(0), F(0)], [F(9, 10), F(9, 20)]],
    ]
    column_sums = [[sum(column, F(0)) for column in zip(*m, strict=True)] for m in alternative]
    assert max(x for row in column_sums for x in row) == F(9, 10)
    alternative_norm = dict(matrices=alternative, column_sums=column_sums, uniform_l1_q=F(9, 10),
                            minimum_common_weighted_infinity_q=F(27, 20),
                            note="A common weighted-infinity contraction is sufficient, not necessary for arbitrary-switching stability.")

    n = 8
    dag = [[F(2) if j == i + 1 else F(0) for j in range(n)] for i in range(n)]
    weights = [F(4)**(n - i - 1) for i in range(n)]
    dag_certificate = certificate(dag, weights, F(1, 2))
    assert ordered_product([dag] * 8, n) == [[F(0)] * n for _ in range(n)]
    dag_initial = [F(0)] * 7 + [F(1)]
    dag_output = mv(ordered_product([dag] * 7, n), dag_initial)
    assert dag_output[0] == F(128) == F(1, 2)**7 * weights[0]

    old = [[F(1, 2), F(49, 100)], [F(49, 100), F(1, 2)]]
    new = [[F(1, 2), F(51, 100)], [F(51, 100), F(1, 2)]]
    assert mv(old, [F(1), F(1)]) == [F(99, 100)] * 2
    assert mv(new, [F(1), F(1)]) == [F(101, 100)] * 2
    edit_squared = sum(((new[i][j] - old[i][j])**2 for i in range(2) for j in range(2)), F(0))
    assert edit_squared == F(1, 1250)

    witness = safe["witness"]
    delay_checks = [stale_envelope(witness["matrix"], witness["weights"], witness["q"], delay, eps)
                    for delay in (0, 1, 3, 7) for eps in (F(0), F(1, 1024))]
    zero_q = stale_envelope([[F(0)]], [F(1)], F(0), 3, F(1, 1024), horizon=8)
    matrices = [first if t % 2 == 0 else second for t in range(24)]
    disturbances = [[F(1, 100), F(1, 200)] for _ in matrices]
    trajectory, finite_horizon = initial.copy(), []
    for t in range(25):
        closed = mv(ordered_product(matrices[:t], 2), initial)
        for s in range(t):
            term = mv(ordered_product(matrices[s + 1:t], 2), disturbances[s])
            closed = [x + y for x, y in zip(closed, term, strict=True)]
        assert trajectory == closed
        finite_horizon.append(dict(t=t, iterative=trajectory.copy(), product_formula=closed))
        if t < 24:
            trajectory = [x + y for x, y in zip(mv(matrices[t], trajectory), disturbances[t], strict=True)]
    stale_forever = [dict(t=t, scalar=F(1) if t == 0 else F(1, 2)) for t in range(65)]
    return dict(safe_append=safe, common_weight_append=common, rejected_common_append=rejected_common,
                locally_stable_cells_unsafe_loop=unsafe, local_growth=local_growth,
                separately_contracting_versions=individual, switch_product=product, switching_growth=switching,
                alternative_norm_stable_switching=alternative_norm,
                acyclic_certificate=dag_certificate, acyclic_output=dag_output,
                small_edit=dict(old=old, new=new, edit_frobenius_squared=edit_squared),
                bounded_delay_checks=delay_checks, zero_q_boundary=zero_q, finite_horizon_identity=finite_horizon,
                permanently_stale_scalar=stale_forever,
                counts=dict(bounded_delay_scenarios=8, bounded_delay_prefix_inequalities=520,
                            zero_q_prefix_inequalities=9, switching_cycle_checks=33, local_growth_prefix_checks=33,
                            finite_horizon_vector_equalities=25, fits=0, provider_calls=0, backward_calls=0),
                claim="Exact conditional certificates and finite counterexamples; no measured Hepta gain bounds or task-quality proof.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    identities = {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in SOURCES}
    start, cpu = time.perf_counter(), time.process_time()
    result = study()
    assert identities == {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in SOURCES}
    (args.output / "RESULTS.json").write_text(json.dumps(enc(result), indent=2, allow_nan=False) + "\n")
    receipt = dict(source_commit=args.source_commit, sources=identities, ended_utc=datetime.now(timezone.utc).isoformat(),
                   wall_seconds=time.perf_counter() - start, cpu_seconds=time.process_time() - cpu,
                   max_rss_platform_units=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                   complete=True, counts=result["counts"])
    (args.output / "EXECUTION.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
