#!/usr/bin/env python3
"""Prepare synthetic inputs or verify retained cross-host receipts locally.

Remote execution uses the MCP process API documented in RESULTS.md. This driver
does not contact remote machines; it independently recomputes exact moments.
"""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def prepare():
    source = (ROOT / "worker.py").read_bytes()
    native_raw = (ROOT.parent / "evidence" / "native_input.json").read_bytes()
    native = json.loads(native_raw)
    rows = [row for shard in native["shards"] for row in shard]
    contract = {key: value for key, value in native.items() if key != "shards"}
    manifest = {
        "schema": "hepta.cross-host-q48-manifest.v1",
        "source": "../evidence/native_input.json, synthetic problem seed 101",
        "source_native_input_sha256": sha(native_raw),
        "worker_source_sha256": sha(source),
        "reference_source_sha256": sha(Path(__file__).read_bytes()),
        "contract_sha256": sha(encoded(contract)),
        "partition": "original flattened row index modulo two; even main, odd desktop",
        "total_rows": len(rows),
        "feature_width": contract["feature_width"],
        "action_count": len(contract["action_ids"]),
        "executable": "/usr/bin/python3",
        "argv_before_worker_source": ["-I", "-S", "-c"],
        "timeout_seconds": 60,
        "shell": False,
        "workload": "single-thread Python integers; no native BLAS or worker threads",
        "hosts": {},
    }
    for parity, host in enumerate(("main", "desktop")):
        payload = {
            "schema": "hepta.cross-host-q48-input.v1",
            "host_alias": host,
            "contract": contract,
            "rows": rows[parity::2],
        }
        raw = encoded(payload) + b"\n"
        if len(raw) >= 100000:
            raise ValueError("per-host input cap")
        (ROOT / (host + "_input.json")).write_bytes(raw)
        manifest["hosts"][host] = {
            "input_file": host + "_input.json",
            "input_sha256": sha(raw),
            "input_bytes": len(raw),
            "rows": len(payload["rows"]),
            "idempotency_key": "hepta-q48-v1-" + host + "-" + sha(source + raw)[:24],
        }
    (ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"prepared": True, "rows": len(rows), "hosts": manifest["hosts"]}))


def reference(rows, width, actions):
    # Independent column-dot implementation; remote worker uses row updates.
    columns = [[row["features_q24"][j] for row in rows] for j in range(width)]
    columns.append([1 << 24] * len(rows))
    targets = [[row["targets_q24"][a] for row in rows] for a in range(actions)]
    gram = [[sum(a * b for a, b in zip(left, right)) for right in columns] for left in columns]
    rhs = [[sum(a * b for a, b in zip(left, target)) for target in targets] for left in columns]
    return gram, rhs


