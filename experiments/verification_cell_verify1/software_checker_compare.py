"""AB/BA cost experiment with genuinely fresh policy/encoder/oracle processes."""

import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

from .model_protocol import canonical, file_sha
from .software_checker_audit import audit_worker
from .software_pair_protocol import pair_cases
from .software_service import read_pinned, validate_bundle


def child_cpu_ns():
    value = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round((value.ru_utime + value.ru_stime)*1e9)


def run(root, assets, assets_sha):
    root = Path(root)
    protocol_path, checkpoint = root/"frozen/PROTOCOL.json", root/"frozen/checkpoint.json"
    protocol = json.loads(protocol_path.read_text())
    if protocol["schema"] != "hepta.exact-checker-model-ranking-cost-protocol.v1":
        raise ValueError("frozen actual cost study required")
    for name, key in (("software_tasks.py", "software_tasks_sha256"),
                      ("software_pair_protocol.py", "software_pair_protocol_sha256")):
        if file_sha(Path(__file__).with_name(name)) != protocol[key]:
            raise ValueError("original public source generator changed")
    bundle = validate_bundle(read_pinned(checkpoint, protocol["checkpoint_sha256"]))
    settings = protocol["pair_construction"]
    cohort_started, cohort_cpu = time.perf_counter_ns(), time.process_time_ns()
    cohort = pair_cases(settings["seed"], settings["groups_per_family"], settings["slot_base"], settings["split"])
    cohort_path = root/"cohort.json"
    with cohort_path.open("x") as stream:
        stream.write(canonical(cohort)+"\n")
    cohort_cost = dict(wall_ns=time.perf_counter_ns()-cohort_started, cpu_ns=time.process_time_ns()-cohort_cpu,
                       original_outcome_files_read=0, original_feature_files_read=0)
    result = dict(schema="hepta.exact-checker-actual-cost-result.v1", status="STARTED",
        protocol_sha256=file_sha(protocol_path), checkpoint_sha256=file_sha(checkpoint),
        cohort_sha256=file_sha(cohort_path), cohort_cost=cohort_cost, workers=[], unique_source_pairs=12,
        new_independent_source_pairs=0, new_fits=0, historical_training="original pinned frozen readouts; not new training")
    started, cpu, children = time.perf_counter_ns(), time.process_time_ns(), child_cpu_ns()
    for block in protocol["blocks"]:
        for strategy in block["policy_order"]:
            directory = root/"runs"/block["id"]/strategy
            arguments = [sys.executable, "-m", "experiments.verification_cell_verify1.software_checker_worker",
                "--strategy", strategy, "--block", block["id"], "--protocol", str(protocol_path),
                "--protocol-sha", file_sha(protocol_path), "--cohort", str(cohort_path),
                "--cohort-sha", file_sha(cohort_path), "--checkpoint", str(checkpoint),
                "--assets", str(assets), "--assets-sha", assets_sha, "--output", str(directory)]
            begin, parent_cpu, before_children = time.perf_counter_ns(), time.process_time_ns(), child_cpu_ns()
            timeout = None
            try:
                process = subprocess.run(arguments, cwd=root, capture_output=True, text=True, timeout=240,
                    env={**os.environ, "OMP_NUM_THREADS": "4", "OPENBLAS_NUM_THREADS": "4", "TOKENIZERS_PARALLELISM": "false"})
                stdout, stderr, code = process.stdout, process.stderr, process.returncode
            except subprocess.TimeoutExpired as error:
                timeout = dict(seconds=240, partial_outputs=True)
                decode = lambda value: value.decode(errors="replace") if isinstance(value, bytes) else value or ""
                stdout, stderr, code = decode(error.stdout), decode(error.stderr), None
            outer = dict(wall_ns=time.perf_counter_ns()-begin, parent_cpu_ns=time.process_time_ns()-parent_cpu,
                child_cpu_ns=child_cpu_ns()-before_children, exit_code=code, timeout=timeout)
            directory.mkdir(parents=True, exist_ok=True)
            (directory/"stdout.txt").write_text(stdout)
            (directory/"stderr.txt").write_text(stderr)
            measured = json.loads((directory/"result.json").read_text()) if (directory/"result.json").exists() else None
            record = dict(block=block["id"], strategy=strategy, cold_process_cost=outer, result=measured)
            result["workers"].append(record)
            if code != 0 or measured is None or measured["status"] != "COMPLETED":
                result["status"] = "FAILED"
                break
            audit = audit_worker(directory, cohort, bundle, strategy)
            (directory/"audit.json").write_text(canonical(audit)+"\n")
            record["audit"] = audit
            if not audit["gates"]["all_pass"]:
                result["status"] = "FAILED"
                break
            print(canonical(dict(phase="checker_worker_complete", block=block["id"], strategy=strategy,
                oracle_calls=measured["oracle_attempts"], actual_forwards=measured["actual_inference_counters"]["forward_passes"],
                cold_wall_seconds=outer["wall_ns"]/1e9)), flush=True)
        if result["status"] == "FAILED":
            break
    if len(result["workers"]) == 4 and result["status"] != "FAILED":
        result["status"] = "COMPLETED"
    result["driver_interval_cost"] = dict(wall_ns=time.perf_counter_ns()-started,
        parent_cpu_ns=time.process_time_ns()-cpu, child_cpu_ns=child_cpu_ns()-children,
        scope="four fresh worker invocations plus retained audit/serialization; model-required provider setup is separate")
    result["actual_totals"] = dict(
        model_forwards=sum((w["result"] or {}).get("actual_inference_counters", {}).get("forward_passes", 0) for w in result["workers"]),
        oracle_attempts=sum((w["result"] or {}).get("oracle_attempts", 0) for w in result["workers"]))
    (root/"MEASUREMENTS.json").write_text(canonical(result)+"\n")
    return result
