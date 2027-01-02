"""One bounded CPU count task. No optimizer, model update, or external dependency."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

sys.dont_write_bytecode = True
from wire import admission, check_frozen, encode_counts, require, sha, write_new
from frozen_hpv1.arithmetic import Budget
from frozen_hpv1.interval_statistics import interval_count_shard


def clock():
    return datetime.now(timezone.utc).isoformat()


def run(host):
    start, cpu_start, start_utc = time.perf_counter(), time.process_time(), clock()
    directory = Path(__file__).resolve().parent
    require(not (directory / "raw_counts.json").exists(), "single scientific execution")
    budget = Budget(2_000_000)
    protocol, bundle_digest, model, data, original_ids = admission(directory, budget)
    require(host in protocol["shards"], "undeclared host")
    indices = tuple(protocol["shards"][host]["positions"])
    admitted, admission_ops = time.perf_counter(), budget.operations
    count_started_cpu = time.process_time()
    summary = interval_count_shard(model, data, indices, protocol["count_bits"], budget)
    count_done, count_cpu = time.perf_counter(), time.process_time() - count_started_cpu
    require(summary.weight == len(indices), "original raw W")
    count_record = {"schema": "hepta.two-host-digits.raw-counts.v1", "host": host,
                    "protocol_sha256": sha((directory / "PROTOCOL.json").read_bytes()),
                    "bundle_manifest_sha256": bundle_digest,
                    "source_manifest_sha256": sha((directory / "SOURCE_MANIFEST.json").read_bytes()),
                    "original_train_ids": [original_ids[i] for i in indices],
                    "summary": encode_counts(summary)}
    raw = write_new(directory / "raw_counts.json", count_record)
    check_frozen(directory)
    end = time.perf_counter()
    cpu_model = None
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        for line in cpuinfo.read_text().splitlines():
            if line.startswith("model name"):
                cpu_model = line.split(":", 1)[1].strip()
                break
    receipt = {"schema": "hepta.two-host-digits.shard-receipt.v1", "host": host,
               "status": "completed", "science_executions": 1, "start_utc": start_utc,
               "end_utc": clock(), "cwd": str(directory), "pid": os.getpid(),
               "python": sys.version, "executable": sys.executable,
               "hostname": platform.node(), "platform": platform.platform(),
               "machine": platform.machine(), "cpu_model": cpu_model,
               "logical_cpus": os.cpu_count(), "rows_assigned": len(indices),
               "raw_weight": str(summary.weight), "parent": summary.parent,
               "dataset": summary.dataset, "precision": summary.precision,
               "protocol_sha256": count_record["protocol_sha256"],
               "bundle_manifest_sha256": bundle_digest, "raw_counts": raw,
               "budget": budget.receipt(),
               "cost": {"admission_wall_seconds": admitted-start,
                        "count_wall_seconds": count_done-admitted,
                        "count_cpu_seconds": count_cpu,
                        "serialize_and_postcheck_wall_seconds": end-count_done,
                        "worker_wall_seconds_after_imports": end-start,
                        "worker_cpu_seconds_after_imports": time.process_time()-cpu_start,
                        "admission_budget_operations": admission_ops,
                        "count_budget_operations": budget.operations-admission_ops,
                        "peak_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
               "scope": "frozen public-data responsibility counts; CPU; no training; no GPU use"}
    write_new(directory / "shard_receipt.json", receipt)
    print(json.dumps(receipt, sort_keys=True), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", required=True, choices=("rog", "desktop"))
    run(parser.parse_args().host)
