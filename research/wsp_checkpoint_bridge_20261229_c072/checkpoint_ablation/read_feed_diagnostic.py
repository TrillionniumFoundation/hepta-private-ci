"""Read existing feed health without broker calls or service changes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import time


def safe(value):
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            if key in {"bid", "ask", "mid", "reference_mid", "raw_probs", "payload"} or any(s in key.lower() for s in ("password", "credential", "token", "secret")):
                continue
            if "path" in key or "directory" in key or key in {"last_segment", "active_segment"}:
                result[key + "_sha256"] = hashlib.sha256(str(item).encode()).hexdigest() if item is not None else None
            else:
                result[key] = safe(item)
        return result
    if isinstance(value, list):
        return [safe(v) for v in value]
    return value


def run(args):
    root = args.learning_root
    feed = root / "laya-resident-reset-1791349390533/input"
    report = {"schema": "hepta.existing-feed-readonly-diagnostic.v1", "at_unix_ms": int(time.time()*1000),
              "broker_calls_by_this_audit": 0, "service_restarts": 0, "source_mutations": 0}
    status = json.loads((feed / "status.json").read_text())
    report["feed_status"] = safe(status)
    segment = Path(status.get("active_segment") or status["last_segment"])
    report["active_segment_in_configured_feed_directory"] = segment.parent == feed
    child_pid = status.get("child_pid")
    report["collector_pid_exists"] = bool(child_pid and Path("/proc", str(child_pid)).exists())
    report["feed_pid_exists"] = Path("/proc/3221").exists()
    if Path("/proc/3221/cmdline").exists():
        command = Path("/proc/3221/cmdline").read_bytes().split(b"\0")
        config_path = Path(os.fsdecode(command[command.index(b"--config")+1]))
        config = json.loads(config_path.read_text())
        report["configured_feed_directory_matches"] = Path(config["feed_directory"]) == feed
        report["config_period_matches_feed_status"] = config["period_sha256"] == status["period_sha256"]
        report["feed_config_sha256"] = hashlib.sha256(config_path.read_bytes()).hexdigest()
        report["config_period_sha256"] = config["period_sha256"]
    collector = segment / "collector-status.json"
    if collector.exists():
        report["collector_status"] = safe(json.loads(collector.read_text()))
    source = segment / "quotes.jsonl"
    if source.exists():
        before = source.stat()
        with source.open("rb") as handle:
            handle.seek(max(0, before.st_size-65536))
            tail = handle.read(65536)
        failures = []
        for line in tail.splitlines():
            try:
                row = json.loads(line)
            except (ValueError, UnicodeDecodeError):
                continue
            if row.get("kind") == "FAILURE":
                failures.append({"at_ms": row.get("at_ms"), "data": safe(row.get("data"))})
        report["latest_existing_failure_records"] = failures[-5:]
        report["source_metadata"] = {"bytes": before.st_size, "mtime_unix_ms": int(before.st_mtime*1000),
                                     "read_was_bounded_tail": True, "not_an_immutable_whole_file_hash": True}
    readiness = root / "source-readiness" / status["period_sha256"] / "status.json"
    if readiness.exists():
        report["source_readiness"] = safe(json.loads(readiness.read_text()))
    guard = root / "resident-resource-guard-20261008/trainer-admission.json"
    if guard.exists():
        report["trainer_admission"] = safe(json.loads(guard.read_text()))
    with args.output.open("x") as handle:
        json.dump(report, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--learning-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())
