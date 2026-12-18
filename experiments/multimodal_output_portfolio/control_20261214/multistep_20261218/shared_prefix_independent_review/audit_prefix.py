#!/usr/bin/env python3
"""Read frozen prefix artifacts independently; never import or execute a producer."""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback
import zipfile

sys.dont_write_bytecode = True
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np

PINS_BLOB = "45d98e99fe1eedea7f3591c6f6da469b1b96bd0a"
FILE_LIMIT = 16 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def identity(value):
    return sha(json.dumps(value, sort_keys=True, allow_nan=False).encode())


def array_sha(value):
    return sha(np.ascontiguousarray(value).tobytes())


def read_bounded(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "Regular input required: " + str(path))
    require(path.stat().st_size <= FILE_LIMIT, "Input exceeds finite reader profile")
    with path.open("rb") as handle:
        data = handle.read(FILE_LIMIT + 1)
    require(len(data) <= FILE_LIMIT, "Input grew beyond reader profile")
    return data


def load_npz(data, maximum_members=700):
    """Check ZIP and NPY lengths before NumPy allocation; disallow object arrays."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        require(0 < len(entries) <= maximum_members and len(names) == len(set(names)),
                "NPZ member count or uniqueness")
        require(sum(entry.file_size for entry in entries) <= FILE_LIMIT, "NPZ expanded byte cap")
        for entry in entries:
            require(not entry.is_dir() and not entry.flag_bits & 1
                    and entry.filename.endswith(".npy") and "/" not in entry.filename,
                    "Only unencrypted flat NPY entries allowed")
            payload = archive.read(entry)
            stream = io.BytesIO(payload)
            version = np.lib.format.read_magic(stream)
            require(version in ((1, 0), (2, 0)), "Unsupported NPY version")
            reader = (np.lib.format.read_array_header_1_0 if version == (1, 0)
                      else np.lib.format.read_array_header_2_0)
            shape, _, dtype = reader(stream)
            require(not dtype.hasobject and all(type(n) is int and n >= 0 for n in shape),
                    "Object arrays or invalid dimensions are forbidden")
            require(stream.tell() + math.prod(shape) * dtype.itemsize == len(payload),
                    "NPY declared payload length differs from actual bytes")
    with np.load(io.BytesIO(data), allow_pickle=False) as archive:
        result = {name: archive[name].copy() for name in archive.files}
    return result


def same_array(left, right):
    return left.dtype == right.dtype and left.shape == right.shape and left.tobytes() == right.tobytes()


def audit(args, report):
    pins_bytes = read_bounded(args.pins)
    blob = hashlib.sha1(("blob " + str(len(pins_bytes)) + "\0").encode() + pins_bytes).hexdigest()
    require(blob == PINS_BLOB, "Independent input-pin Git object differs")
    pins = json.loads(pins_bytes)
    archive_bytes = read_bounded(args.archive)
    require(len(archive_bytes) == pins["archive"]["bytes"]
            and sha(archive_bytes) == pins["archive"]["sha256"], "Frozen archive identity")
    expected = {row["name"]: row for row in pins["archive"]["members"]}
    require(len(expected) == 49, "Expected archive member identities")
    data, members = {}, []
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        entries = archive.infolist()
        require(len(entries) == 49 and {row.filename for row in entries} == set(expected),
                "Exact outer ZIP file set required")
        require(len({row.filename for row in entries}) == len(entries), "Duplicate outer ZIP member")
        require(sum(row.file_size for row in entries) <= FILE_LIMIT, "Outer ZIP expanded cap")
        for entry in entries:
            pin = expected[entry.filename]
            require(not entry.is_dir() and not entry.flag_bits & 1
                    and entry.file_size == pin["size"], "Outer ZIP declared size/type")
            payload = archive.read(entry)  # zipfile independently checks actual CRC.
            require(len(payload) == pin["size"] and sha(payload) == pin["sha256"],
                    "Outer member bytes differ: " + entry.filename)
            data[entry.filename] = payload
            members.append({"name": entry.filename, "bytes": len(payload), "sha256": sha(payload)})
    report["archive"] = {"bytes": len(archive_bytes), "sha256": sha(archive_bytes),
                         "members_verified": len(members), "all_crc_valid": True}
    report["members"] = members
    original_bytes = {}
    for name, expected_sha in pins["original_files_sha256"].items():
        raw = read_bounded(args.original / name)
        require(sha(raw) == expected_sha, "Original input identity: " + name)
        original_bytes[name] = raw
    report["original_inputs"] = [{"name": name, "bytes": len(raw), "sha256": sha(raw)}
                                 for name, raw in sorted(original_bytes.items())]
    protocol = json.loads(data["sources/PROTOCOL.json"])
    require(sha(data["sources/PROTOCOL.json"]) == pins["protocol_sha256"], "Protocol identity")
    for name, expected_sha in pins["source_sha256"].items():
        require(sha(data["sources/" + name]) == expected_sha, "Frozen producer source identity")
    require(protocol["original_files"] == pins["original_files_sha256"], "Original input closure")
    manifest = json.loads(data["results/artifact-manifest.json"])
    require(manifest["complete"] is True and manifest["weights_bundled"] is False,
            "Stored scientific manifest completion")
    manifest_map = {row["path"]: row for row in manifest["files"]}
    actual_results = {name.removeprefix("results/") for name in data
                      if name.startswith("results/") and name != "results/artifact-manifest.json"}
    require(len(manifest_map) == len(manifest["files"]) and set(manifest_map) == actual_results,
            "Exact inner scientific manifest closure")
    for name, row in manifest_map.items():
        require(len(data["results/" + name]) == row["bytes"]
                and sha(data["results/" + name]) == row["sha256"], "Scientific artifact manifest")
    result = json.loads(data["results/RESULT.json"])
    old_result = json.loads(original_bytes["result.json"])
    old_ledger = json.loads(original_bytes["executed_ledger.json"])
    ledger = json.loads(data["results/EXECUTED_LEDGER.json"])
    model = json.loads(data["results/MODEL_BINDING.json"])
    old_model = json.loads(original_bytes["muni_weight_bindings.json"])
    require(result["complete"] is True and result["failures"] == [], "Stored scientific run completion")
    require(result["protocol_sha256"] == pins["protocol_sha256"], "Result protocol identity")
    require(result["training_steps"] == result["new_noise_draws"]
            == result["encoder_forward_calls"] == result["clip_forward_calls"] == 0,
            "Stored execution scope")
    require(result["prefix_quality_evaluated"] is False and result["heldout_population_claim"] is False,
            "Stored claim scope")
    arrays = {name: load_npz(original_bytes[name + ".npz"])
              for name in ("inputs", "noises", "outputs", "paired_effects")}
    endpoints = load_npz(data["results/ENDPOINTS.npz"], 12)
    order = pins["case_order"]
    keys = [row["key"] for row in order]
    require(len(order) == 12 and [row["key"] for row in result["cases"]] == keys
            and set(endpoints) == set(keys), "Case order and endpoint set")
    references = {row["key"]: row for row in old_result["rows"] if row["steps"] == 25}
    require(set(references) == set(keys), "All historical 25-step references required")
    decoder = next(row for row in old_model["bindings"] if row["model"] == "image_decoder_net")
    old_hashes = {row["parameter"]: row["sha256"] for row in decoder["tensor_bindings"]}
    require(len(old_hashes) == 75 and model["before"] == model["after"] == old_hashes,
            "Saved decoder tensor-hash records differ")
    binding = model["binding"]
    require(binding["decoder_state_sha256"] == identity(old_hashes)
            and binding["source_bundle_sha256"] == identity(protocol["cached_sources"])
            and binding["new_sources_sha256"] == identity(protocol["new_sources"]),
            "Model and source aggregate binding")
    require(binding["precision"] == protocol["original_precision_profile"]
            and binding["packages"] == protocol["packages"], "Stored precision/package identity")
    for field in ("definition_ast_sha256", "sampler_ast_sha256"):
        require(model["definition"][field] == old_model[field], "Saved definition identity")
    flow = ledger["image_flow"]
    trace = flow["trace"]
    require(len(trace) == flow["batch_calls"] == ledger["completed_calls"] == 600,
            "Entered, completed and stored trace counts")
    weight_shapes = {row["parameter"]: row["shape"] for row in decoder["tensor_bindings"]}
    require(len(flow["layers"]) == 37, "Complete Linear layer inventory")
    summed_mac, summed_calls, conditional_mac, unconditional_mac = 0, 0, 0, 0
    for name, row in flow["layers"].items():
        require(weight_shapes[name + ".weight"] == [row["out_features"], row["in_features"]],
                "Observed Linear dimensions differ from original model binding")
        context_only = name in ("context_proj.0", "context_proj.2")
        expected_calls = 300 if context_only else 600
        one_call_mac = 8 * row["in_features"] * row["out_features"]
        require(row["calls"] == expected_calls and row["mac"] == expected_calls * one_call_mac,
                "Layer call or independently recomputed MAC differs: " + name)
        summed_mac += row["mac"]
        summed_calls += row["calls"]
        conditional_mac += one_call_mac
        if not context_only:
            unconditional_mac += one_call_mac
    require(summed_mac == flow["linear_mac"] == 329357721600
            and summed_calls == flow["linear_calls"] == 21600, "Global Linear accounting")
    for context, one_mac, calls in (("conditional", conditional_mac, 37),
                                   ("unconditional_context_none", unconditional_mac, 35)):
        require(flow["contexts"][context] == {"batch_calls": 300, "sample_calls": 2400,
                "linear_calls": 300 * calls, "mac": 300 * one_mac}, "Context accounting")
    cases, checkpoints, compared_fields, next_links = [], [], 0, 0
    for index, (spec, row) in enumerate(zip(order, result["cases"], strict=True)):
        key, reference = spec["key"], references[spec["key"]]
        new_trace = trace[index * 50:(index + 1) * 50]
        old_trace = old_ledger["image_flow"]["trace"][reference["flow_trace_start"]:reference["flow_trace_stop"]]
        require(len(old_trace) == len(new_trace) == 50, "Historical/current trace slice")
        context = arrays["inputs"][f"seed{spec['seed']}__{spec['posterior']}__context"]
        if spec["context"] == "cyclic_shift_1":
            context = context[(np.arange(8) + 1) % 8]
        noise = arrays["noises"][f"seed{spec['seed']}__flow_noise"]
        require(context.shape == noise.shape == (8, 1, 768)
                and context.dtype == noise.dtype == np.float32
                and np.isfinite(context).all() and np.isfinite(noise).all(), "Input tensor geometry")
        require(array_sha(context) == row["context_sha256"] == reference["context_sha256"]
                and array_sha(noise) == row["initial_noise_sha256"] == reference["initial_noise_sha256"],
                "Historical/current context or noise bytes")
        for offset, (new, old) in enumerate(zip(new_trace, old_trace, strict=True)):
            require(new["call"] == index * 50 + offset + 1
                    and old["call"] == reference["flow_trace_start"] + offset + 1,
                    "Trace call ordering")
            for field in pins["trace_fields"]:
                require(new[field] == old[field], "Trace field differs: " + key + "/" + field)
                compared_fields += 1
            expected_context = "conditional" if offset % 2 == 0 else "unconditional_context_none"
            require(new["context"] == expected_context and new["raw_shape"] == [8, 1, 768]
                    and new["class_labels"] == [0] * 8, "Trace context or geometry")
            require(new["context_sha256"] == (array_sha(context) if offset % 2 == 0 else None),
                    "Trace context checksum")
            require(len(new["time"]) == 8 and len(set(new["time"])) == 1,
                    "Batch clock must be common")
        for step in range(25):
            require(new_trace[2 * step]["raw_sha256"] == new_trace[2 * step + 1]["raw_sha256"]
                    and new_trace[2 * step]["time"] == new_trace[2 * step + 1]["time"],
                    "Conditional and unconditional step inputs")
        require(new_trace[0]["raw_sha256"] == array_sha(noise), "Trace starts at saved noise")
        grid = np.asarray([new_trace[2 * k]["time"][0] for k in range(25)] + [1.], dtype=np.float32)
        grid_error = float(np.max(np.abs(grid.astype(np.float64) - np.arange(26) / 25)))
        require(grid[0] == 0 and np.all(np.diff(grid) > 0) and grid_error <= np.finfo(np.float32).eps,
                "Observed float32 clock must follow the linear master grid")
        require([item["step"] for item in row["checkpoints"]] == [1, 7, 25], "Checkpoint steps")
        terminal_state = None
        for item in row["checkpoints"]:
            step = item["step"]
            name = key + "_prefix" + str(step) + ".npz"
            require(item["file"] == name, "Checkpoint filename")
            payload = data["results/" + name]
            require(len(payload) == item["bytes"] and sha(payload) == item["sha256"], "Checkpoint receipt")
            saved = load_npz(payload, 2)
            require(set(saved) == {"state", "metadata"}, "Exact checkpoint array set")
            state, metadata_scalar = saved["state"], saved["metadata"]
            require(state.shape == (8, 1, 768) and state.dtype == np.float32
                    and np.isfinite(state).all(), "Checkpoint state geometry/finiteness")
            require(metadata_scalar.shape == () and metadata_scalar.dtype.kind == "U", "Metadata Unicode scalar")
            metadata = json.loads(metadata_scalar.item())
            mb = metadata["binding"]
            expected_binding = dict(binding, context_sha256=array_sha(context), initial_noise_sha256=array_sha(noise),
                                    grid_sha256=array_sha(grid), grid_steps=25, method="euler", cfg_scale=4.,
                                    pred_type="v", noise_scale=1., cfg_rescale_phi=0., scheduler_eps=.05,
                                    sampler_eps=.05, labels_sha256=array_sha(np.zeros(8, dtype=np.int64)),
                                    grid_pos_sha256=array_sha(np.zeros((1, 2), dtype=np.float32)),
                                    null_labels_sha256=array_sha(np.full(8,
                                        weight_shapes["y_embedder.embedding_table.weight"][0] - 1,
                                        dtype=np.int64)))
            require(mb == expected_binding, "Checkpoint runtime binding")
            require(all(type(metadata.get(field)) is int for field in
                        ("step", "total_nfe_budget", "spent_nfe", "remaining_nfe"))
                    and type(metadata.get("terminal")) is bool and type(metadata.get("u")) is float,
                    "Strict checkpoint clock/budget/terminal metadata types")
            expected_metadata = {"schema": "muni-fixed-grid-prefix-v1", "binding": mb, "step": step,
                                 "u": float(grid[step]), "total_nfe_budget": 50, "spent_nfe": 2 * step,
                                 "remaining_nfe": 50 - 2 * step, "state_sha256": array_sha(state),
                                 "terminal": step == 25}
            require(metadata == expected_metadata and item["state_sha256"] == array_sha(state)
                    and item["u"] == float(grid[step]), "Checkpoint clock/state/nonrefundable budget")
            if step < 25:
                for event in new_trace[2 * step:2 * step + 2]:
                    require(event["raw_sha256"] == array_sha(state), "Checkpoint-to-next-call state linkage")
                    next_links += 1
            else:
                terminal_state = state[:, 0, :]
            checkpoints.append({"case": key, "step": step, "u": float(grid[step]),
                                "state_sha256": array_sha(state), "remaining_nfe": 50 - 2 * step})
        endpoint = endpoints[key]
        old_endpoint = arrays["outputs"][key + "__generated_standardized"]
        require(endpoint.shape == (8, 768) and endpoint.dtype == np.float32 and np.isfinite(endpoint).all(),
                "Terminal endpoint geometry/finiteness")
        require(same_array(endpoint, terminal_state) and same_array(endpoint, old_endpoint),
                "Three-way endpoint byte identity")
        require(row["endpoint_sha256"] == row["historical_endpoint_sha256"] == array_sha(endpoint)
                and row["endpoint_max_absolute_error"] == 0., "Endpoint checksum/error receipt")
        per_case_mac = 25 * (conditional_mac + unconditional_mac)
        require(row["decoder_linear_mac"] == reference["dense_mac"] == per_case_mac == 27446476800
                and row["entered_calls"] == row["completed_calls"] == row["trace_events_equal"] == 50
                and row["terminal_noop_calls"] == 0 and row["complete"] is True, "Case accounting")
        cases.append({"key": key, "endpoint_sha256": array_sha(endpoint), "exact_endpoint_equal": True,
                      "trace_events_equal": 50, "decoder_linear_mac": per_case_mac,
                      "max_clock_error_to_exact_fraction": grid_error})
    negative = load_npz(data["results/negative_modified_checkpoint.npz"], 2)
    first = load_npz(data["results/" + keys[0] + "_prefix1.npz"], 2)
    require(negative["metadata"].item() == first["metadata"].item()
            and np.count_nonzero(negative["state"] != first["state"]) == 1
            and array_sha(negative["state"]) != json.loads(negative["metadata"].item())["state_sha256"],
            "Saved tampered-checkpoint artifact must actually differ")
    require(len(result["boundary_checks"]) == len({r["case"] for r in result["boundary_checks"]}) == 18
            and all(r["rejected"] is True and r["new_calls"] == 0 and r["state_unchanged"] is True
                    for r in result["boundary_checks"]), "Stored boundary-check receipts")
    require(result["actual_cost"] == {"entered_batch_calls": 600, "completed_batch_calls": 600,
            "entered_sample_calls": 4800, "decoder_linear_mac": summed_mac}, "Actual-cost summary")
    for name, expected_sha in pins["original_files_sha256"].items():
        require(sha(read_bounded(args.original / name)) == expected_sha, "Original changed during reader")
    require(read_bounded(args.pins) == pins_bytes and read_bounded(args.archive) == archive_bytes,
            "Pinned inputs changed during reader")
    report.update(complete=True, cases=cases, checkpoints=checkpoints, trace_events_equal=600,
                  trace_fields_compared=compared_fields, checkpoint_next_trace_links=next_links,
                  endpoint_triple_byte_equal=12, checkpoint_arrays_verified=36, linear_layers_verified=37,
                  stored_tensor_hash_records_compared=75, decoder_linear_mac=summed_mac,
                  batch_nfe=600, sample_nfe=4800, scientific_npz_materialized=38,
                  original_npz_materialized=4, saved_boundary_receipts_consistent=18,
                  saved_tampered_artifact_detected=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "pins", "original", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter(), time.process_time()
    report = {"schema": "ndu-shared-prefix-independent-review-v1", "complete": False, "failures": [],
              "producer_imported": False, "model_executed": False, "training_steps": 0, "new_noise_draws": 0,
              "review_kind": "posthoc stored artifacts and arithmetic consistency",
              "scope_limits": ["Saved trace entries are compared; the model is not independently replayed.",
                               "Stored before/after hashes are compared; weight payloads are not read.",
                               "Same-process continuation evidence does not establish crash recovery.",
                               "No prefix-quality, early STOP policy, wall-speedup or generalization claim."],
              "runtime": {"python": platform.python_version(), "numpy": np.__version__, "platform": platform.system()},
              "timing_scope": "Reader body after imports; outer execution receipt is needed for full-process wall time."}
    try:
        audit(args, report)
    except Exception:
        report["failures"].append(traceback.format_exc())
    report["wall_seconds"] = time.perf_counter() - started
    report["cpu_seconds"] = time.process_time() - cpu
    report["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    with (args.output / "RESULT.json").open("x") as handle:
        handle.write(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"complete": report["complete"], "failures": report["failures"],
                      "result_sha256": sha((args.output / "RESULT.json").read_bytes())}, allow_nan=False))
    return 0 if report["complete"] else 4


if __name__ == "__main__":
    sys.exit(main())
