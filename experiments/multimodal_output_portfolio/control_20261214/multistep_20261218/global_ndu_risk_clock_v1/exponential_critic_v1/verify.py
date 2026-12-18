"""Run the frozen finite-law exponential critic profile once after publication."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from decimal import localcontext
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import signal
import sys
import time
import traceback

sys.dont_write_bytecode = True


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.source_commit):
        parser.error("A full published source commit is required")
    here = Path(__file__).resolve().parent
    protocol_bytes = (here / "PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    args.output.mkdir(parents=True, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()
    wall, cpu = time.perf_counter(), time.process_time()
    cases = args.output / "CASES.jsonl"
    cases.touch(exist_ok=False)
    (args.output / "ATTEMPT.json").write_text(json.dumps({
        "source_commit": args.source_commit, "started_utc": started,
        "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(),
        "source_sha256": protocol["source_sha256"], "dependencies": protocol["dependency_sha256"],
        "outer_limits_required": protocol["runtime"], "model_calls": 0,
    }, indent=2) + "\n")
    rows, findings, fatal = [], {}, None

    def record(kind, passed, **details):
        row = {"kind": kind, "passed": bool(passed), **details}
        rows.append(row)
        with cases.open("a") as stream:
            stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

    def timeout(signum, frame):
        raise TimeoutError("The frozen inner wall limit was reached")

    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(protocol["runtime"]["inner_wall_seconds"])
    try:
        identities = {**protocol["source_sha256"], **protocol["dependency_sha256"]}
        before = {name: digest(here / name) for name in identities}
        if before != identities:
            raise ValueError("Exact frozen critic and original risk-clock sources required")
        if (platform.python_version() != protocol["runtime"]["python"]
                or sys.platform != "linux" or sys.byteorder != "little"):
            raise ValueError("The registered Python/platform profile is required")
        import numpy as np
        if np.__version__ != protocol["runtime"]["numpy"]:
            raise ValueError("The registered NumPy version is required")
        sys.path.insert(0, str(here.parent))
        from finite_checks import finite_checks
        from fit_checks import fit_checks
        for module, relative in (
                ("clock", "../clock.py"), ("enumerate_paths", "../enumerate_paths.py"),
                ("transformed", "transformed.py"), ("linear_head", "linear_head.py"),
                ("oracle", "oracle.py"), ("finite_checks", "finite_checks.py"),
                ("fit_checks", "fit_checks.py")):
            if Path(sys.modules[module].__file__).resolve() != (here / relative).resolve():
                raise ValueError("A loaded module differs from the pinned source location")
        with localcontext() as context:
            context.prec = 70
            graphs = finite_checks(protocol, record)
            findings = fit_checks(graphs, protocol, args.output, record)
        after = {name: digest(here / name) for name in identities}
        record("source_binding", after == before
               and (here / "PROTOCOL.json").read_bytes() == protocol_bytes)
        counts = dict(Counter(row["kind"] for row in rows))
        if counts != protocol["expected_check_counts"] or len(rows) != protocol["total_checks"]:
            raise ValueError("The registered complete check counts differ: " + repr(counts))
    except BaseException:
        fatal = traceback.format_exc()
    finally:
        signal.alarm(0)
    failures = [{"kind": row["kind"], "index": index} for index, row in enumerate(rows) if not row["passed"]]
    result = {
        "schema": "hepta.global-ndu-exponential-critic.finite-profile.v1",
        "source_commit": args.source_commit, "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(),
        "started_utc": started, "completed_utc": datetime.now(timezone.utc).isoformat(),
        "complete": fatal is None and not failures, "failures": failures, "fatal": fatal,
        "checks": len(rows), "check_counts": dict(Counter(row["kind"] for row in rows)),
        "max_identity_error": max((row.get("error", 0.) for row in rows), default=0.),
        "wall_seconds_before_publication": time.perf_counter() - wall,
        "cpu_seconds_before_publication": time.process_time() - cpu,
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "python": platform.python_version(), "scope": protocol["scope"],
        "model_calls": 0, "backbone_training_steps": 0, "new_content_tasks": 0,
        "cases_sha256": digest(cases), **findings,
    }
    if result["wall_seconds_before_publication"] > protocol["runtime"]["inner_wall_seconds"]:
        result["complete"] = False
        result["failures"].append({"kind": "wall_limit", "index": len(rows)})
    (args.output / "RESULT.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    files = [{"path": p.name, "bytes": p.stat().st_size, "sha256": digest(p)}
             for p in sorted(args.output.iterdir()) if p.is_file()]
    (args.output / "artifact-manifest.json").write_text(json.dumps(
        {"complete": result["complete"], "files": files}, indent=2) + "\n")
    print(json.dumps({key: result[key] for key in (
        "complete", "checks", "check_counts", "failures", "fatal", "max_identity_error",
        "wall_seconds_before_publication", "model_calls")}, allow_nan=False), flush=True)
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
