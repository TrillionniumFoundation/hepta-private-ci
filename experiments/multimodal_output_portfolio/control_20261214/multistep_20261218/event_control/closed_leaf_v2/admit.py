"""Source-frozen closed-leaf admission against the original numerical integrator."""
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


def run(p, record):
    from contract import Action, Model, State
    from control import solve as old_solve
    from control_fast import solve as fast_solve

    raw = p["base_model"]
    model = Model(**{**raw, "actions": tuple(Action(**a) for a in raw["actions"]), "gains": tuple(raw["gains"]), "limits": tuple(raw["limits"])})
    state = State(**{**p["base_state"], "progress": tuple(p["base_state"]["progress"])})
    def compare(name, actual, expected, details=None):
        error = abs(float(actual) - float(expected))
        record({"case": name, "actual": float(actual), "expected": float(expected), "absolute_error": error, "tolerance": p["numerics"]["absolute_tolerance"], "passed": math.isfinite(error) and error <= p["numerics"]["absolute_tolerance"], "details": details})
    for case in p["closed_leaf_admission_cases"]:
        m = replace(model, **case.get("model", {}))
        m = replace(m, actions=(replace(m.actions[0], **case.get("action_change", {})), m.actions[1]))
        s = replace(state, **case.get("state", {}))
        original, reduced = old_solve(m, s, 1, (0,)), fast_solve(m, s, 1, (0,))
        for field in ("value", "work", "elapsed", "hits", "terminal_reward"):
            compare(case["id"] + "/" + field, reduced["decision"][field], original["decision"][field], {"original": original, "reduced": reduced, "model": asdict(m), "state": asdict(s)} if field == "value" else None)
        compare(case["id"] + "/closed_admission", int(reduced["statistics"]["closed_leaf_atoms"] == 1), int(case["closed"]))

    comparisons = []
    for identifier, m, s, policy, order in (("two_event_adaptive", model, state, "optimal", ("integral", "closed_leaf")), ("two_event_fixed", model, state, (0, 1), ("closed_leaf", "integral"))):
        runs = {}
        for method in order:
            wall, cpu = time.perf_counter(), time.process_time()
            answer = (old_solve if method == "integral" else fast_solve)(m, s, 2, policy)
            runs[method] = {"result": answer, "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu}
        for field in ("value", "work", "elapsed", "hits", "terminal_reward"):
            compare(identifier + "/" + field, runs["closed_leaf"]["result"]["decision"][field], runs["integral"]["result"]["decision"][field], runs if field == "value" else None)
        comparisons.append({"case": identifier, "order": order, "methods": runs, "scope": "Same synthetic two-event input and tolerance, one call per method; diagnostic timing, no general speedup claim."})
    return comparisons


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--published-commit", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.published_commit):
        parser.error("full published commit required")
    directory = Path(__file__).resolve().parent
    protocol_bytes = (directory / "PROTOCOL.json").read_bytes()
    p = json.loads(protocol_bytes)
    args.output.mkdir(parents=True, exist_ok=False)
    bindings = {}
    for name, expected in p["source_git_blobs"].items():
        data = (directory / name).read_bytes()
        blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        if blob != expected:
            raise RuntimeError("frozen source mismatch: " + name)
        bindings[name] = {"bytes": len(data), "git_blob": blob, "sha256": hashlib.sha256(data).hexdigest()}
    attempt = {"source_commit": args.published_commit, "source_binding": bindings, "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(), "python": sys.version, "packages": {n: importlib.metadata.version(n) for n in p["packages"]}, "threads": {k: os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}, "resources": p["resources"]}
    (args.output / "ATTEMPT.json").write_text(json.dumps(attempt, indent=2) + "\n")
    if attempt["packages"] != p["packages"] or any(v != "1" for v in attempt["threads"].values()):
        raise RuntimeError("registered numeric environment required")
    resource.setrlimit(resource.RLIMIT_CPU, (p["resources"]["cpu_seconds"], p["resources"]["cpu_seconds"] + 3))
    resource.setrlimit(resource.RLIMIT_AS, (p["resources"]["address_space_bytes"], p["resources"]["address_space_bytes"]))
    def interrupted(signum, frame):
        raise TimeoutError("registered execution resource limit")
    signal.signal(signal.SIGALRM, interrupted)
    signal.signal(signal.SIGXCPU, interrupted)
    signal.alarm(p["resources"]["wall_seconds"])
    rows, comparisons, fatal = [], [], None
    wall, cpu = time.perf_counter(), time.process_time()
    with (args.output / "CASES.jsonl").open("x") as stream:
        def record(row):
            rows.append(row)
            stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        try:
            comparisons = run(p, record)
        except BaseException:
            fatal = traceback.format_exc()
    signal.alarm(0)
    failures = [r["case"] for r in rows if not r["passed"]]
    result = {"source_commit": args.published_commit, "checks": len(rows), "expected_checks": p["admission_expected_checks"], "passed": len(rows) - len(failures), "failures": failures, "fatal": fatal, "comparisons": comparisons, "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu, "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    (args.output / "RESULT.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: result[k] for k in ("checks", "passed", "failures", "wall_seconds", "cpu_seconds")}))
    return 0 if not fatal and not failures and len(rows) == p["admission_expected_checks"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
