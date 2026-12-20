"""Frozen independent lattice/LP/path checks; append immutable attempt evidence."""

import argparse
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import hashlib
import importlib.metadata
import itertools
import json
from pathlib import Path
import platform
import subprocess
import time
import traceback

from full_alphabet_tv import Action, TVRow, extreme, quality_control, reserve_admitted

ROOT = Path(__file__).resolve().parent


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(obj):
    return (json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()


def persist_index(path, records):
    data = encoded({"schema": "hepta.research.full-alphabet-tv.attempts.v1", "attempts": records})
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(data)
    temporary.replace(path)


def lp_check(row, values, objective, expected, tolerance):
    import numpy as np
    from scipy.optimize import linprog

    n, p = len(values), np.array([float(x) for x in row.nominal])
    sign = 1 if objective == "min" else -1
    cost = np.r_[sign * np.array(values, dtype=float), np.zeros(n)]
    matrix = np.vstack([np.c_[np.eye(n), -np.eye(n)], np.c_[-np.eye(n), -np.eye(n)],
                        np.r_[np.zeros(n), np.ones(n)]])
    bound = np.r_[p, -p, 2 * float(row.radius)]
    result = linprog(cost, A_ub=matrix, b_ub=bound, A_eq=[np.r_[np.ones(n), np.zeros(n)]],
                     b_eq=[1.], bounds=[(0, None) if i in row.allowed else (0, 0) for i in range(n)] + [(0, None)] * n,
                     method="highs-ds", options={"primal_feasibility_tolerance": tolerance, "dual_feasibility_tolerance": tolerance})
    record = {"p": list(map(str, row.nominal)), "allowed": row.allowed, "radius": str(row.radius),
              "values": values, "objective": objective, "status": int(result.status), "message": result.message}
    if result.success:
        q = result.x[:n]
        dual = float(bound @ result.ineqlin.marginals + result.eqlin.marginals[0])
        record.update(q=q.tolist(), objective_error=abs(sign * float(result.fun) - float(expected)),
                      duality_gap=abs(float(result.fun) - dual),
                      feasibility_error=max(abs(float(q.sum()) - 1), max(float(-q.min()), 0),
                                            max(float(np.abs(q - p).sum() / 2) - float(row.radius), 0),
                                            max([abs(float(q[i])) for i in range(n) if i not in row.allowed] or [0.])))
    return record


def run_grid(protocol, output):
    spec = protocol["grid"]
    denominator, n = spec["denominator"], spec["alphabet_size"]
    counts = [x for x in itertools.product(range(denominator + 1), repeat=n) if sum(x) == denominator]
    lattice = [tuple(Fraction(x, denominator) for x in p) for p in counts]
    output.update(grid_columns=["id", "counts", "radius_numerator", "values", "min", "max", "min_q", "max_q"],
                  grid=[], lp_checks=[], support_checks=[], zero_nominal_cases=0)
    case_id = 0
    for count, nominal in zip(counts, lattice):
        for numerator in spec["radius_numerators"]:
            delta = Fraction(numerator, denominator)
            feasible = [q for q in lattice if sum(abs(x-y) for x, y in zip(q, nominal)) <= 2 * delta]
            row = TVRow.from_counts(count, range(n), delta)
            possible = tuple(i for i in range(n) if any(q[i] > 0 for q in feasible))
            output["support_checks"].append([count, numerator, possible, row.potential_successors()])
            assert possible == row.potential_successors()
            for values in itertools.product(spec["value_coordinates"], repeat=n):
                exact = [sum(x * v for x, v in zip(q, values)) for q in feasible]
                low, low_q = extreme(row, values, "min")
                high, high_q = extreme(row, values, "max")
                record = [case_id, count, numerator, values, str(low), str(high), list(map(str, low_q)), list(map(str, high_q))]
                output["grid"].append(record)
                assert (low, high) == (min(exact), max(exact))
                for q in (low_q, high_q):
                    assert sum(q) == 1 and min(q) >= 0
                    assert sum(abs(x-y) for x, y in zip(q, nominal)) <= 2 * delta
                output["zero_nominal_cases"] += int(0 in count)
                if case_id % spec["lp_stride"] == 0:
                    for objective, expected in (("min", low), ("max", high)):
                        lp = lp_check(row, values, objective, expected, spec["lp_feasibility_tolerance"])
                        output["lp_checks"].append(lp)
                        assert lp["status"] == 0
                        assert max(lp["objective_error"], lp["duality_gap"], lp["feasibility_error"]) <= spec["lp_objective_tolerance"]
                case_id += 1
    mask = protocol["masked_case"]
    row = TVRow.from_counts(mask["counts"], mask["allowed"], mask["radius"])
    output["masked_case"] = []
    for objective in ("min", "max"):
        value, q = extreme(row, mask["values"], objective)
        record = lp_check(row, mask["values"], objective, value, spec["lp_feasibility_tolerance"])
        record.update(exact_value=str(value), exact_q=list(map(str, q)))
        output["masked_case"].append(record)
        assert record["status"] == 0 and q[3] == 0
        assert max(record["objective_error"], record["duality_gap"], record["feasibility_error"]) <= spec["lp_objective_tolerance"]


def run_game(protocol, output):
    spec, cases = protocol["dynamic_game"], []
    output["dynamic_games"] = cases
    success = tuple(map(Fraction, spec["terminal_success"]))
    lattice = [tuple(Fraction(x, 4) for x in p) for p in itertools.product(range(5), repeat=3) if sum(p) == 4]
    for radius in spec["radii"]:
        delta = Fraction(radius)
        actions = tuple(tuple(Action(TVRow.from_counts(count, (0, 1, 2), delta), (1, 1, 1)) for count in group)
                        for group in spec["action_counts"])
        solved = quality_control(success, (1, 1, 1), actions, spec["horizon"], spec["cap"])
        # This oracle uses complete policy/nature trees and never calls extreme.
        rows = [[tuple(q for q in lattice if sum(abs(x-Fraction(y, 4)) for x, y in zip(q, count)) <= 2*delta)
                 for count in group] for group in spec["action_counts"]]
        case = {"radius": radius, "policies": [{"root_action": -1, "children": None, "worst_value": str(success[0])}],
                "nature_profiles_evaluated": 0}
        cases.append(case)
        best, best_action = success[0], -1
        for root_action in range(len(rows[0])):
            for children in itertools.product(*(range(-1, len(group)) for group in rows)):
                outcomes = []
                for state, action in enumerate(children):
                    outcomes.append(((success[state], None),) if action == -1 else tuple(
                        (sum(x*y for x, y in zip(q, success)), q) for q in rows[state][action]))
                worst, witness = None, None
                for root_q in rows[0][root_action]:
                    for continuation in itertools.product(*outcomes):
                        value = sum(root_q[i] * continuation[i][0] for i in range(3))
                        case["nature_profiles_evaluated"] += 1
                        if worst is None or value < worst:
                            worst = value
                            witness = {"root_q": list(map(str, root_q)), "child_q": [
                                None if child[1] is None else list(map(str, child[1])) for child in continuation]}
                case["policies"].append({"root_action": root_action, "children": children, "worst_value": str(worst), "witness": witness})
                if worst > best:
                    best, best_action = worst, root_action
        case.update(oracle_value=str(best), oracle_root_action=best_action,
                    bellman_value=str(solved["values"][2][3][0]), bellman_root_action=solved["decisions"][2][3][0])
        assert len(case["policies"]) == 19
        assert (solved["values"][2][3][0], solved["decisions"][2][3][0]) == (best, best_action)


def run_dynamic(protocol, output):
    output["chains"], output["reserves"], output["completions"] = [], [], []
    for horizon in protocol["chain"]["horizons"]:
        n, bad = horizon + 2, horizon + 1
        for radius in protocol["chain"]["radii"]:
            delta, actions = Fraction(radius), []
            for state in range(n):
                if state >= horizon:
                    actions.append(())
                else:
                    count = [0] * n
                    count[state + 1] = 1
                    actions.append((Action(TVRow.from_counts(count, (state + 1, bad), delta), (1,) * n),))
            solved = quality_control(tuple(int(s == horizon) for s in range(n)), (1,) * n, tuple(actions), horizon, horizon + 1)
            histories, success, total = [], Fraction(0), Fraction(0)
            for bits in itertools.product((0, 1), repeat=horizon):
                probability = delta ** sum(bits) * (1 - delta) ** (horizon - sum(bits))
                histories.append([bits, str(probability), int(not any(bits))])
                total += probability
                success += probability * int(not any(bits))
            root = solved["values"][horizon][horizon + 1][0]
            record = {"horizon": horizon, "radius": radius, "bellman_success": str(root),
                      "path_success": str(success), "fixed_positive_support_success": "1", "histories": histories,
                      "decisions": solved["decisions"], "path_mass": str(total)}
            output["chains"].append(record)
            assert total == 1 and root == success == (1 - delta) ** horizon
    spec = protocol["reserve_case"]
    for radius in spec["radii"]:
        row = TVRow.from_counts(spec["counts"], (0, 1), radius)
        admitted = reserve_admitted(row, spec["budget"], spec["current_emit_cost"], spec["action_costs"], spec["successor_emit_costs"])
        action = Action(TVRow.from_counts((0, 1, 0), (1, 2), radius), (1, 1, 1))
        solved = quality_control((0, 1, 1), (1, 1, 2), ((action,), (), ()), 1, 2)
        output["reserves"].append({"radius": radius, "admitted": admitted, "root_quality": str(solved["values"][1][2][0]),
                                   "root_choice": solved["decisions"][1][2][0], "nominal_only_admission": True,
                                   "overspend_probability_if_executed": str(Fraction(radius))})
        assert admitted == (Fraction(radius) == 0)
        assert solved["values"][1][2][0] == int(admitted)
    spec = protocol["completion_case"]
    row = TVRow.from_counts((1, 0), (0, 1), spec["radius"])
    for completion in spec["missing_child_completions"]:
        value, q = extreme(row, (spec["nominal_known_child_success"], completion), "min")
        output["completions"].append({"declared_new_child_success": completion, "nominal_success": "1", "robust_success": str(value), "q": list(map(str, q))})
        assert value == (1 - row.radius if completion == 0 else 1)
    alpha, rho = map(Fraction, (protocol["online_calibration"]["alpha"], protocol["online_calibration"]["initial_failure_budget"]))
    good_conditional = rho / (1 - alpha)
    failure = (1 - alpha) * good_conditional + alpha
    incorrect = alpha + rho - alpha * rho
    output["online_calibration"] = {"alpha": str(alpha), "rho": str(rho), "branches": [
        {"name": "covered", "probability": str(1-alpha), "assigned_budget": str(good_conditional), "true_failure": str(good_conditional)},
        {"name": "uncovered", "probability": str(alpha), "assigned_budget": "0", "true_failure": "1", "claimed_failure": "0"}],
        "initial_expected_budget": str((1-alpha)*good_conditional), "actual_failure": str(failure),
        "additive_bound": str(alpha+rho), "inapplicable_product_failure_bound": str(incorrect), "violation": str(failure-incorrect)}
    assert 0 <= good_conditional <= 1 and failure == alpha + rho and failure > incorrect


def main():
    if not __debug__:
        raise RuntimeError("Run without -O so every frozen mathematical assertion executes")
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-commit", required=True)
    freeze = parser.parse_args().freeze_commit
    if len(freeze) != 40 or any(x not in "0123456789abcdef" for x in freeze):
        raise ValueError("Use the full published commit ID")
    protocol = json.loads((ROOT / "PROTOCOL.json").read_text())
    repo = Path(subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "--show-toplevel"], text=True).strip())
    hashes = {}
    for name in protocol["source_files"]:
        path = ROOT / name
        raw = path.read_bytes()
        assert raw == subprocess.check_output(["git", "-C", str(repo), "show", freeze + ":" + path.relative_to(repo).as_posix()])
        hashes[name] = digest(raw)
    index = ROOT / "ATTEMPTS.json"
    attempts = json.loads(index.read_text())["attempts"] if index.exists() else []
    if any(a["status"] == "running" for a in attempts):
        raise ValueError("Recover the existing running attempt before starting another")
    attempt = {"number": len(attempts) + 1, "status": "running", "freeze_commit": freeze, "source_sha256": hashes,
               "started_utc": datetime.now(timezone.utc).isoformat(), "runtime": {"python": platform.python_version()}}
    attempts.append(attempt)
    persist_index(index, attempts)
    data, wall, cpu = {"schema": "hepta.research.full-alphabet-tv.results.v1"}, time.perf_counter(), time.process_time()
    try:
        attempt["runtime"].update(numpy=importlib.metadata.version("numpy"), scipy=importlib.metadata.version("scipy"))
        run_grid(protocol, data)
        run_game(protocol, data)
        run_dynamic(protocol, data)
        assert hashes == {name: digest((ROOT / name).read_bytes()) for name in protocol["source_files"]}
        attempt["status"] = "complete"
    except Exception:
        attempt["status"], data["error"] = "failed", traceback.format_exc()
    attempt.update(wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu)
    data["attempt"] = dict(attempt)
    raw = encoded(data)
    compressed = gzip.compress(raw, compresslevel=9, mtime=0)
    filename = f"attempt_{attempt['number']:03d}.json.gz"
    with (ROOT / filename).open("xb") as stream:
        stream.write(compressed)
    attempt.update(raw_bytes=len(raw), raw_sha256=digest(raw), artifact=filename, artifact_bytes=len(compressed), artifact_sha256=digest(compressed),
                   grid_cases=len(data.get("grid", [])), lp_cases=len(data.get("lp_checks", [])) + len(data.get("masked_case", [])), chain_cases=len(data.get("chains", [])))
    persist_index(index, attempts)
    print(json.dumps(attempt, ensure_ascii=False))
    if attempt["status"] != "complete":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
