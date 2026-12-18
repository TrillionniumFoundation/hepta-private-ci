"""Create-only source-bound verification; run only after source publication."""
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
sys.path.insert(1, str(Path(__file__).resolve().parent.parent))


def run(p, record, observations):
    import mpmath as mp
    from contract import Action, Model, State, terminal
    from control_fast import solve
    import oracle

    mp.mp.dps = p["numerics"]["oracle_decimal_digits"]
    raw = p["base_model"]
    model = Model(**{**raw, "actions": tuple(Action(**a) for a in raw["actions"]), "gains": tuple(raw["gains"]), "limits": tuple(raw["limits"])})
    state = State(**{**p["base_state"], "progress": tuple(p["base_state"]["progress"])})

    def compare(name, actual, expected, details=None):
        error = abs(float(actual) - float(expected))
        record({"case": name, "actual": float(actual), "expected": float(expected), "absolute_error": error, "tolerance": p["numerics"]["absolute_tolerance"], "passed": math.isfinite(error) and error <= p["numerics"]["absolute_tolerance"], "details": details})

    def dictionaries(m, s):
        return asdict(m), {**asdict(s), "progress": list(s.progress)}

    for case in p["single_action_cases"]:
        m = replace(model, **case.get("model", {}))
        actions = list(m.actions)
        index = case["action"]
        actions[index] = replace(actions[index], **case.get("action_change", {}))
        m = replace(m, actions=tuple(actions))
        s = replace(state, **case.get("state", {}))
        result = solve(m, s, 1, (index,))
        md, sd = dictionaries(m, s)
        a, T = oracle.geometry(md, sd, index)
        F = oracle.cdf(a["gap"], a["mu"], a["sigma"], T)
        duration = oracle.mean_duration(a["gap"], a["mu"], a["sigma"], T)
        gain = oracle.reward(md, oracle.after(sd, a, mp.mpf(0), True)) - oracle.reward(md, sd)
        expected = {"value": oracle.one_action(md, sd, index), "work": mp.mpf(m.e_B) + a["c_B"] * duration + a["k_B"] * F, "elapsed": duration, "hits": F, "terminal_reward": oracle.reward(md, sd) + F * gain - (mp.mpf(m.budget_credit) * a["c_B"] + m.lateness) * duration}
        for field, target in expected.items():
            compare(case["id"] + "/" + field, result["decision"][field], target, {"operator": result, "model": md, "state": sd} if field == "value" else None)

    raw = p["renewal_model"]
    renewal_base = Model(**{**raw, "actions": tuple(Action(**a) for a in raw["actions"]), "gains": tuple(raw["gains"]), "limits": tuple(raw["limits"])})
    for case in p["renewal_cases"]:
        m = replace(renewal_base, actions=(replace(renewal_base.actions[0], mu=case["mu"]),), rho_base=case["rho"])
        s = State(0, 2.0, (0,))
        n = case["events"]
        result = solve(m, s, n, (0,) * n)
        md, sd = dictionaries(m, s)
        for field, target in oracle.renewal(md, sd, n).items():
            compare(case["id"] + "/" + field, result["decision"][field], target, {"operator": result, "oracle": "successive-distance first-hit CDF"} if field == "value" else None)

    for case in p["adaptive_cases"]:
        m = replace(model, **case.get("model", {}))
        s = replace(state, **case.get("state", {}))
        result = solve(m, s, 2)
        md, sd = dictionaries(m, s)
        target = oracle.two_step(md, sd)
        compare(case["id"] + "/independent_value", result["decision"]["value"], target, {"operator": result, "model": md, "state": sd, "oracle_decimal": str(target)})
        sequences = ((-1, -1), (0, -1), (1, -1), (0, 0), (0, 1), (1, 0), (1, 1))
        fixed = [{"sequence": list(seq), "result": solve(m, s, 2, seq)} for seq in sequences]
        largest = max(r["result"]["decision"]["value"] for r in fixed)
        compare(case["id"] + "/dominates_fixed_sequences", int(result["decision"]["value"] >= largest - p["numerics"]["absolute_tolerance"]), 1)
        observations.append({"case": case["id"], "adaptive": result, "fixed_sequences": fixed, "adaptive_minus_best_fixed": result["decision"]["value"] - largest, "interpretation": "Same physical cap; actual work differs and is reported per policy."})

    m = replace(model, actions=(replace(model.actions[0], delta=0.4), model.actions[1]))
    result = solve(m, state, 2, (0, 1))
    md, sd = dictionaries(m, state)
    compare("two_step_random_discount", result["decision"]["value"], oracle.two_step(md, sd, 0, 1), {"operator": result})

    for u, expected_action in ((0.1, 1), (1.1, -1)):
        a = model.actions[0]
        s = State(u, math.fsum((state.B, -a.c_B * u, -a.k_B)), (1, 0))
        result = solve(model, s, 1)
        md, sd = dictionaries(model, s)
        compare("after_actual_hit_" + str(u) + "/value", result["decision"]["value"], oracle.one_step(md, sd), {"operator": result, "state": sd})
        compare("after_actual_hit_" + str(u) + "/action", result["decision"]["action"], expected_action)

    for name, s, n in (("event_cap", state, 0), ("deadline", replace(state, t=model.H), 2), ("reserve_only", replace(state, B=model.e_B), 2)):
        result = solve(model, s, n)
        compare("terminal/" + name + "/value", result["decision"]["value"], terminal(model, s) - model.emit_U, result)
        compare("terminal/" + name + "/work", result["decision"]["work"], model.e_B)

    a = model.actions[0]
    bad = [
        ("boolean_budget", lambda: solve(model, replace(state, B=True), 1)),
        ("nan_mu", lambda: replace(a, mu=float("nan"))),
        ("zero_sigma", lambda: replace(a, sigma=0)),
        ("unregistered_rate", lambda: replace(a, c_B=0.75)),
        ("event_four", lambda: solve(model, state, 4)),
        ("negative_event", lambda: solve(model, state, -1)),
        ("boolean_event", lambda: solve(model, state, True)),
        ("progress_limit", lambda: solve(model, replace(state, progress=(2, 0)), 1)),
        ("policy_length", lambda: solve(model, state, 2, (0,))),
        ("policy_index", lambda: solve(model, state, 2, (9, 0))),
        ("subprofile_risk", lambda: replace(model, rho_base=0.001)),
        ("insufficient_reserve", lambda: solve(model, replace(state, B=0.125), 1)),
        ("past_deadline", lambda: solve(model, replace(state, t=2), 1)),
        ("duplicate_name", lambda: replace(model, actions=(a, a))),
        ("variable_risk_zero_base", lambda: replace(model, rho_base=0)),
        ("risk_payoff_range", lambda: solve(replace(model, rho_base=4, actions=(replace(a, c_U=3), model.actions[1])), state, 3)),
        ("floating_reserve", lambda: solve(replace(model, e_B=0.1, actions=(replace(a, c_B=1, k_B=0.1), model.actions[1])), replace(state, B=1.0), 1, (0,))),
    ]
    for name, call in bad:
        try:
            call()
            record({"case": "reject/" + name, "passed": False, "error": "invalid contract accepted"})
        except (ValueError, ArithmeticError) as exc:
            record({"case": "reject/" + name, "passed": True, "rejection": str(exc)})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--published-commit", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.published_commit):
        parser.error("full source commit required")
    directory = Path(__file__).resolve().parent
    protocol_bytes = (directory / "PROTOCOL.json").read_bytes()
    p = json.loads(protocol_bytes)
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.time()
    start_cpu = time.process_time()
    binding = {}
    for name, expected in p["source_git_blobs"].items():
        data = (directory / name).read_bytes()
        git_blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        if git_blob != expected:
            raise RuntimeError("frozen source mismatch: " + name)
        binding[name] = {"git_blob": git_blob, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    attempt = {"published_commit": args.published_commit, "source_binding": binding, "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(), "python": sys.version, "packages": {name: importlib.metadata.version(name) for name in p["packages"]}, "started_unix": started, "resources": p["resources"]}
    (args.output / "ATTEMPT.json").write_text(json.dumps(attempt, indent=2) + "\n")
    if any(os.environ.get(k) != "1" for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")):
        raise RuntimeError("registered one-thread numerical environment required")
    if attempt["packages"] != p["packages"]:
        raise RuntimeError("registered package versions required")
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
