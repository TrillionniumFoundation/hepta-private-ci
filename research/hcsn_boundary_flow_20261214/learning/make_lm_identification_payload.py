"""Package the fixed-budget LM experiment without executing it."""
import base64
import argparse
import hashlib
import json
from pathlib import Path
import zlib

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", choices=("v1", "v2"), default="v1")
    args = parser.parse_args()
    names = ("train_lm_identification.py", "lm_identification_protocol_" + args.version + ".json",
             "train_system_identification.py", "torch_crosscheck.py",
             "system_identification_protocol_v1.json", "independent_review.py",
             "replay_system_identification.py")
    paths = {name: HERE / name for name in names}
    paths["liquidity_field_table_v1.json"] = HERE.parent / "reference/liquidity_field_table_v1.json"
    archive, manifest = {}, {}
    for name, path in paths.items():
        data = path.read_bytes()
        manifest[name] = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
        archive[name] = {**manifest[name], "data": base64.b64encode(data).decode()}
    packed = base64.b64encode(zlib.compress(json.dumps(archive).encode(), 9)).decode()
    payload = '''"""Frozen official-runtime LM system identification payload."""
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
root = Path.cwd() / "hcsn_lm_identification_SPECVERSION"
root.mkdir(exist_ok=False)
for name, item in archive.items():
    data = base64.b64decode(item["data"])
    if hashlib.sha256(data).hexdigest() != item["sha256"] or len(data) != item["bytes"]:
        raise ValueError("embedded source identity")
    (root / name).write_bytes(data)
sys.path.insert(0, str(root))
import train_lm_identification
train_lm_identification.main([
    "--lm-protocol", str(root / "lm_identification_protocol_SPECVERSION.json"),
    "--protocol", str(root / "system_identification_protocol_v1.json"),
    "--table", str(root / "liquidity_field_table_v1.json"),
    "--output", str(root / "lm_identification_result_SPECVERSION.json"),
    "--progress", str(root / "lm_identification_progress_SPECVERSION.jsonl")
], payload_started=STARTED)
'''
    payload = payload.replace("SPECVERSION", args.version)
    output = HERE / ("lm_identification_payload_" + args.version + ".py")
    receipt = HERE / ("lm_identification_payload_manifest_" + args.version + ".json")
    if output.exists() or receipt.exists():
        raise FileExistsError("frozen payload or manifest exists")
    output.write_text(payload)
    result = {"schema": "hcsn-lm-identification-payload-v1", "sources": manifest,
              "payload": {"sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
                          "bytes": output.stat().st_size},
              "device": "cpu", "internal_budget_seconds": 240,
              "official_job_limit_seconds": 600, "execution_by_builder": False}
    receipt.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
