"""Independent exact generator enumeration for the stochastic feedback bound."""
import hashlib
import json
from pathlib import Path
import time
from fractions import Fraction as F

from gate import compile_margin, table_bounds


def configurations():
    return [
        ("independent_two", [F(1, 5), F(1, 3)],
         [[0, 0], [0, 0]], [F(1, 2), F(2, 3)], [1, 1]),
        ("weak_cycle_four", [F(1, 10)]*4,
         [[F(1, 10) if j == (i+1) % 4 else 0 for j in range(4)]
          for i in range(4)], [F(1, 2)]*4, [1]*4),
        ("asymmetric_star_three", [F(1, 10)]*3,
         [[0, F(1, 40), F(1, 40)], [F(9, 20), 0, 0],
          [F(9, 20), 0, 0]], [F(1, 2)]*3, [2, 1, 1]),
        ("inhibitory_cycle_three", [F(7, 10)]*3,
         [[0, F(-1, 5), 0], [0, 0, F(-1, 5)], [F(-1, 5), 0, 0]],
         [F(1, 2)]*3, [1]*3),
        ("strong_cycle_two", [0, 0], [[0, F(9, 10)], [F(9, 10), 0]],
         [F(1, 10)]*2, [1, 1]),
    ]


def hazards(base, edges):
    n = len(base)
    return [[base[i] + sum(edges[i][j]*((s >> j) & 1)
             for j in range(n)) for s in range(2**n)] for i in range(n)]


def add(events, target, source, rate):
    if target != source and rate:
        events[target] = events.get(target, F(0)) + rate


def single_events(state, table, recovery):
    events = {}
    for i, rho in enumerate(recovery):
        bit = 1 << i
        if state & bit:
            add(events, state & ~bit, state, table[i][state])
        else:
            add(events, state | bit, state, rho)
    return events


def coupled_events(left, right, first, second, recovery):
    """Construct common-clock events, independently of the margin calculation."""
    events, source = {}, (left, right)
    for i, rho in enumerate(recovery):
        bit = 1 << i
        add(events, (left | bit, right | bit), source, rho)
        a = first[i][left] if left & bit else F(0)
        b = second[i][right] if right & bit else F(0)
        shared = min(a, b)
        add(events, (left & ~bit, right & ~bit), source, shared)
        add(events, (left & ~bit, right), source, a-shared)
        add(events, (left, right & ~bit), source, b-shared)
    return events


def marginal(events, source, component):
    result = {}
    for target, rate in events.items():
        add(result, target[component], source[component], rate)
    return result


def distance(left, right, weights):
    return sum(w for i, w in enumerate(weights) if (left ^ right) & (1 << i))


def drift(events, source, weights):
    before = distance(*source, weights)
    return sum(rate*(distance(*target, weights)-before)
               for target, rate in events.items())


def main():
    started = time.perf_counter()
    records, failures, checks = [], [], 0
    wrong_row_violations, perturbation_pairs = [], 0
    for name, base, edges, recovery, weights in configurations():
        table = hazards(base, edges)
        low, high, influence = table_bounds(table)
        gate = compile_margin(recovery, low, high, influence, weights)
        n, max_slack = len(base), None
        for left in range(2**n):
            for right in range(2**n):
                source = left, right
                events = coupled_events(left, right, table, table, recovery)
                checks += 4
                if marginal(events, source, 0) != single_events(left, table, recovery):
                    failures.append((name, source, "left marginal"))
                if marginal(events, source, 1) != single_events(right, table, recovery):
                    failures.append((name, source, "right marginal"))
                slack = drift(events, source, weights) + gate["gamma"]*distance(*source, weights)
                max_slack = slack if max_slack is None else max(max_slack, slack)
                if slack > 0:
                    failures.append((name, source, "weighted contraction"))
                count_difference = sum(abs(((left >> i) & 1)*table[i][left]
                    - ((right >> i) & 1)*table[i][right]) for i in range(n))
                if count_difference > gate["count_gain"]*distance(*source, weights):
                    failures.append((name, source, "count gain"))
                if name == "asymmetric_star_three":
                    ones = [1]*n
                    wrong_gamma = min(recovery[i]+low[i]-sum(influence[i]) for i in range(n))
                    error = drift(events, source, ones) + wrong_gamma*distance(*source, ones)
                    if error > 0:
                        wrong_row_violations.append(dict(pair=source, violation=error,
                            true_drift=drift(events, source, ones), wrong_gamma=wrong_gamma))
                    eps = [F(1, 100), F(2, 100), F(3, 100)]
                    edited = [[value+eps[i] for value in row] for i, row in enumerate(table)]
                    varied = coupled_events(left, right, table, edited, recovery)
                    perturbation_pairs += 1
                    checks += 3
                    bound = -gate["gamma"]*distance(*source, weights) + sum(w*e for w, e in zip(weights, eps))
                    if drift(varied, source, weights) > bound:
                        failures.append((name, source, "parameter perturbation"))
                    if marginal(varied, source, 0) != single_events(left, table, recovery):
                        failures.append((name, source, "edited left marginal"))
                    if marginal(varied, source, 1) != single_events(right, edited, recovery):
                        failures.append((name, source, "edited right marginal"))
        records.append(dict(name=name, cells=n, paired_states=4**n, base=base,
            signed_influences=edges, hazard_table=table, recovery=recovery,
            exact_bounds=dict(lower=low, upper=high, influence=influence),
            gate=gate, maximum_drift_slack=max_slack))
    checks += 3
    if not wrong_row_violations:
        failures.append("wrong row sum negative control not detected")
    if [r["gate"]["admitted"] for r in records] != [True, True, True, True, False]:
        failures.append("declared sufficient-margin pattern changed")
    if perturbation_pairs != 64:
        failures.append("perturbation coverage changed")
    here = Path(__file__).resolve().parent
    result = dict(schema="hepta.feedback-contraction.qualification.v1", checks=checks,
        failed=len(failures), all_checks_passed=not failures, failures=failures,
        profiles=records, paired_states=sum(r["paired_states"] for r in records),
        perturbation_paired_states=perturbation_pairs,
        wrong_unweighted_row_sum_counterexamples=wrong_row_violations,
        source_sha256={name: hashlib.sha256((here/name).read_bytes()).hexdigest()
                       for name in ("PROTOCOL.json", "gate.py", "qualify.py")},
        elapsed_seconds=time.perf_counter()-started,
        arithmetic="Exact rational throughout; no numerical tolerance",
        limits="Finite joint readiness law and supplied influence bounds; no semantic quality or native execution")
    path = here / "RESULTS.local.v1.json"
    path.write_text(json.dumps(result, indent=2, default=str)+"\n")
    print(json.dumps({k:result[k] for k in ("checks", "failed", "all_checks_passed", "paired_states", "perturbation_paired_states", "elapsed_seconds")}))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
