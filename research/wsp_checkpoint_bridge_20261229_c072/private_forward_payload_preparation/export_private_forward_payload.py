"""Export one fixed, private, small validation bundle; no tokenizer/model execution."""
import argparse
import ast
import gzip
import hashlib
import importlib
import importlib.metadata
import io
import json
import os
from pathlib import Path
import resource
import struct
import sys
import tarfile
from typing import Union

PROTOCOL_SHA256 = "6d415924eb5cbdd3a024500ea9f3046ad3f05c58e6a40f20d9b46b7105c35c25"

def need(value, message):
    if not value:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def encoded(value, sort_keys=True):
    return (json.dumps(value, sort_keys=sort_keys, indent=2, allow_nan=False)+"\n").encode()

def run(args):
    sys.dont_write_bytecode = True
    declared = args.protocol.read_bytes()
    need(sha(declared) == PROTOCOL_SHA256, "PROTOCOL_PIN")
    protocol = json.loads(declared)
    pins = protocol["pins"]
    archive_items, file_records, reads = {}, {}, []
    def read(path, key, expected, maximum=4*1024*1024):
        path = Path(path)
        need(path.is_file() and not path.is_symlink(), "REGULAR_NON_SYMLINK_INPUT")
        before = path.stat()
        need(before.st_size <= maximum, "BOUNDED_INPUT_"+key)
        value = path.read_bytes()
        after = path.stat()
        need((before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns), "STABLE_INPUT_"+key)
        need(sha(value) == expected, "INPUT_SHA_"+key)
        reads.append((path, expected))
        return value
    def add(name, value):
        need(name not in archive_items and not name.startswith("/") and ".." not in Path(name).parts, "UNIQUE_SAFE_ARCHIVE_NAME")
        need(len(value) <= protocol["maximum_single_exported_file_bytes"], "EXPORT_FILE_BOUND")
        archive_items[name] = value
        file_records[name] = {"bytes": len(value), "sha256": sha(value)}
        need(sum(len(v) for v in archive_items.values()) <= protocol["maximum_uncompressed_bytes"], "TOTAL_EXPORT_BOUND")
    root = args.learning_root
    cap = root/"wsp-feature-capture-20261205-30796-v1/capture-v1"
    job_raw = read(cap/"ORIGINAL_JOB.json", "job", pins["original_job"])
    job = json.loads(job_raw)
    feature_raw = read(cap/"worker/FEATURES.json", "features", pins["features"])
    feature = json.loads(feature_raw)
    targets_raw = read(root/"wsp-readout-head-20261205-30796-v1/inputs/CPU_INPUTS.json", "targets", pins["cpu_inputs"])
    targets = json.loads(targets_raw)
    child_path = Path(job["output_directory"])/"adapter.safetensors"
    child_raw = read(child_path, "child", pins["child_adapter"], 65536)
    candidate_raw = read(child_path.with_name("candidate.json"), "candidate", pins["child_manifest"])
    candidate = json.loads(candidate_raw)
    parent_raw = read(root/"laya-candidates/resume-real-v3/adapter.safetensors", "parent", pins["parent_adapter"], 65536)
    dataset_raw = read(Path(job["dataset"]), "original_dataset", pins["original_dataset"], 64*1024*1024)
    dataset = json.loads(dataset_raw)
    del dataset_raw
    tokenizer_raw = read(args.tokenizer_replay_result, "tokenizer_replay", pins["tokenizer_replay_result"])
    tokenizer_result = json.loads(tokenizer_raw)
    need(tokenizer_result["status"] == "PASS_CURRENT_PINNED_REPLAY_HISTORICAL_TOKEN_BYTES_UNAVAILABLE" and tokenizer_result["rows_passed"] == 32, "ORIGINAL_TOKENIZER_REPLAY_PASS")
    need(candidate["adapter_sha256"] == pins["child_adapter"] and targets["captured_features"]["sha256"] == pins["features"], "ORIGINAL_IDENTITY_CHAIN")
    runtime = Path(job["runtime_directory"])
    runtime_names = sorted(name for name in job["runtime_sha256"] if name.startswith("learn/laya_cell/") and name.endswith(".py"))
    need(set(protocol["required_runtime_modules"]) <= set(runtime_names), "REQUIRED_ORIGINAL_RUNTIME_SOURCE_SET")
    for name in runtime_names:
        need(not Path(name).is_absolute() and ".." not in Path(name).parts, "SAFE_RUNTIME_PATH")
        value = read(runtime/name, name, job["runtime_sha256"][name])
        add("runtime/"+name, value)
    act_name = "learn/laya_cell/resident_model.py"
    need(file_records["runtime/"+act_name]["sha256"] == pins["resident_model"], "PINNED_ORIGINAL_MASKED_ACTION_IMPLEMENTATION")
    common_raw = read(args.common_source, "common", pins["common_source"])
    add("source/laya_common.py", common_raw)
    serializer_nodes = [node for node in ast.parse(common_raw.decode()).body if isinstance(node, ast.FunctionDef) and node.name == "serialize_state"]
    need(len(serializer_nodes) == 1, "ORIGINAL_PURE_SERIALIZER_AST")
    serializer_namespace = {"json": json, "Union": Union}
    exec(compile(ast.Module(body=serializer_nodes, type_ignores=[]), "<pinned-pure-serialize-state>", "exec"), serializer_namespace)
    # These modules were already validated as stdlib-only before tokenization.
    # No tokenizer constructor, Torch import, model loader or trainer is called.
    sys.path.insert(0, str(runtime/"learn"))
    ds = importlib.import_module("laya_cell.dataset")
    pi = importlib.import_module("laya_cell.resident_price_input")
    ra = importlib.import_module("laya_cell.resident_row_accounting")
    integrity = importlib.import_module("laya_cell.integrity")
    need("torch" not in sys.modules, "NO_TORCH_IMPORT_IN_EXPORTER")
    source_rows, exclusions = ds.rows_for_training(dataset, job["window"])
    by_id = {ra.row_id(row): row for row in source_rows}
    need(len(by_id) == len(source_rows), "UNIQUE_ORIGINAL_SOURCE_ROWS")
    measured = candidate["row_accounting"]["measurement_row_ids"]
    receipts = candidate["final_price_raw_forward_receipts"]
    need(len(measured) == len(receipts) == len(targets["targets"]) == len(feature["rows"]) == 32, "FIXED_32_BINDING_METADATA")
    need(measured == [row["training_row_id"] for row in feature["rows"]], "ORIGINAL_MEASUREMENT_ORDER")
    profile = pi.for_candidate(candidate)
    need(profile == candidate["parent_price_input_profile"] == "LEGACY_RAW_CAUSAL_QUOTES_V1", "PARENT_CHILD_ORIGINAL_RAW_INPUT_PROFILE")
    samples = []
    cache_bindings = []
    for index in protocol["measurement_indices"]:
        row_id = measured[index]
        need(row_id in by_id, "ORIGINAL_SELECTED_ROW_EXISTS")
        row = by_id[row_id]
        receipt, cache, target = receipts[index], feature["rows"][index], targets["targets"][index]
        need(row["horizon_sec"] == 300 and row_id == receipt["training_row_id"] == target["training_row_id"], "SELECTED_ORIGINAL_300S_ROW")
        need(row["target_class"] == receipt["target_class"] == target["target_class"], "SELECTED_ORIGINAL_LABEL")
        state = pi.model_state(row["state"], profile)
        price_id = sha(integrity.canonical(state))
        need(price_id == receipt["price_input_id"] == cache["price_input_id"] == target["price_input_id"], "SELECTED_ORIGINAL_PRICE_INPUT_ID")
        need(list(row["question"]["crit"]) == [str(k) for k in range(7)] and tuple(row["question"]["crit"].values()) == ds.BIN_TEXT, "ORIGINAL_SEVEN_OPTIONS")
        token_record = tokenizer_result["row_records"][index]
        need(token_record["row_index"] == index and token_record["status"] == "PASS_CURRENT_PINNED_INPUT_REPLAY", "SELECTED_CURRENT_TOKEN_REPLAY")
        state_text = serializer_namespace["serialize_state"](state)
        samples.append({"measurement_index": index, "training_row_id": row_id, "price_input_id": price_id,
                        "target_class": row["target_class"], "original_training_row": row, "model_state_RAW": state,
                        "original_serialized_state_text": state_text, "serialized_state_utf8_sha256": sha(state_text.encode()),
                        "question": row["question"], "current_tokenizer_replay_metadata": token_record})
        row_cache = {"measurement_index": index, "training_row_id": row_id, "price_input_id": price_id, "tensors": {}}
        for role in protocol["selected_capture_roles"]:
            entry = cache[role]
            value = read(cap/"worker"/Path(entry["path"]).name, role, entry["sha256"])
            need(len(value) == entry["bytes"], "SELECTED_CAPTURE_BYTES")
            target_name = "cache/%02d/%s.bin" % (index, role)
            add(target_name, value)
            row_cache["tensors"][role] = {"bundle_path": target_name, "bytes": len(value), "sha256": sha(value), "dtype": entry["dtype"], "shape": entry["shape"]}
        cache_bindings.append(row_cache)
    add("inputs/samples.json", encoded({"schema": "hepta.fixed-three-original-PRICE-inputs.v1", "samples": samples,
                                      "profile": profile, "historical_GPU_token_bytes_available": False,
                                      "current_tokenizer_replay_result_sha256": pins["tokenizer_replay_result"]}, sort_keys=False))
    add("inputs/selected_cache_bindings.json", encoded(cache_bindings))
    add("binding/ORIGINAL_JOB.json", job_raw)
    add("binding/FEATURES.json", feature_raw)
    add("binding/CPU_INPUTS.json", targets_raw)
    add("binding/CHILD_CANDIDATE.json", candidate_raw)
    add("binding/TOKENIZER_REPLAY_RESULT.public.json", tokenizer_raw)
    add("adapters/parent.safetensors", parent_raw)
    add("adapters/child.safetensors", child_raw)
    n = struct.unpack("<Q", child_raw[:8])[0]
    header = json.loads(child_raw[8:8+n])
    a3 = header["model.scorer.3.A"]
    need(a3["dtype"] == "F32" and a3["shape"] == [1, 768], "FIXED_A3_RANGE")
    lo, hi = (8+n+offset for offset in a3["data_offsets"])
    need(hi-lo == 3072, "A3_3072_BYTES")
    nparent = struct.unpack("<Q", parent_raw[:8])[0]
    parent_header = json.loads(parent_raw[8:8+nparent])
    need(not any("act_head" in key for key in parent_header), "PARENT_HAS_NO_ACT_ADAPTER")
    need(header["model.act_head.2.A"]["shape"] == [1, 64] and header["model.act_head.2.B"]["shape"] == [2, 1], "CHILD_FIRST64_ACT_FACTOR_SHAPES")
    old_result_raw = read(args.full_parent_dir/"RESULT.public.json", "old_24_result", pins["old_24_result"])
    old_result = json.loads(old_result_raw)
    need(old_result["input_hashes"]["candidate_adapter"] == pins["child_adapter"] and old_result["input_hashes"]["feature_manifest"] == pins["features"], "ORIGINAL_24_INPUT_BINDING")
    for spec in protocol["fixed_candidates"]:
        matches = [row for row in old_result["records"] if row["method"] == spec["method"] and row["protection"] == spec["protection"] and row["seed"] == spec["seed"]]
        need(len(matches) == 1 and matches[0]["candidate_sha256"] == spec["sha256"], "PREDECLARED_CANDIDATE_IDENTITY")
        value = read(args.full_parent_dir/"private_artifacts"/spec["filename"], spec["id"], spec["sha256"], 65536)
        need(value[:lo] == child_raw[:lo] and value[hi:] == child_raw[hi:] and len(value) == len(child_raw), "ONLY_ORIGINAL_A3_BYTES_CHANGED")
        add("adapters/"+spec["filename"], value)
    add("binding/ORIGINAL_24_RESULT.public.json", old_result_raw)
    base = Path(job["base_directory"])
    base_manifest_raw = read(base/"base-manifest.json", "base_manifest", pins["base_manifest"])
    base_manifest = json.loads(base_manifest_raw)
    add("base_small/base-manifest.json", base_manifest_raw)
    for name, spec in sorted(base_manifest["files"].items()):
        if not name.startswith("tokenizer/") and Path(name).suffix == ".json":
            need(not Path(name).is_absolute() and ".." not in Path(name).parts, "SAFE_BASE_JSON_PATH")
            value = read(base/name, "base_json_"+name, spec["sha256"])
            need(len(value) == spec["size"], "BASE_JSON_MANIFEST_BYTES")
            add("base_small/"+name, value)
    versions = {name: importlib.metadata.version(name) for name in ("laya", "numpy", "safetensors", "torch", "transformers", "tokenizers")}
    need(versions == protocol["original_installed_versions"], "ORIGINAL_METADATA_VERSIONS")
    need("torch" not in sys.modules, "NO_TORCH_IMPORT_AFTER_EXPORT_PREPARATION")
    add("source/INSTALLED_VERSION_METADATA.json", encoded(versions))
    private_manifest = {"schema": "hepta.private-three-row-forward-payload.v1", "measurement_indices": protocol["measurement_indices"],
                        "original_input_pins": pins, "files": file_records, "fixed_candidates": protocol["fixed_candidates"],
                        "base_large_file_transferred": False, "tokenizer_large_file_transferred": False,
                        "model_forwards": 0, "tokenizer_executions": 0, "historical_GPU_tokens_available": False,
                        "notes": "Private original inputs and immutable adapters. Original metadata covers 32 rows; raw samples and caches include only indices 0,15,31. No new scientific outcomes."}
    # Use a snapshot; adding the manifest must not make its files dictionary recursive.
    add("PRIVATE_MANIFEST.json", encoded(private_manifest))
    need(all(sha(path.read_bytes()) == expected for path, expected in reads), "ALL_ORIGINAL_INPUTS_UNCHANGED")
    os.umask(0o077)
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    archive = args.output/"PRIVATE_FORWARD_PAYLOAD.tar.gz"
    with archive.open("xb") as handle:
        with gzip.GzipFile(filename="", mode="wb", fileobj=handle, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as tar:
                for name, value in sorted(archive_items.items()):
                    entry = tarfile.TarInfo(name)
                    entry.size = len(value)
                    entry.mode = 0o600
                    entry.mtime = 0
                    entry.uid = entry.gid = 0
                    entry.uname = entry.gname = ""
                    tar.addfile(entry, io.BytesIO(value))
    need(archive.stat().st_size <= protocol["maximum_archive_bytes"], "ARCHIVE_SIZE_BOUND")
    cgroup = {}
    for line in Path("/proc/self/cgroup").read_text().splitlines():
        if line.startswith("0::"):
            croot = Path("/sys/fs/cgroup")/line[3:].lstrip("/")
            for name in ("memory.max", "memory.peak", "memory.events"):
                cgroup[name] = (croot/name).read_text().strip()
    events = dict(line.split() for line in cgroup["memory.events"].splitlines())
    need(int(cgroup["memory.max"]) == protocol["memory_max_bytes"] and int(cgroup["memory.peak"]) <= protocol["memory_max_bytes"] and int(events["oom"]) == int(events["oom_kill"]) == 0, "EXPORT_RESOURCE_GATE")
    public = {"schema": "hepta.private-forward-payload-export.public-receipt.v1", "status": "PASS_PRIVATE_EXPORT_ONLY",
              "source_sha256": sha(Path(__file__).read_bytes()), "protocol_sha256": sha(declared), "original_input_pins": pins,
              "measurement_indices": protocol["measurement_indices"], "raw_sample_count": len(samples),
              "archive_filename": archive.name, "archive_bytes": archive.stat().st_size, "archive_sha256": sha(archive.read_bytes()),
              "uncompressed_content_bytes": sum(len(x) for x in archive_items.values()), "file_count": len(archive_items), "files": file_records,
              "runtime_source_file_count": len(runtime_names), "all_original_inputs_unchanged": True, "torch_imported": False,
              "encoder_forwards": 0, "model_forwards": 0, "tokenizer_executions": 0, "new_candidates_created": 0,
              "new_observations": 0, "production_writes": 0, "private_archive_transferred_by_this_script": False,
              "large_base_or_tokenizer_read_or_copied": False, "cgroup": cgroup,
              "process_peak_RSS_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
    (args.output/"EXPORT.public.json").write_bytes(encoded(public))
    print(json.dumps(public, sort_keys=True))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("learning-root", "common-source", "tokenizer-replay-result", "full-parent-dir", "protocol", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    args = parser.parse_args()
    try:
        run(args)
    except Exception as exc:
        print(json.dumps({"status": "REJECTED_PRIVATE_EXPORT_PROTOCOL", "error_type": type(exc).__name__, "error": str(exc), "model_forwards": 0}))
        raise
