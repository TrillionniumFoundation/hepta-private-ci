"""Bounded offline solver for a frozen query; retain unknowns and exact input bytes."""
import argparse
import hashlib
import json
from pathlib import Path
import signal
import time
import z3


def write(path, result):
    path.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--timeout-ms", type=int, default=30000)
    parser.add_argument("--tactic", choices=("default", "qfbv"), default="default")
    args = parser.parse_args()
    if not 1 <= args.timeout_ms <= 50000:
        raise ValueError("query budget outside 1..50000 ms")
    if args.out.exists():
        raise ValueError("refuse to overwrite previous result")
    raw = args.query.read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    if actual != args.sha256:
        raise ValueError("frozen query identity mismatch")
    if z3.get_version_string() != "4.15.4":
        raise ValueError("unqualified solver version")
    report = {"schema": "hepta.q32.bounded-query.v1", "query": str(args.query),
              "query_sha256": actual, "query_bytes": len(raw), "solver_version": z3.get_version_string(),
              "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "timeout_ms": args.timeout_ms, "tactic": args.tactic,
              "result": "unresolved", "expected": "unsat", "passed": False}
    started = time.perf_counter()

    def deadline(signum, frame):
        report.update(result="unknown", reason="outer wall-time alarm", seconds=time.perf_counter() - started)
        write(args.out, report)
        raise SystemExit(2)

    signal.signal(signal.SIGALRM, deadline)
    signal.alarm((args.timeout_ms + 999) // 1000 + 8)
    write(args.out, report)
    try:
        solver = z3.Solver() if args.tactic == "default" else z3.Tactic("qfbv").solver()
        solver.set(timeout=args.timeout_ms)
        solver.from_string(raw.decode())
        report["assertion_count"] = len(solver.assertions())
        result = str(solver.check())
        report.update(result=result, seconds=time.perf_counter() - started, passed=result == "unsat")
        if result == "unknown":
            report["reason"] = solver.reason_unknown()
        elif result == "sat":
            report["complete_model"] = solver.model().sexpr()
        report["statistics"] = str(solver.statistics())
    except Exception as exc:
        report.update(result="error", failure={"type": type(exc).__name__, "message": str(exc)},
                      seconds=time.perf_counter() - started)
    signal.alarm(0)
    write(args.out, report)
    print(json.dumps({key: report.get(key) for key in ("query_sha256", "result", "reason", "seconds", "passed")}), flush=True)
    raise SystemExit(0 if report["passed"] else 2)


if __name__ == "__main__":
    main()
