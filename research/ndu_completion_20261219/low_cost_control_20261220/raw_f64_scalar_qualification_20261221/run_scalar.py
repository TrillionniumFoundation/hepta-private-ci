"""Serial build then single worker, each with an actual OS wait receipt."""
import datetime
import json
from pathlib import Path
import subprocess
import sys
sys.dont_write_bytecode = True
import time
import traceback

from common import (HERE, PLAN, complete_files, dump, forwarded, identity, members, parser, require, verify)


def run_child(stage, command, output, child):
    started = time.monotonic()
    receipt = dict(schema="hepta.raw-f64-scalar.child-exit.v1", stage=stage, command=command,
        output_directory=str(child), started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        validated=False, actual_exit_code=None, automatic_retry=False)
    dump(output / (stage + ".START.json"), receipt)
    with (output / (stage + ".stdout.log")).open("xb") as stdout, (output / (stage + ".stderr.log")).open("xb") as stderr:
        process = subprocess.Popen(command, stdout=stdout, stderr=stderr)
        dump(output / (stage + ".CREATED.json"), dict(pid_from_popen=process.pid, command=command))
        receipt["actual_exit_code"] = process.wait()
    receipt.update(elapsed_seconds=time.monotonic() - started,
        stdout=identity(output / (stage + ".stdout.log")), stderr=identity(output / (stage + ".stderr.log")),
        ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    try:
        require(receipt["actual_exit_code"] == 0, "Child process did not exit zero: " + stage)
        receipt["manifest"] = identity(child / "MANIFEST.json")
        complete_files(child, receipt["manifest"]["sha256"])
        receipt["result"] = identity(child / "RESULT.json")
        result = json.loads((child / "RESULT.json").read_bytes())
        require(result["schema"] == "hepta.raw-f64-scalar." + stage + ".v1"
                and result["passed"] is True and result["exit_code"] == 0, "Child scientific result did not pass")
        receipt["validated"] = True
    except BaseException:
        receipt["validation_failure"] = traceback.format_exc()
    completion = output / (stage.upper() + "_EXIT.json")
    dump(completion, receipt)
    require(receipt["validated"] is True, "First failed stage stops the remaining plan: " + stage)
    return receipt, completion


def main():
    options = parser(__doc__)
    options.add_argument("--output", type=Path, required=True)
    args = options.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    start, code = time.monotonic(), 1
    record = dict(schema="hepta.raw-f64-scalar.driver.v1", command=sys.argv, automatic_retry=False,
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), attempted=[], completed=[],
        source_freeze_sha256=args.freeze_sha256, expected_plan=PLAN)
    dump(output / "START.json", record)
    try:
        record["identity_before"] = verify(args)
        build_root, worker_root = output / "build", output / "worker"
        build_command = [sys.executable, "-B", str(HERE / "build_scalar.py"), *forwarded(args), "--output", str(build_root)]
        record["attempted"].append("build")
        built, completion = run_child("build", build_command, output, build_root)
        record["completed"].append("build")
        worker_command = [sys.executable, "-B", str(HERE / "worker.py"), *forwarded(args),
            "--build", str(build_root), "--build-manifest-sha256", built["manifest"]["sha256"],
            "--build-completion", str(completion), "--build-completion-sha256", identity(completion)["sha256"],
            "--output", str(worker_root)]
        record["attempted"].append("worker")
        worked, completion = run_child("worker", worker_command, output, worker_root)
        record["completed"].append("worker")
        result = json.loads((worker_root / "RESULT.json").read_bytes())
        require(result["calls_attempted"] == result["calls_returned"] == result["calls_verified"] == PLAN["native_calls"]
                and result["group_counts"] == PLAN["groups"] and result["status_counts"] == PLAN["statuses"]
                and result["per_scale_calls"] == PLAN["per_scale_calls"]
                and result["per_scale_success"] == PLAN["per_scale_success"], "Final worker inventory differs")
        record["counts"] = {name: result[name] for name in ("calls_verified", "group_counts", "status_counts",
                                                           "per_scale_calls", "per_scale_success")}
        record["worker_manifest"] = worked["manifest"]
        code = 0
    except BaseException:
        record["failure"] = traceback.format_exc()
        print(record["failure"], file=sys.stderr, flush=True)
    try:
        record["identity_after"] = verify(args)
        require(record["identity_before"] == record["identity_after"], "Driver input identity changed")
    except BaseException:
        code = 1
        record["identity_after_failure"] = traceback.format_exc()
    record.update(passed=code == 0, exit_code=code, elapsed_seconds=time.monotonic() - start,
        not_started=[name for name in ("build", "worker") if not (output / (name + ".CREATED.json")).exists()],
        ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    dump(output / "RESULT.json", record)
    dump(output / "MANIFEST.json", members(output))
    print(json.dumps(dict(passed=code == 0, exit_code=code, completed=record["completed"])), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
