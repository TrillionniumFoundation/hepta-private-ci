"""Freeze the prospective paired experiment source and standalone payload.

The builder performs no prospective training, optimization, or loss evaluation.
"""
import base64
import hashlib
import json
from pathlib import Path
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def main():
    source_names = (
        "learning/run_prospective_confirmation.py", "learning/confirmation_optimizers.py",
        "learning/shared_identification_core.py", "learning/confirmation_preflight.py",
        "learning/independent_review.py", "learning/box_qp.py", "learning/freeze_confirmation.py",
        "learning/prospective_confirmation_protocol_v1.json", "learning/box_gn_identification_protocol_v1.json",
        "learning/system_identification_protocol_v1.json", "learning/make_confirmation_payload.py",
        "results/system_identification.cpu.v1.json", "reference/liquidity_field_table_v1.json")
    source_manifest = HERE / "prospective_confirmation_manifest_v1.json"
    output = HERE / "prospective_confirmation_payload_v1.py"
    receipt = HERE / "prospective_confirmation_payload_receipt_v1.json"
    if source_manifest.exists() or output.exists() or receipt.exists():
        raise FileExistsError("frozen source manifest, payload, or receipt exists")
    manifest = {"schema": "hcsn-prospective-confirmation-source-manifest-v1",
                "frozen_before_confirmation_execution": True,
                "files_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in source_names}}
    with source_manifest.open("x") as stream:
        stream.write(json.dumps(manifest, indent=2, allow_nan=False) + "\n")
    archive = {}
    for name in (*source_names, "learning/prospective_confirmation_manifest_v1.json"):
        data = (ROOT / name).read_bytes()
        archive[name] = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                         "data": base64.b64encode(data).decode()}
    packed = base64.b64encode(zlib.compress(json.dumps(archive).encode(), 9)).decode()
    payload = '''"""Frozen official CPU same-core prospective comparison payload."""
import time
STARTED = time.perf_counter()
import base64
import hashlib
import json
from pathlib import Path
import sys
import zlib

PACKED = "''' + packed + '''"
archive = json.loads(zlib.decompress(base64.b64decode(PACKED)))
root = Path.cwd() / "hcsn_prospective_confirmation_v1"
root.mkdir(exist_ok=False)
for name, item in archive.items():
    data = base64.b64decode(item["data"])
    if hashlib.sha256(data).hexdigest() != item["sha256"] or len(data) != item["bytes"]:
        raise ValueError("embedded source identity")
    destination = root / name
    destination.parent.mkdir(exist_ok=True, parents=True)
    with destination.open("xb") as stream:
        stream.write(data)
sys.path.insert(0, str(root / "learning"))
import run_prospective_confirmation
run_prospective_confirmation.main([
    "--protocol", str(root / "learning/prospective_confirmation_protocol_v1.json"),
    "--box-protocol", str(root / "learning/box_gn_identification_protocol_v1.json"),
    "--manifest", str(root / "learning/prospective_confirmation_manifest_v1.json"),
    "--historical-protocol", str(root / "learning/system_identification_protocol_v1.json"),
    "--archived-result", str(root / "results/system_identification.cpu.v1.json"),
    "--table", str(root / "reference/liquidity_field_table_v1.json"),
    "--output", str(root / "prospective_confirmation_result_v1.json"),
    "--progress", str(root / "prospective_confirmation_progress_v1.jsonl")
], payload_started=STARTED)
'''
    with output.open("x") as stream:
        stream.write(payload)
    result = {"schema": "hcsn-prospective-confirmation-payload-v1",
              "source_manifest_sha256": hashlib.sha256(source_manifest.read_bytes()).hexdigest(),
              "sources": {name: {key: item[key] for key in ("sha256", "bytes")} for name, item in archive.items()},
              "payload": {"sha256": hashlib.sha256(output.read_bytes()).hexdigest(), "bytes": output.stat().st_size},
              "device": "cpu", "dtype": "float64", "threads": 1,
              "planned_tasks": 2, "timing_pairs_per_task": 3,
              "internal_budget_seconds": 480, "official_job_limit_seconds": 600,
              "execution_by_builder": False, "new_confirmation_data_evaluated_by_builder": False}
    with receipt.open("x") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: result[key] for key in ("source_manifest_sha256", "payload", "planned_tasks", "timing_pairs_per_task", "execution_by_builder")}))


if __name__ == "__main__":
    main()
