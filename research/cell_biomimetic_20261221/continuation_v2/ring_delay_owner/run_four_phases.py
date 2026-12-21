"""Once-only real ring-owner qualification; preserve failures, never retry."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback

from owner_fixture import HERE, REPOSITORY, require, sha, source_manifest, validate_source_freeze, write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("build", "numeric-evidence", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--expected-source-freeze-sha256", required=True)
    args = parser.parse_args()
    args.output = args.output.resolve()
    require(REPOSITORY.resolve() != args.output and REPOSITORY.resolve() not in args.output.parents,
            "all execution output belongs outside the frozen source workspace")
    validate_source_freeze()
    require(sha(HERE / "SOURCE_FREEZE.json") == args.expected_source_freeze_sha256, "explicit reviewed source pin")
    args.output.mkdir(parents=True, exist_ok=False)
    evidence = args.output / "evidence"
    phases, started, snapshot = [], time.perf_counter_ns(), source_manifest()
    result = dict(schema="hepta.ring-delay.four-process-run.v1", status="FAIL")
    base = [sys.executable, str(HERE / "verify_owner.py"), "--evidence", str(evidence),
            "--build", str(args.build.resolve(strict=True)), "--numeric-evidence", str(args.numeric_evidence.resolve(strict=True)),
            "--expected-source-freeze-sha256", args.expected_source_freeze_sha256]
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        for phase, expected in (("live", 0), ("cold", 0), ("pending-kill", 79), ("pending-cold", 0)):
            command = [*base, "--phase", phase]
            begin, log = time.perf_counter_ns(), args.output / (phase + ".log")
            with log.open("x") as stream:
                completed = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, env=env, check=False)
            phases.append(dict(phase=phase, argv=command, exit_code=completed.returncode,
                               expected_exit_code=expected, wall_ns=time.perf_counter_ns() - begin, log_sha256=sha(log)))
            require(completed.returncode == expected, "unexpected phase exit; preserve run without retry")
            if phase == "pending-kill":
                crash = evidence / "pending_crash_raw"
                crash.mkdir()
                files = {}
                for name in ("owner.sqlite", "owner.sqlite-wal", "owner.sqlite-shm"):
                    path = evidence / name
                    if path.exists():
                        shutil.copyfile(path, crash / name)
                        files[name] = dict(bytes=path.stat().st_size, sha256=sha(path))
                        require(sha(crash / name) == files[name]["sha256"], "exact interrupted raw storage copy")
                require("owner.sqlite" in files, "original interrupted database exists")
                write(evidence / "CRASH_STORAGE.json", dict(files=files, scope="raw closed-process files before pending-cold opens SQLite"))
        require(source_manifest() == snapshot, "source unchanged across four actual processes")
        write(evidence / "PHASE_EXITS.json", dict(status="PASS", phases=phases))
        command = [sys.executable, str(HERE / "check_owner_evidence.py"), "--evidence", str(evidence),
                   "--output", str(args.output / "INDEPENDENT_CHECK.json")]
        log = args.output / "checker.log"
        with log.open("x") as stream:
            completed = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, env=env, check=False)
        result["checker"] = dict(argv=command, exit_code=completed.returncode, log_sha256=sha(log))
        require(completed.returncode == 0, "read-only saved evidence check failed")
        result["status"] = "PASS"
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        result.update(phases=phases, wall_ns=time.perf_counter_ns() - started,
                      source_freeze_sha256=args.expected_source_freeze_sha256)
        write(args.output / "RUN_RESULT.json", result)
        print(json.dumps({key: result[key] for key in ("status", "wall_ns", "error") if key in result}))


if __name__ == "__main__":
    main()
