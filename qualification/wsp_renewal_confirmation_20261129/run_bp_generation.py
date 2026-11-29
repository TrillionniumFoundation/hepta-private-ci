"""Seal all CPU allowances, then execute exactly one owned process per parent."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, allow_nan=False, separators=(",", ":"))
        stream.write("\n")


def read_child_result(path, code, timeout):
    outcome = dict(admitted=False, routing="KEEP")
    try:
        raw = Path(path).read_bytes()
        outcome["child_result_sha256"] = hashlib.sha256(raw).hexdigest()
        child = json.loads(raw)
        if not isinstance(child, dict) or not isinstance(child["admitted"], bool):
            raise ValueError("complete typed child result required")
        outcome["child_result"] = child
        outcome["admitted"] = code == 0 and not timeout and child["admitted"]
        outcome["routing"] = "BP_Q147" if outcome["admitted"] else "KEEP"
    except Exception:
        outcome["result_read_error"] = traceback.format_exc()
        outcome["partial_operation_counts"] = "UNKNOWN within129 objective calls and128 updates; process CPU recorded"
    return outcome


def main(args):
    started, cpu = time.monotonic(), time.process_time()
    protocol_path = ROOT / "BASELINE_EXECUTION_PROTOCOL.json"
    protocol = json.loads(protocol_path.read_text())
    for name, expected in protocol["source_sha256"].items():
        if digest(ROOT / name) != expected:
            raise ValueError("baseline execution source changed")
    if digest(ROOT / "PROTOCOL_DESIGN.json") != protocol["design_sha256"]:
        raise ValueError("prespecified confirmation design changed")
    if (digest(args.v2_result) != protocol["v2_actual_result_sha256"]
            or digest(args.active_result) != protocol["v3_actual_result_sha256"]):
        raise ValueError("actual prior parent-cost evidence changed")
    if any(os.environ.get(name) != "1" for name in protocol["single_thread_env"]):
        raise ValueError("fixed single-thread environment required")
    import masked_bp
    v2, active = json.loads(args.v2_result.read_text()), json.loads(args.active_result.read_text())
    parents = {}
    for fit in protocol["fits"]:
        old, new = float(v2["parents"][str(fit)]["cpu_seconds"]), float(active["parents"][str(fit)]["cpu_seconds"])
        parents[str(fit)] = dict(v2_entire_parent_cpu=old, active_entire_parent_cpu=new,
            allowance_seconds=masked_bp.allowance(old, new))
    if {fit: row["allowance_seconds"] for fit, row in parents.items()} != protocol["expected_allowances_seconds"]:
        raise ValueError("prior source costs imply a different prespecified allowance")
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    budgets = dict(schema="hepta-confirmation-bp-allowances-v1", parents=parents,
        execution_protocol_sha256=digest(protocol_path),
        v2_result_sha256=digest(args.v2_result), v3_result_sha256=digest(args.active_result),
        method="min(120,ceil(4*max(entire V2 parent CPU,entire active parent CPU))/4)",
        original_design_sha256=protocol["design_sha256"],
        frozen_before_all_new_bp=True, new_worlds=0)
    budget_file = args.output / "BUDGETS_FROZEN.json"
    save(budget_file, budgets)
    budget_sha = digest(budget_file)
    outcomes = {}
    for fit in protocol["fits"]:
        seconds = parents[str(fit)]["allowance_seconds"]
        hard = math.ceil(seconds) + 1
        claim = dict(fit=fit, allowance_seconds=seconds, hard_process_cpu_seconds=hard,
            wall_seconds=120, address_space_bytes=2 * 1024**3,
            budget_receipt_sha256=budget_sha, retries=0)
        save(args.output / (str(fit) + "_CLAIM.json"), claim)

        def limits():
            resource.setrlimit(resource.RLIMIT_CPU, (hard, hard))
            resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})

        command = [sys.executable, "-B", str(ROOT / "bp_parent.py"),
            "--inputs", str(args.inputs), "--pinned", str(args.pinned),
            "--original-protocol", str(args.original_protocol),
            "--budgets", str(budget_file), "--budgets-sha", budget_sha,
            "--fit", str(fit), "--output", str(args.output / str(fit))]
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        wall = time.monotonic()
        execution_error = None
        try:
            with (args.output / (str(fit) + ".stdout")).open("xb") as out:
                with (args.output / (str(fit) + ".stderr")).open("xb") as err:
                    result = subprocess.run(command, stdout=out, stderr=err,
                        preexec_fn=limits, timeout=120, check=False)
                    code, timeout = result.returncode, False
        except subprocess.TimeoutExpired:
            code, timeout = None, True
        except Exception:
            code, timeout = None, False
            execution_error = traceback.format_exc()
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        outcome = dict(claim=claim, returncode=code, timeout=timeout,
            child_process_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
            wall_seconds=time.monotonic()-wall, retries=0, admitted=False, routing="KEEP")
        if execution_error is not None:
            outcome["execution_error"] = execution_error
        result_path = args.output / str(fit) / "RESULT.json"
        outcome.update(read_child_result(result_path, code, timeout))
        save(args.output / (str(fit) + "_PROCESS_RESULT.json"), outcome)
        outcomes[str(fit)] = outcome
    result = dict(schema="hepta-renewal-confirmation-bp-generation-v1", parents=outcomes,
        frozen_budget_sha256=budget_sha, execution_protocol_sha256=digest(protocol_path),
        wall_seconds=time.monotonic()-started, supervisor_cpu_seconds=time.process_time()-cpu,
        exact_equal_actual_cpu_claimed=False, future_worlds=0, production_promotions=0)
    save(args.output / "RESULT.json", result)
    print(json.dumps({key: value["routing"] for key, value in outcomes.items()}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("inputs", "pinned", "original-protocol", "v2-result", "active-result", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    main(parser.parse_args())
