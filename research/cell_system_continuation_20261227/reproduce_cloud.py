"""Replay frozen sources and compare deterministic outputs with collected cloud runs."""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import time

SOURCE_HASHES = {
    "t1": "803f82904cf8140f5441920794746be19171385cd2cc31fc184323fb63479f76",
    "t2": "e88e6e06358288cd01c8be93af03543f8aa6661a6cfb732b220166b0888206a8",
}
JSON_FILES = {
    "t1": ["policies.json", "head_training_traces.json", "orders.json",
           "provided.json", "predictions.json", "paired_future_rows.json", "scores.json"],
    "t2": ["policies.json", "historical_E_actions.json", "historical_F_actions.json",
           "historical_comparisons_reproduced.json", "paired_comparisons.json",
           "pre_C_signature_bounds.json", "candidate_C_losses_rational.json",
           "source_metadata.json", "scores.json"],
}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def without_timing(value):
    if isinstance(value, dict):
        return {key: without_timing(item) for key, item in value.items()
                if not key.endswith("_seconds")}
    if isinstance(value, list):
        return [without_timing(item) for item in value]
    return value

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--cloud-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    source_dir = args.source_dir.resolve()
    cloud_dir = args.cloud_dir.resolve()
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    record = {"schema": "hepta.cell.cloud-replay-comparison.v1",
              "started_at_utc": datetime.now(timezone.utc).isoformat(),
              "python": sys.version, "platform": platform.platform(),
              "fresh_confirmation": False, "native_hia_execution": False,
              "new_agentd_acknowledgements": 0, "timings_pooled": False,
              "score_timing_exclusion": "Only dictionary keys ending in _seconds in T1 scores.json",
              "experiments": {}}
    failed = False
    try:
        for task in ("t1", "t2"):
            source = source_dir / ("cloud_entry.py" if task == "t1" else "cloud_entry_t2.py")
            if sha(source.read_bytes()) != SOURCE_HASHES[task]:
                raise ValueError("Frozen source hash mismatch: " + task)
            run = output / task
            run.mkdir()
            tick = time.perf_counter()
            process = subprocess.run([sys.executable, "-B", str(source)], cwd=run,
                                     capture_output=True, timeout=240, check=False)
            (run / "stdout.log").write_bytes(process.stdout)
            (run / "stderr.log").write_bytes(process.stderr)
            item = {"source_sha256": SOURCE_HASHES[task], "returncode": process.returncode,
                    "wall_seconds": time.perf_counter() - tick, "comparisons": []}
            record["experiments"][task] = item
            if process.returncode:
                failed = True
                continue
            reference = run / ("hepta_" + task + "_payload") / "runs" / (task + "_external")
            cloud = cloud_dir / task / "extracted" / "runs" / (task + "_external")
            for name in JSON_FILES[task]:
                left_bytes, right_bytes = (reference / name).read_bytes(), (cloud / name).read_bytes()
                left, right = json.loads(left_bytes), json.loads(right_bytes)
                if task == "t1" and name == "scores.json":
                    left, right = without_timing(left), without_timing(right)
                equal = left == right
                item["comparisons"].append({"file": name, "equal": equal,
                    "reference_sha256": sha(left_bytes), "cloud_sha256": sha(right_bytes)})
                failed = failed or not equal
            if task == "t2":
                left = gzip.decompress((reference / "future_forecasts.jsonl.gz").read_bytes())
                right = gzip.decompress((cloud / "future_forecasts.jsonl.gz").read_bytes())
                equal = left == right
                item["comparisons"].append({"file": "future_forecasts.jsonl.gz",
                    "comparison": "entire decompressed bytes", "equal": equal,
                    "reference_sha256": sha(left), "cloud_sha256": sha(right),
                    "rows": len(right.splitlines())})
                failed = failed or not equal
    except Exception as error:
        record["failure"] = {"type": type(error).__name__, "message": str(error)}
        failed = True
    record["all_comparisons_passed"] = not failed
    record["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    (output / "COMPARISON.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    print(json.dumps(record, indent=2, sort_keys=True))
    raise SystemExit(1 if failed else 0)

if __name__ == "__main__":
    main()
