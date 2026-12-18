"""Create-only bounded acceptance for the frozen explicit-duration implementation."""
import argparse
from dataclasses import asdict, replace
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import re
import resource
import signal
import sys
import time
import traceback

sys.dont_write_bytecode = True
DIRECTORY = Path(__file__).resolve().parent
sys.path.insert(1, str(DIRECTORY.parent))
sys.path.insert(2, str(DIRECTORY.parent / "closed_leaf_v2"))


def run(p, record, observations):
    import mpmath as mp
    from contract import Action, Model, State
    from control_fast import solve as maxcap_solve
    from grid_control import solve
    import grid_oracle as oracle

    mp.mp.dps = p["numerics"]["oracle_decimal_digits"]
    tolerance = p["numerics"]["absolute_tolerance"]
    quantum = p["quantum"]

    def model(raw):
        return Model(**{**raw, "actions": tuple(Action(**a) for a in raw["actions"]), "gains": tuple(raw["gains"]), "limits": tuple(raw["limits"])})

    def dictionaries(m, s):
        return asdict(m), {**asdict(s), "progress": list(s.progress)}

    def serial(x):
        if isinstance(x, mp.mpf):
            return str(x)
        if isinstance(x, dict):
            return {k: serial(v) for k, v in x.items()}
        if isinstance(x, (tuple, list)):
            return [serial(v) for v in x]
        return x

    def compare(name, actual, expected, details=None):
        error = abs(float(actual) - float(expected))
        record({"case": name, "actual": float(actual), "expected": float(expected), "absolute_error": error, "tolerance": tolerance, "passed": math.isfinite(error) and error <= tolerance, "details": serial(details)})

    m = model(p["single_model"])
    singles = []
    for budget in p["single_budgets"]:
        s = State(0, budget, (0,))
        result = solve(m, s, 1, quantum)
        md, sd = dictionaries(m, s)
        expected = oracle.one(md, sd, quantum)
        compare("single/" + str(budget) + "/value", result["decision"]["value"], expected["value"], {"operator": result, "oracle": expected})
        singles.append({"budget": budget, "operator": result, "oracle": expected})
    largest = singles[-1]
    for field in oracle.FIELDS[1:]:
        compare("single/largest/" + field, largest["operator"]["decision"][field], largest["oracle"][field])
    values = [x["operator"]["decision"]["value"] for x in singles]
    compare("single/budget_monotone", all(x <= y + tolerance for x, y in zip(values[:-1], values[1:])), 1)
    decision = largest["operator"]["decision"]
    compare("single/voluntary_interior_duration", 0 < decision["duration"] < m.H, 1)
    observations.append(serial({"case": "single_budget_curve", "results": singles}))

    old = []
    for budget in p["counterexample_budgets"]:
        s = State(0, budget, (0,))
        result = maxcap_solve(m, s, 1)
        md, sd = dictionaries(m, s)
        cap = min(m.H, (mp.mpf(budget) - m.e_B - m.actions[0].k_B) / m.actions[0].c_B)
        forced = oracle.atom(md, sd, 0, cap)
        target = max(oracle.emit(md, sd)["value"], forced["value"])
        compare("maxcap/" + str(budget), result["decision"]["value"], target, {"operator": result, "forced_atom": forced})
        old.append(result)
    compare("maxcap/optimal_value_strictly_falls", old[0]["decision"]["value"] > old[1]["decision"]["value"] + tolerance, 1)

    s = State(0, p["single_budgets"][-1], (0,))
    fine = solve(m, s, 1, p["fine_quantum"])
    md, sd = dictionaries(m, s)
    compare("refinement/independent_value", fine["decision"]["value"], oracle.one(md, sd, p["fine_quantum"])["value"], fine)
    gap = fine["decision"]["value"] - decision["value"]
    compare("refinement/nested_action_dominance", gap >= -tolerance, 1)
    a = m.actions[0]
    span = mp.mpf(m.gains[0]) + mp.mpf(a.k_U) + mp.mpf(a.c_U) * m.H
    fbar = 3**mp.mpf("1.5") * mp.mpf(a.sigma)**2 / (mp.mpf(a.gap)**2 * mp.sqrt(2 * mp.pi) * mp.exp(mp.mpf("1.5"))) * mp.exp(mp.mpf(a.mu) * a.gap / mp.mpf(a.sigma)**2)
    K = fbar * mp.expm1(mp.mpf(m.rho_base) * span) / m.rho_base + a.c_U
    compare("bound/uniform_K_independent_arithmetic", largest["operator"]["uniform_duration_bound"]["K"], K)
    compare("bound/refinement_loss_below_continuous_bound", gap <= float(K) * quantum + tolerance, 1)
    observations.append(serial({"case": "duration_bound", "coarse_fine_gap": gap, "K_mp": K, "continuous_duration_loss_upper_bound": K * quantum, "qualification": "Usually loose; excludes numerical quadrature error and is not an observed continuous optimum."}))

    multi = model(p["two_step_model"])
    twos = []
    for budget in p["two_step_budgets"]:
        s = State(0, budget, (0, 0))
        result = solve(multi, s, 2, quantum)
        md, sd = dictionaries(multi, s)
        expected = oracle.two(md, sd, quantum)
        for field in oracle.FIELDS:
            compare("two/" + str(budget) + "/" + field, result["decision"][field], expected["decision"][field], {"operator": result, "oracle": expected} if field == "value" else None)
        twos.append({"operator": result, "oracle": expected})
    compare("two/budget_monotone", twos[1]["operator"]["decision"]["value"] >= twos[0]["operator"]["decision"]["value"] - tolerance, 1)
    actual = next(x for x in twos[-1]["operator"]["decision"]["alternatives"] if x["action"] == 0 and x["duration"] == 0.5)
    expected = next(x for x in twos[-1]["oracle"]["alternatives"] if x["action"] == 0 and x["duration"] == mp.mpf("0.5"))
    compare("two/short_root_keeps_full_future", actual["value"], expected["value"], {"operator_atom": actual, "oracle_atom": expected})

    u, budget = p["early_hit_time"], p["two_step_budgets"][-1]
    a = multi.actions[0]
    s = State(u, math.fsum((budget, -a.c_B * u, -a.k_B)), (1, 0))
    after_hit = solve(multi, s, 1, quantum)
    md, sd = dictionaries(multi, s)
    compare("global_H/after_early_hit_value", after_hit["decision"]["value"], oracle.one(md, sd, quantum)["value"], {"state": sd, "operator": after_hit, "global_deadline": multi.H, "preceding_selected_duration": 0.5})
    compare("global_H/later_duration_remains_feasible", any(x["action"] == 1 and x["duration"] == 1.0 for x in after_hit["decision"]["alternatives"]), 1)

    discounted = replace(m, rho_time=p["discount_case"]["rho_time"], actions=(replace(m.actions[0], delta=p["discount_case"]["delta"]),))
    s = State(p["discount_case"]["time"], p["discount_case"]["budget"], (0,))
    result = solve(discounted, s, 1, quantum)
    md, sd = dictionaries(discounted, s)
    expected = oracle.one(md, sd, quantum)
    for field in ("value", "work"):
        compare("random_duration_discount/" + field, result["decision"][field], expected[field], {"operator": result, "oracle": expected} if field == "value" else None)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--published-commit", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.published_commit):
        parser.error("full source commit required")
    protocol_bytes = (DIRECTORY / "PROTOCOL.json").read_bytes()
    p = json.loads(protocol_bytes)
    args.output.mkdir(parents=True, exist_ok=False)
    started, start_cpu, binding = time.time(), time.process_time(), {}
    for name, expected in p["source_git_blobs"].items():
        data = (DIRECTORY / name).read_bytes()
        git_blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        if git_blob != expected:
            raise RuntimeError("frozen source mismatch: " + name)
        binding[name] = {"git_blob": git_blob, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    attempt = {"published_commit": args.published_commit, "source_binding": binding, "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(), "python": sys.version, "packages": {name: importlib.metadata.version(name) for name in p["packages"]}, "started_unix": started, "resources": p["resources"]}
    (args.output / "ATTEMPT.json").write_text(json.dumps(attempt, indent=2) + "\n")
    if any(os.environ.get(k) != "1" for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")) or attempt["packages"] != p["packages"]:
        raise RuntimeError("registered package versions and one-thread environment required")
    resource.setrlimit(resource.RLIMIT_CPU, (p["resources"]["cpu_seconds"], p["resources"]["cpu_seconds"] + 3))
    resource.setrlimit(resource.RLIMIT_AS, (p["resources"]["address_space_bytes"], p["resources"]["address_space_bytes"]))
    def interrupted(signum, frame):
        raise TimeoutError("registered execution resource limit")
    signal.signal(signal.SIGALRM, interrupted)
    signal.signal(signal.SIGXCPU, interrupted)
    signal.alarm(p["resources"]["wall_seconds"])
    records, observations, fatal = [], [], None
    with (args.output / "CASES.jsonl").open("x") as stream:
        def record(row):
            records.append(row)
            stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        try:
            run(p, record, observations)
        except BaseException:
            fatal = traceback.format_exc()
    signal.alarm(0)
    failed = [r["case"] for r in records if not r["passed"]]
    result = {"published_commit": args.published_commit, "checks": len(records), "expected_checks": p["expected_checks"], "passed": len(records) - len(failed), "failures": failed, "fatal": fatal, "observations": observations, "wall_seconds": time.time() - started, "cpu_seconds": time.process_time() - start_cpu, "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    with (args.output / "RESULT.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    ok = not fatal and not failed and len(records) == p["expected_checks"]
    print(json.dumps({k: result[k] for k in ("checks", "passed", "failures", "wall_seconds", "cpu_seconds")}))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
