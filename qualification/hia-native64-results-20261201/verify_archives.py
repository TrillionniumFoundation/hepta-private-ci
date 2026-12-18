"""Read back retained bytes only; this script never executes Rust or HIA."""
from pathlib import Path, PurePosixPath
import base64
import hashlib
import io
import json
import re
import stat
import struct
import time
import zipfile

ROOT = Path(__file__).resolve().parent


def require(condition, label):
    if not condition:
        raise ValueError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def packed(values):
    return struct.pack("<" + "q" * len(values), *values)


def feature_digest(values):
    raw = b"hepta.neuron.shared-encoder.feature.q24.v1"
    raw += struct.pack(">Q", len(values))
    raw += b"".join(struct.pack(">q", value) for value in values)
    return sha(raw)


def read_archive(record):
    chunks = []
    for part in record["base64_parts"]:
        raw = (ROOT / part["name"]).read_bytes()
        require(len(raw) == part["bytes"] and sha(raw) == part["sha256"], "part identity")
        require(raw.endswith(b"\n") and b"\n" not in raw[:-1], "part envelope")
        chunks.append(raw[:-1])
    raw = base64.b64decode(b"".join(chunks), validate=True)
    require(len(raw) == record["zip_bytes"] and sha(raw) == record["zip_sha256"], "zip identity")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        names = [item.filename for item in infos]
        require(len(names) == record["file_count"] == len(set(names)), "zip cardinality")
        require(sum(item.file_size for item in infos) <= 16 * 1024**2, "zip extent")
        for item in infos:
            path = PurePosixPath(item.filename)
            require(not path.is_absolute() and ".." not in path.parts and "\\" not in item.filename,
                    "zip path")
            require(not item.is_dir() and not stat.S_ISLNK(item.external_attr >> 16), "zip type")
        files = {name: archive.read(name) for name in names}
    manifest = json.loads(files["MANIFEST.json"])["files"]
    require(len(manifest) == record["manifest_entries"], "manifest cardinality")
    require(set(files) == set(manifest) | {"MANIFEST.json"}, "manifest coverage")
    for name, pin in manifest.items():
        require(len(files[name]) == pin["bytes"] and sha(files[name]) == pin["sha256"], "manifest pin")
    return files


