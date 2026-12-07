"""Create-only, sequential proposal/seal/independent-verification execution."""
import time
START = time.monotonic()
import argparse
import hashlib
import json
import os
import platform
import re
import resource
import signal
import subprocess
import sys
from pathlib import Path

import contract as C


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tables", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    C.require(re.fullmatch("[0-9a-f]{40}", args.source_commit) is not None, "source commit must be an exact Git SHA")
    C.require(sys.flags.optimize == 0 and __debug__, "optimized Python execution is outside the frozen protocol")
    source = Path(__file__).resolve().parent
    manifest_path = source / "SOURCE_MANIFEST.json"
    manifest = json.loads(manifest_path.read_text())
    expected = {"contract.py", "propose.py", "verify.py", "run.py", "PROTOCOL.md", "PINS.json"}
    C.require(set(manifest["files"]) == expected, "source manifest set differs")
    for name, expected_identity in manifest["files"].items():
        C.require(C.identity(source / name) == expected_identity, "frozen source differs: " + name)
    C.read_inputs(args.tables)
    output = Path(args.output).resolve()
    output.mkdir(parents=False, exist_ok=False)
    env = dict(os.environ)
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
        env[name] = "1"
    env["PYTHONHASHSEED"], env["PYTHONOPTIMIZE"] = "0", "0"
    C.create_json(output / "INTENT.json", {"source_commit": args.source_commit,
                  "source_manifest": C.identity(manifest_path), "sources": manifest["files"],
                  "tables": C.identity(args.tables), "python": sys.version,
                  "executable": sys.executable, "platform": platform.platform(),
                  "sys_flags_optimize": sys.flags.optimize, "debug": __debug__,
                  "thread_environment": {k: env[k] for k in env if k.endswith("_NUM_THREADS") or k in ("PYTHONHASHSEED", "PYTHONOPTIMIZE")},
                  "model_forwards": 0, "fits": 0, "fresh_episodes": 0})
    receipts, complete = [], False

    def child(name, command, timeout):
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        then = time.monotonic()
        timed_out = False
        with (output / f"{name}.stdout").open("xb") as stdout, (output / f"{name}.stderr").open("xb") as stderr:
            process = subprocess.Popen(command, cwd=source, env=env, stdout=stdout, stderr=stderr, start_new_session=True)
            try:
                code = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                code = process.wait()
            for stream in (stdout, stderr):
                stream.flush()
                os.fsync(stream.fileno())
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt = {"name": name, "command": command, "pid": process.pid, "exit_code": code,
                   "outer_timeout": timed_out, "wall_seconds_including_child_imports": time.monotonic() - then,
                   "cpu_user_seconds": after.ru_utime - before.ru_utime,
                   "cpu_system_seconds": after.ru_stime - before.ru_stime,
                   "children_cumulative_maxrss_platform_units": after.ru_maxrss,
                   "stdout": C.identity(output / f"{name}.stdout"), "stderr": C.identity(output / f"{name}.stderr")}
        C.create_json(output / f"{name}.EXECUTION.json", receipt)
        receipts.append(receipt)
        print(json.dumps({"stage": name, "exit_code": code, "wall_seconds": receipt["wall_seconds_including_child_imports"]}), flush=True)
        return code == 0 and not timed_out

    try:
        if child("PROPOSE", [sys.executable, str(source / "propose.py"), "--tables", str(Path(args.tables).resolve()), "--output", str(output)], 240):
            proposals = output / "PROPOSALS.json"
            seal = C.identity(proposals)
            C.create_json(output / "PROPOSAL_SEAL.json", {"source_commit": args.source_commit,
                          "proposal": seal, "search_log": C.identity(output / "SEARCH.jsonl"),
                          "verification_started": False})
            complete = child("VERIFY", [sys.executable, str(source / "verify.py"), "--tables", str(Path(args.tables).resolve()),
                             "--proposals", str(proposals), "--proposals-sha256", seal["sha256"], "--output", str(output)], 660)
            C.require(C.identity(proposals) == seal, "proposal changed during independent verification")
    finally:
        for name, expected_identity in manifest["files"].items():
            C.require(C.identity(source / name) == expected_identity, "source changed during run: " + name)
        files = {p.name: C.identity(p) for p in sorted(output.iterdir()) if p.is_file()}
        C.create_json(output / "OUTER_EXECUTION.json", {"source_commit": args.source_commit,
                      "complete": complete, "complete_is_not_a_certificate_pass": True,
                      "wall_seconds_from_outer_module_start": time.monotonic() - START,
                      "stages": receipts, "files_before_this_receipt": files})
    if not complete:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
