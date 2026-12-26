"""Bounded outer execution and complete child CPU/wall accounting for qualification."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fast", type=Path, default=HERE.parent/"r17_fast")
    parser.add_argument("--direct", type=Path, default=HERE.parent/"r17_direct")
    parser.add_argument("--output", type=Path, default=HERE/"qualification_results")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    command = [sys.executable, "-u", str(HERE/"qualify.py"), "--fast", str(args.fast.resolve()),
               "--direct", str(args.direct.resolve()), "--output", str((args.output/"artifacts").resolve())]
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    parent_before, wall_before = time.process_time_ns(), time.perf_counter_ns()
    timed_out = False
    with (args.output/"stdout.log").open("xb") as stdout, (args.output/"stderr.log").open("xb") as stderr:
        try:
            completed = subprocess.run(command, stdout=stdout, stderr=stderr, timeout=550, check=False)
            exit_code = completed.returncode
        except subprocess.TimeoutExpired:
            timed_out, exit_code = True, None
    wall_ns = time.perf_counter_ns()-wall_before
    parent_ns = time.process_time_ns()-parent_before
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    files = {str(p.relative_to(args.output)): {"bytes": p.stat().st_size,
             "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
             for p in sorted(args.output.rglob("*")) if p.is_file()}
    result = dict(schema="r18-gate-qualification-execution-v1", command=command,
                  exit_code=exit_code, timed_out=timed_out, timeout_seconds=550,
                  child_cpu_seconds=(after.ru_utime+after.ru_stime)-(before.ru_utime+before.ru_stime),
                  parent_observed_cpu_ns=parent_ns, wall_ns=wall_ns,
                  source_manifest_sha256=hashlib.sha256((HERE/"FROZEN_QUALIFICATION.json").read_bytes()).hexdigest(),
                  files=files, no_performance_claim=True,
                  scope="Complete qualification child CPU/wall including validation, shadow original decisions, rebuild checks and output writes; parent manifest finalization is outside the reported child.")
    with (args.output/"execution.json").open("x") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ("files", "command")}, sort_keys=True), flush=True)
    if exit_code != 0:
        raise SystemExit(exit_code if exit_code is not None and exit_code > 0 else 1)


if __name__ == "__main__":
    main()