def verify(native_binary=None):
    manifest = read_json(ROOT / "manifest.json")
    if sha((ROOT / "worker.py").read_bytes()) != manifest["worker_source_sha256"]:
        raise ValueError("worker source changed")
    if sha(Path(__file__).read_bytes()) != manifest["reference_source_sha256"]:
        raise ValueError("reference source changed")
    native_raw = (ROOT.parent / "evidence" / "native_input.json").read_bytes()
    if sha(native_raw) != manifest["source_native_input_sha256"]:
        raise ValueError("source input changed")
    native = json.loads(native_raw)
    all_rows = [row for shard in native["shards"] for row in shard]
    all_ids = {row["sample_id"] for row in all_rows}
    if len(all_ids) != len(all_rows):
        raise ValueError("source samples duplicate")
    width, actions = manifest["feature_width"], manifest["action_count"]
    central_gram, central_rhs = reference(all_rows, width, actions)
    merged_gram = [[0] * (width + 1) for _ in range(width + 1)]
    merged_rhs = [[0] * actions for _ in range(width + 1)]
    seen, native_shards, host_summary = set(), [], []
    for host, metadata in manifest["hosts"].items():
        raw = (ROOT / metadata["input_file"]).read_bytes()
        if sha(raw) != metadata["input_sha256"]:
            raise ValueError("host input changed")
        payload = json.loads(raw)
        if sha(encoded(payload["contract"])) != manifest["contract_sha256"]:
            raise ValueError("incompatible contract")
        receipt = read_json(ROOT / (host + "_receipt.json"))
        if receipt["host_alias"] != host or receipt["status"] != "succeeded":
            raise ValueError("host status")
        if receipt["exit_code"] != 0 or receipt["output_complete"] is not True:
            raise ValueError("incomplete or unsuccessful output")
        stdout = receipt["stdout"]
        if len(stdout.encode()) > 16384:
            raise ValueError("output size")
        result = json.loads(stdout)
        identifiers = {row["sample_id"] for row in payload["rows"]}
        if len(identifiers) != len(payload["rows"]) or seen & identifiers:
            raise ValueError("duplicate samples across hosts")
        seen.update(identifiers)
        if result["host_alias"] != host or result["sample_count"] != len(identifiers):
            raise ValueError("host or sample count")
        if result["sample_ids_sha256"] != sha(encoded(sorted(identifiers))):
            raise ValueError("sample digest")
        if result["input_sha256"] != sha(raw) or result["contract_sha256"] != manifest["contract_sha256"]:
            raise ValueError("result binding")
        expected_gram, expected_rhs = reference(payload["rows"], width, actions)
        if result["gram_q48"] != expected_gram or result["rhs_q48_feature_major"] != expected_rhs:
            raise ValueError("host exact arithmetic mismatch")
        for j in range(width + 1):
            for k in range(width + 1):
                merged_gram[j][k] += result["gram_q48"][j][k]
            for a in range(actions):
                merged_rhs[j][a] += result["rhs_q48_feature_major"][j][a]
        native_shards.append(payload["rows"])
        host_summary.append({
            "host_alias": host, "job_id": receipt["job_id"],
            "rows": len(identifiers), "python_version": result["python_version"],
            "python_platform": result["python_platform"],
            "input_bytes": len(raw), "stdout_bytes": len(stdout.encode()),
            "worker_compute_cpu_seconds": result["compute_cpu_seconds"],
            "status": receipt["status"], "exit_code": receipt["exit_code"],
            "output_complete": receipt["output_complete"],
            "exact_local_reference_match": True,
        })
    if seen != all_ids or merged_gram != central_gram or merged_rhs != central_rhs:
        raise ValueError("merged statistics do not equal the central dataset")
    result = {
        "schema": "hepta.cross-host-q48-verification.v1", "passed": True,
        "total_rows": len(all_rows), "gram_entries": (width + 1) ** 2,
        "rhs_entries": (width + 1) * actions,
        "max_integer_difference": 0,
        "merged_moments_sha256": sha(encoded({"gram_q48": merged_gram, "rhs_q48_feature_major": merged_rhs})),
        "source_sha256": manifest["worker_source_sha256"],
        "reference_source_sha256": manifest["reference_source_sha256"],
        "hosts": host_summary,
        "scope": "actual two-host execution controlled by one operator; exact arithmetic only",
        "independent_verifiers": False, "production_wan_consensus": False,
        "native_recheck": None,
    }
    if native_binary is not None:
        native["shards"] = native_shards
        response = subprocess.run([str(native_binary)], input=encoded(native), capture_output=True,
                                  timeout=60, check=False)
        if response.returncode != 0:
            raise ValueError("local native solver failed")
        fitted = json.loads(response.stdout)
        expected = read_json(ROOT.parent / "evidence" / "native_101.json")["central"]
        for key in ("weights_q24", "bias_q24", "head_digest", "sample_count"):
            if fitted[key] != expected[key]:
                raise ValueError("native head changed under cross-host partition")
        (ROOT / "native_response.json").write_text(json.dumps(fitted, indent=2) + "\n")
        result["native_recheck"] = {
            "binary_sha256": sha(native_binary.read_bytes()), "exit_code": response.returncode,
            "head_digest": fitted["head_digest"], "head_coefficients_equal_recorded_central": True,
            "scope": "local native refit from original rows partitioned as remote inputs; not direct remote-statistics ingestion",
        }
    (ROOT / "verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--native-bin", type=Path)
    arguments = parser.parse_args()
    if arguments.prepare:
        prepare()
    else:
        verify(arguments.native_bin)