def read_run(label, files, plan, prefix):
    result = json.loads(files["RESULT.json"])
    source = json.loads(files["SOURCE.json"])
    gates = json.loads(files["GATES.json"])
    commands = json.loads(files["COMMANDS.json"])
    require("FAILURE.json" not in files and result["status"] == "passed", "completed run")
    require(gates["caller_format_changed"] is False and gates["tracked_diff"] == "", "format gate")
    require(all(row["returncode"] == 0 for row in commands), "command exits")
    required_commands = ["crate-tests", "just-fmt", "format-diff", "format-index-diff"]
    require([row["name"] for row in commands][-4:] == required_commands, "gate order")
    crate = re.sub(r"\x1b\[[0-9;]*m", "", files["logs/crate-tests.log"].decode())
    require(re.search(r"239 tests run: 239 passed, 0 skipped", crate) is not None, "actual crate count")
    require(source["subject_commit"] == plan["subject_commit"], "Rust source")
    require(source["reference_commit"] == plan["reference_caller_commit"], "Rust caller")
    require(files["logs/hia-head.log"].decode().strip() == plan["compiler_revision"], "HIA source")
    for name in ["PROTOCOL.json", "TRAINING_PREFIX.json", "FROZEN_INPUTS.json"]:
        require(sha((ROOT / name).read_bytes()) == source["research_files"][name], "research input")
    require(result["production_authority"] == "DENY_ALL", "authority")
    for name in ["training", "uci_read_or_scored", "whole_model_equivalence", "statistical_speedup", "runtime_adoption"]:
        require(result[name] is False, "claim scope")
    expected = {key: value for key, value in plan["expected"].items() if key != "buffer_output_values_each_phase"}
    require(result["counts"] == expected and len(result["observations"]) == 32, "full count")
    require([row["case"] for row in result["ingress_refusals"]] == plan["ingress_refusals"], "ingress order")
    require(all(row["status"] == "refused" and row["native_execution"] is False
                for row in result["ingress_refusals"]), "ingress refused")
    expected_features = [[p * (2**24 // 16) for p in row["pixels"]] for row in prefix["rows"]]
    ids = ["digits_" + str(row["index"]) for row in prefix["rows"]]
    observed_scalar = observed_buffer = 0
    rust_records = {}
    for head in ["parent", "child"]:
        artifact = files[head + "/artifact.json"]
        require(sha(artifact) == plan["inputs"][head]["sha256"], "original head")
        model = json.loads(artifact)
        requests = json.loads(files[head + "/REQUESTS.json"])
        rust = json.loads(files[head + "/RUST.json"])
        rows = rust["result"]["cases"]
        rust_records[head] = rows
        require(rust["request_sha256"] == sha(files[head + "/REQUESTS.json"]), "request bytes")
        require(rust["result"]["artifact_sha256"] == sha(artifact), "cold artifact")
        require(rust["result"]["head_digest"] == bytes(model["head_digest"]).hex(), "head identity")
        require(rust["result"]["status"] == "completed" and rust["result"]["authority"] == "DENY_ALL",
                "Rust owner result")
        require(len(rows) == len(requests["cases"]) == 64, "Rust case cardinality")
        require([row["id"] for row in rows] == ids == [row["id"] for row in requests["cases"]], "row IDs")
        require([row["features_q24"] for row in requests["cases"]] == expected_features, "frozen features")
        for index, row in enumerate(rows):
            require(row["status"] == "returned" and len(row["values"]) == 12 and row["warm_repetitions"] == 5,
                    "Rust return")
            require(row["feature_digest"] == feature_digest(expected_features[index]), "feature digest")
        for count in plan["selection"]["batch_sizes"]:
            flat = [value for row in rows[:count] for value in row["values"]]
            binding = json.loads(files[head + "/BATCH_" + str(count) + "_BINDING.json"])
            require(binding["canonical_head_artifact_sha256"] == sha(artifact), "buffer head binding")
            require(binding["head_digest"] == bytes(model["head_digest"]).hex(), "buffer head digest")
            require(binding["generation"] == model["generation"] and binding["cell_id"] == model["cell_id"],
                    "buffer generation and cell")
            require(binding["source_row_ids"] == [row["index"] for row in prefix["rows"][:count]], "prefix IDs")
            require(binding["feature_digests"] == [row["feature_digest"] for row in rows[:count]], "buffer feature binding")
            require(binding["authority"] == "DENY_ALL" and binding["native_kernel_authenticates_head_identity"] is False,
                    "generic kernel scope")
            for phase, repetitions, warmup in [("cold", 1, 0), ("warm", 5, 1)]:
                for mode in ["scalar", "buffer"]:
                    name = head + "-" + str(count) + "-" + mode + "-" + phase
                    native = json.loads(files[name + "_NATIVE.json"])
                    report = native["report"]
                    require(native["status"] == "returned" and native["returncode"] == 0
                            and native["termination_confirmed"] is True, "native completion")
                    expected_cases = len(flat) if mode == "scalar" else 1
                    observations = report["observations"]
                    require(len(observations) == report["planned_cases"] == report["completed_cases"] == expected_cases,
                            "native cardinality")
                    require(report["complete"] is True and report["repetitions"] == repetitions
                            and report["warmup"] == warmup
                            and report["measured_calls"] == expected_cases * repetitions, "repeat cardinality")
                    elf = head + "_scalar.so" if mode == "scalar" else "borrowed.so"
                    require(report["artifact_sha256"] == sha(files[elf]), "native ELF")
                    require(all(row["status"] == "returned" and row["mismatch"] is False for row in observations),
                            "all measured repeats matched")
                    if mode == "scalar":
                        require([row["values"] for row in observations] == [[v] for v in flat], "scalar values")
                        observed_scalar += len(flat)
                    else:
                        expected_buffers = [packed(model["weights_q24"]), packed(model["bias_q24"]),
                                            packed([x for row in expected_features[:count] for x in row]),
                                            packed(flat)]
                        captured = native["captured_buffers"]
                        require([row["argument"] for row in captured] == [0, 1, 2, 3], "buffer ordinal")
                        for index, raw in enumerate(expected_buffers):
                            row = captured[index]
                            require(bytes.fromhex(row["data"]["bytes_hex"]) == raw, "captured actual bytes")
                            require(row["byte_length"] == len(raw) and row["sha256"] == sha(raw), "buffer pin")
                            require(observations[0]["buffers"][index]["sha256"] == sha(raw), "observed buffer pin")
                        require(observations[0]["values"] == [0], "buffer status")
                        observed_buffer += len(flat)
    require(observed_scalar == observed_buffer == 5040, "last snapshot values across cold and warm")
    require([row["case"] for row in result["negative_cases"]] == plan["negative_cases"], "negative order")
    for case in plan["negative_cases"]:
        native = json.loads(files[case + "_NEGATIVE.json"])
        require(native["status"] == "trapped" and native["returncode"] == -6
                and native["termination_confirmed"] is True, "actual trap")
    trapped = json.loads(files["buffer_negative_uncertainty_NEGATIVE.json"])
    prefix_bytes = packed(rust_records["parent"][0]["values"][:-1])
    require(any(prefix_bytes), "nonzero already-written output")
    require(bytes.fromhex(trapped["captured_buffers"][3]["data"]["bytes_hex"]) == prefix_bytes + bytes(8),
            "late-trap partial output")
    require(all(row["partial_output_accepted"] is False for row in result["negative_cases"]), "reject whole batch")
    return {"label": label, "manifest_entries": len(files) - 1, "crate_passed": 239, "crate_skipped": 0,
            "scalar_last_snapshot_values": observed_scalar, "buffer_last_snapshot_values": observed_buffer,
            "actual_traps": 8, "ingress_refusals": 4, "counts": result["counts"]}


def main():
    start = time.perf_counter()
    archives = json.loads((ROOT / "ARCHIVES.json").read_bytes())["archives"]
    require([row["label"] for row in archives] == ["ci", "local", "metadata"], "archive labels")
    opened = {record["label"]: read_archive(record) for record in archives}
    plan = json.loads((ROOT / "PROTOCOL.json").read_bytes())
    prefix = json.loads((ROOT / "TRAINING_PREFIX.json").read_bytes())
    checks = [read_run(label, opened[label], plan, prefix) for label in ["ci", "local"]]
    for name in ["borrowed.so", "parent_scalar.so", "child_scalar.so"]:
        require(opened["ci"][name] == opened["local"][name], "same generated ELF across hosts")
    for name in ["source_files", "research_files"]:
        require(json.loads(opened["ci"]["SOURCE.json"])[name] == json.loads(opened["local"]["SOURCE.json"])[name],
                "same source inventories")
    meta = opened["metadata"]
    require(json.loads(meta["failed-preparation/PREPARATION_RESULT.json"])["status"] == "failed", "failure retained")
    require(json.loads(meta["local/PREPARATION_RESULT.json"])["status"] == "prepared", "successful preparation")
    require(json.loads(meta["local/LOCAL_RESULT.json"])["exit_code"] == 0, "local actual execution exit")
    print(json.dumps({"status": "verified", "readback_only": True, "fresh_native_execution": False,
                      "wall_seconds": time.perf_counter() - start, "runs": checks}, sort_keys=True))


if __name__ == "__main__":
    main()
