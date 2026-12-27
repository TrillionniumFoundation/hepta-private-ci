"""Run the unchanged two scientific aggregators and independent final acceptance."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def run(args):
    audit = json.loads(args.audit.read_text())
    if not audit["complete"] or audit["complete_scientific_shards"] != 60 or audit["complete_pairs"] != 30:
        raise ValueError("All60 audited scientific shards are required")
    if audit["publication_record_sha256"] != digest(args.publication_record):
        raise ValueError("Audit and publication differ")
    directories = {study: [] for study in ("r2", "r3")}
    for item in audit["shards"]:
        directory = Path(item["directory"])
        if digest(directory / "FILE_MANIFEST.json") != item["manifest_sha256"]:
            raise ValueError("Audited shard manifest changed")
        directories[item["study"]].append(directory)
    common = ["--input-root", str(args.input_root), "--legacy-source", str(args.legacy_source),
              "--publication-record", str(args.publication_record), "--dataset", "mnist_test"]
    commands = {
        "r2": [sys.executable, str(args.r2_source / "run_experiment.py"), "--phase", "aggregate",
               "--method", str(args.r2_method), "--output", str(args.output / "r2")] + common,
        "r3": [sys.executable, str(args.joint_evaluation_source / "evaluate_joint.py"), "--phase", "aggregate",
               "--r2-source", str(args.r2_source), "--r2-method", str(args.r2_method),
               "--joint-source", str(args.joint_source), "--output", str(args.output / "r3")] + common}
    for study in commands:
        for directory in directories[study]:
            commands[study] += ["--evaluation-dir", str(directory)]
    parity = [sys.executable, str(Path(__file__).with_name("verify_shared_baseline.py")),
              "--publication-record", str(args.publication_record), "--dataset", "mnist_test",
              "--output", str(args.output / "SHARED_BASELINE_PARITY.json")]
    for study in ("r2", "r3"):
        for directory in directories[study]:
            parity += ["--" + study, str(directory)]
    commands["shared_baseline_parity"] = parity
    commands["descriptive_diagnostics"] = [sys.executable, str(Path(__file__).with_name("aggregate_diagnostics.py")),
        "--audit", str(args.audit), "--output", str(args.output / "DESCRIPTIVE_DIAGNOSTICS.json")]
    args.output.mkdir(parents=True, exist_ok=False)
    receipts = {}
    for name, command in commands.items():
        started = time.monotonic()
        with (args.output / (name + ".stdout.log")).open("xb") as stdout, (args.output / (name + ".stderr.log")).open("xb") as stderr:
            status = subprocess.run(command, stdout=stdout, stderr=stderr, check=False).returncode
        receipts[name] = {"exit_code": status, "wall_seconds": time.monotonic() - started}
    complete = len(receipts) == 4 and all(record["exit_code"] == 0 for record in receipts.values())
    record = {"schema": "hepta.ndu.frozen-aggregate-execution.v1", "complete": complete,
              "receipts": receipts, "audit_sha256": digest(args.audit), "source_sha256": digest(__file__),
              "publication_record_sha256": digest(args.publication_record),
              "scientific_sources_modified": False, "new_contrasts_added": False}
    (args.output / "AGGREGATION_RECEIPT.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"complete": complete, "output": str(args.output)}), flush=True)
    if not complete:
        raise SystemExit(2)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("audit", "publication-record", "r2-source", "r2-method", "joint-source", "joint-evaluation-source", "input-root", "legacy-source", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    run(parser.parse_args())
