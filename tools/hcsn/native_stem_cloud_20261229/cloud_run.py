"""Execute exact native continuations from transferred local checkpoints."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time

from tools.hcsn.native_stem_20261229.cli import REQUEST_SCHEMA
from tools.hcsn.native_stem_20261229.state import digest, encoded, parse_json, publish_new, read_regular


ROOT = Path(__file__).resolve().parents[3]
FROZEN_STATE_SHA256 = "844cfc64faf24a5df92d8874875d7e8c30ad2b8604bcc76c1666de9ecc521f0d"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def run(plan_path, output):
    started = time.perf_counter()
    plan_raw = read_regular(plan_path, 4 * 1024 * 1024)
    plan = parse_json(plan_raw)
    require(plan["schema"] == "hepta.hcsn.native-phase.cross-environment-plan.v1",
            "transfer plan schema")
    require(digest((ROOT / "tools/hcsn/native_stem_20261229/state.py").read_bytes()) ==
            plan["state_source_sha256"] == FROZEN_STATE_SHA256, "frozen driver changed")
    output = Path(output).resolve()
    output.mkdir(exist_ok=False)
    (output / "requests").mkdir()
    (output / "runs").mkdir()
    records = []
    for item in plan["experiments"]:
        source = ROOT / item["checkpoint_path"]
        request = dict(schema=REQUEST_SCHEMA, operation=item["operation"],
                       checkpoint=str(source), reference=item["reference"], controls=item["controls"])
        if item["operation"] == "fork":
            request["branch_id"] = item["branch_id"]
        name = item["name"]
        request_path = output / "requests" / (name + ".json")
        publish_new(request_path, encoded(request))
        destination = output / "runs" / name
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        began = time.perf_counter()
        completed = subprocess.run(
            [sys.executable, "-B", "-m", "tools.hcsn.native_stem_20261229.cli",
             "--request", str(request_path), "--output", str(destination)],
            cwd=ROOT, capture_output=True, timeout=45)
        elapsed = time.perf_counter() - began
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        publish_new(output / (name + ".stderr.log"), completed.stderr)
        require(completed.returncode == 0, name + " worker failed")
        receipt = parse_json(read_regular(destination / "RECEIPT.json"))
        trace_raw = read_regular(destination / "TRACE.json", 4 * 1024 * 1024)
        trace = parse_json(trace_raw)
        checkpoint_raw = read_regular(destination / "CHECKPOINT.json")
        expected_raw = read_regular(ROOT / item["expected_checkpoint_path"])
        require(trace["outputs"] == item["expected_outputs"] and trace["controls"] == item["controls"],
                name + " complete native trajectory differs across environments")
        require(checkpoint_raw == expected_raw,
                name + " checkpoint bytes differ across environments")
        require(receipt["native_calls"] == receipt["committed_steps"] == len(item["controls"]),
                name + " incomplete native work")
        require(receipt["trace_sha256"] == digest(trace_raw) and
                receipt["checkpoint"]["checkpoint_sha256"] == digest(checkpoint_raw) and
                receipt["kernel_binding"] == plan["kernel_binding"],
                name + " artifact binding differs")
        require(parse_json(completed.stdout) == receipt, name + " terminal receipt differs")
        records.append(dict(name=name, operation=item["operation"],
                            native_calls=receipt["native_calls"], return_code=completed.returncode,
                            complete_outputs_equal_local=True, complete_checkpoint_bytes_equal_local=True,
                            checkpoint=receipt["checkpoint"], trace_sha256=digest(trace_raw),
                            wall_seconds_including_process_and_fsync=elapsed,
                            child_user_cpu_seconds=after.ru_utime-before.ru_utime,
                            child_system_cpu_seconds=after.ru_stime-before.ru_stime))
    require(len(records) == plan["expected_worker_processes"] and
            sum(row["native_calls"] for row in records) == plan["expected_native_calls"],
            "planned cross-environment workload incomplete")
    result = dict(schema="hepta.hcsn.native-phase.cross-environment-result.v1",
                  observed_at=datetime.now(timezone.utc).isoformat(), passed=True,
                  python=platform.python_version(), platform=platform.platform(),
                  plan_sha256=digest(plan_raw), state_source_sha256=FROZEN_STATE_SHA256,
                  kernel_binding=plan["kernel_binding"], worker_processes=len(records),
                  native_calls=sum(row["native_calls"] for row in records), runs=records,
                  wall_seconds_before_report_publish=time.perf_counter()-started,
                  independent_native_refinement_proved=False, full_foundation_model_native=False,
                  production_owner_authority=False, runtime_slot_changed=False,
                  scope="actual transferred-checkpoint restore/fork, with full integer outputs and checkpoint bytes")
    publish_new(output / "RESULT.json", encoded(result))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.plan, args.output)
    print(json.dumps({key: value for key, value in result.items() if key != "runs"}, sort_keys=True))


if __name__ == "__main__":
    main()
