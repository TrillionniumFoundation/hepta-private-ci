"""Execute the frozen four-process owner qualification once in a fresh directory.

This command performs real HIA/SQLite execution. A failed phase is preserved and
stops the sequence; it never retries, resumes or overwrites an existing run.
"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback

from pair_fixture import HERE, require, sha, source_manifest, validate_source_freeze, write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("build", "numeric-evidence", "fair-inputs", "fair-pin", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--expected-fair-pin-sha256", required=True)
    args = parser.parse_args()
    args.output = args.output.resolve()
    source = args.fair_inputs.resolve(strict=True)
    require(source != args.output and source not in args.output.parents,
            "all new outputs must remain outside preserved scientific data")
    require(sha(args.fair_pin) == args.expected_fair_pin_sha256, "explicit preserved input pin")
    validate_source_freeze()
    args.output.mkdir(parents=True, exist_ok=False)
    evidence = args.output / "evidence"
    phases, started = [], time.perf_counter_ns()
    result = dict(schema="hepta.persistent-pair.four-process-run.v1", status="FAIL")
    snapshot = source_manifest()
    base = [sys.executable, str(HERE / "verify_owner.py"), "--evidence", str(evidence),
            "--build", str(args.build.resolve(strict=True)), "--numeric-evidence", str(args.numeric_evidence.resolve(strict=True)),
            "--fair-inputs", str(source), "--fair-pin", str(args.fair_pin.resolve(strict=True)),
            "--expected-fair-pin-sha256", args.expected_fair_pin_sha256]
    try:
        for phase, expected in (("live", 0), ("cold", 0), ("pending-kill", 79), ("pending-cold", 0)):
            command = [*base, "--phase", phase]
            begin = time.perf_counter_ns()
            log = args.output / (phase + ".log")
            with log.open("x") as stream:
                completed = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, check=False)
            phases.append(dict(phase=phase, argv=command, exit_code=completed.returncode,
                               expected_exit_code=expected, wall_ns=time.perf_counter_ns() - begin,
                               log_sha256=sha(log)))
            require(completed.returncode == expected, "unexpected phase exit; preserve this run without retry")
        require(source_manifest() == snapshot, "frozen source bytes unchanged across all four processes")
        write(evidence / "PHASE_EXITS.json", dict(status="PASS", phases=phases))
        command = [sys.executable, str(HERE / "check_owner_evidence.py"), "--evidence", str(evidence),
                   "--fair-inputs", str(source), "--output", str(args.output / "INDEPENDENT_CHECK.json")]
        log = args.output / "checker.log"
        with log.open("x") as stream:
            completed = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, check=False)
        result["checker"] = dict(argv=command, exit_code=completed.returncode, log_sha256=sha(log))
        require(completed.returncode == 0, "read-only evidence checker failed")
        result["status"] = "PASS"
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        result.update(phases=phases, wall_ns=time.perf_counter_ns() - started,
                      fair_input_pin_sha256=args.expected_fair_pin_sha256,
                      source_snapshot_digest=hashlib.sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest())
        write(args.output / "RUN_RESULT.json", result)
        print(json.dumps({key: result[key] for key in ("status", "wall_ns", "error") if key in result}))


if __name__ == "__main__":
    main()
