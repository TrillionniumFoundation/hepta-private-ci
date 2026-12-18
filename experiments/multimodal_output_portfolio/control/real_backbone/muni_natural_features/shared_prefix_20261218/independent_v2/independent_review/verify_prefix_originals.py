#!/usr/bin/env python3
"""Read frozen archives only; never import model, Torch, NumPy, RNG or science code."""
import argparse
import ast
import hashlib
import io
import json
import math
import re
import resource
import signal
import struct
import sys
import time
import traceback
import zipfile
from pathlib import Path

MIB = 1048576
BUNDLE_SHA = "59cbbde5704301c34c62e7b6b447912e20e20cf9cdb57c8d8e941e68f4f591d8"
SOURCE_PINS = {
    "prefix_cursor.py": "d1b98d64182282677dae2947850796d03cdca6caa84dc597715ff9c52f7d0288",
    "run_prefix.py": "4c3324ab576bc98c73085a2621efd4d63e53b2c571a6294cb285b9a8bf061273",
    "PROTOCOL.json": "c62ac9f4e46eb42f0e1392e3444fcaecb894e21341c26f2e0451b89d24f07b8f",
}
BINDING_SHA = "a861b737e4a24938431a5e812b2772522992e1d501a1498dacec6bbaaea59c6d"
MANIFEST_SHA = "da9d3d0d6f0d4ae6015f2383d59aa916daafb644f9d53c95d9659ccec09a6165"
RESULT_SHA = "3625b580a2d2e49090a4b6a0cb3bfa39e07331b4ee6ce0ca7eee7e5aaad82ff3"
NEGATIVE_NAMES = ["budget_-1", "budget_True", "budget_1.5", "budget_51", "insufficient_0", "insufficient_1", "target_-1", "target_True", "target_1.5", "target_26", "intermediate_terminal_output", "modified_live_state", "modified_live_context", "modified_live_grid", "checkpoint_digest", "checkpoint_model_binding", "checkpoint_context_binding", "checkpoint_state_checksum"]


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_sha(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, allow_nan=False).encode()


def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def json_bytes(data):
    def bad(value):
        raise ValueError("nonfinite JSON literal: " + value)
    return json.loads(data, object_pairs_hook=pairs, parse_constant=bad)


def read_bytes(path, cap=8 * MIB):
    need(path.is_file() and not path.is_symlink(), "regular input file required: " + str(path))
    need(path.stat().st_size <= cap, "input byte cap: " + str(path))
    with path.open("rb") as handle:
        data = handle.read(cap + 1)
    need(len(data) <= cap, "input changed beyond byte cap")
    return data


def zip_members(data, maximum, expanded_limit):
    result, inventory = {}, []
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        need(0 < len(entries) <= maximum and sum(x.file_size for x in entries) <= expanded_limit, "ZIP finite profile")
        for item in entries:
            name = item.filename
            need(not name.startswith("/") and ".." not in name.split("/") and name not in result and not item.is_dir(), "ZIP unique relative file names")
            need(not item.flag_bits & 1 and item.compress_type in (0, 8), "ZIP method/encryption")
            raw = archive.read(item)  # Every entire member is read and CRC checked.
            need(len(raw) == item.file_size, "ZIP member size")
            result[name] = raw
            inventory.append({"name": name, "bytes": len(raw), "crc32": item.CRC, "sha256": sha(raw)})
    return result, inventory


def npy(data):
    need(data[:6] == b"\x93NUMPY" and len(data) >= 10, "NPY magic")
    version = tuple(data[6:8])
    need(version in ((1, 0), (2, 0), (3, 0)), "NPY version")
    width = 2 if version == (1, 0) else 4
    header_size = int.from_bytes(data[8:8 + width], "little")
    end = 8 + width + header_size
    need(0 < header_size <= 16384 and end <= len(data), "NPY header bound")
    header = ast.literal_eval(data[8 + width:end].decode("utf-8" if version == (3, 0) else "latin1"))
    need(type(header) is dict and set(header) == {"descr", "fortran_order", "shape"}, "NPY header fields")
    need(header["fortran_order"] is False, "only stored C-order arrays admitted")
    shape, descr = header["shape"], header["descr"]
    need(type(shape) is tuple and len(shape) <= 8 and all(type(x) is int and 0 <= x <= 16777216 for x in shape), "NPY shape")
    match = re.fullmatch(r"([<>=|])([fiubUS])(\d+)", descr) if type(descr) is str else None
    need(match is not None, "object/structured/unregistered NPY dtype")
    kind, width = match.group(2), int(match.group(3))
    need(0 < width <= 32768, "NPY item width")
    need(kind in "US" or (kind == "f" and width in (4, 8)) or (kind in "iu" and width in (1, 2, 4, 8)) or (kind == "b" and width == 1), "NPY scalar dtype")
    payload = data[end:]
    need(len(payload) == math.prod(shape) * width * (4 if kind == "U" else 1), "NPY exact payload size")
    return {"descr": descr, "shape": shape, "data": payload}


def npz(data, label, inventory):
    members, rows = zip_members(data, 1024, 16 * MIB)
    result = {}
    for row in rows:
        name = row["name"]
        need(re.fullmatch(r"[A-Za-z0-9_.-]+\.npy", name) is not None, "NPZ flat NPY names")
        parsed = npy(members[name])
        result[name] = parsed
        row.update(descr=parsed["descr"], shape=parsed["shape"])
    inventory[label] = rows
    return result


def f32(array, shape):
    need(array["descr"] == "<f4" and array["shape"] == shape, "pinned float32 geometry")
    need(all(math.isfinite(x[0]) for x in struct.iter_unpack("<f", array["data"])), "finite float32 payload")
    return array["data"]


def checkpoint(parts):
    need(set(parts) == {"state.npy", "metadata.npy"}, "checkpoint members")
    meta = parts["metadata.npy"]
    need(meta["shape"] == () and re.fullmatch(r"<U[1-9][0-9]*", meta["descr"]) is not None, "checkpoint Unicode scalar")
    text = meta["data"].decode("utf-32-le")
    need("\0" not in text and len(text.encode()) <= 32768, "checkpoint metadata extent")
    return f32(parts["state.npy"], (8, 1, 768)), json_bytes(text)


def validate(args, report):
    captured = {}
    def capture(path):
        data = read_bytes(path)
        captured[path] = sha(data)
        return data
    bundle = capture(args.bundle)
    need(len(bundle) == 1243496 and sha(bundle) == BUNDLE_SHA, "exact original results ZIP")
    packed, outer_inventory = zip_members(bundle, 49, 8 * MIB)
    need(len(packed) == 49, "49 outer ZIP members")
    need(all(sha(packed["sources/" + k]) == v for k, v in SOURCE_PINS.items()), "frozen three-source identity")
    protocol = json_bytes(packed["sources/PROTOCOL.json"])
    need(sha(packed["SOURCE_BINDING.json"]) == BINDING_SHA, "attempt-v2 source binding")
    launch = json_bytes(packed["SOURCE_BINDING.json"])
    need(launch["publication_commit"] == "764dce2d039e41249d0b403cb08f64d840a6a2de" and launch["new_sources"] == protocol["new_sources"], "launch source commit/pins")
    need(launch["protocol_sha256"] == SOURCE_PINS["PROTOCOL.json"], "launch protocol")
    old_pins = json_bytes(capture(args.old_pins))
    need(old_pins["source_commit"] == "25849acf5fbcedc22b686a3360755608ec12e16d", "original archive commit")
    old_rows = old_pins["files"]
    need(len(old_rows) == 11 and len({x["path"] for x in old_rows}) == 11, "eleven unique original identities")
    need({x["path"]: x["sha256"] for x in old_rows} == protocol["original_files"], "original table/protocol agreement")
    old = {}
    for row in old_rows:
        name = row["path"]
        need(re.fullmatch(r"[A-Za-z0-9_.-]+", name) is not None, "original basename")
        data = capture(args.old / name)
        need(len(data) == row["bytes"] and sha(data) == row["sha256"] and git_sha(data) == row["git_content_sha1"], "original size/SHA256/Git: " + name)
        old[name] = data
    manifest_bytes = packed["results/artifact-manifest.json"]
    need(sha(manifest_bytes) == MANIFEST_SHA, "fixed result manifest")
    manifest = json_bytes(manifest_bytes)
    need(manifest["complete"] is True and manifest["weights_bundled"] is False, "result manifest flags")
    rows = manifest["files"]
    need(len(rows) == 42 and len({x["path"] for x in rows}) == 42, "42 unique result files")
    new = {}
    for row in rows:
        name = row["path"]
        need(re.fullmatch(r"[A-Za-z0-9_.-]+", name) is not None, "result basename")
        data = packed["results/" + name]
        need(len(data) == row["bytes"] and sha(data) == row["sha256"], "result size/SHA256: " + name)
        new[name] = data
    need(set(packed) == {"SOURCE_BINDING.json", "runtime/exit.json", "runtime/stdout.log", "results/artifact-manifest.json"} | {"sources/" + k for k in SOURCE_PINS} | {"results/" + k for k in new}, "complete outer ZIP filename set")
    need(sha(new["RESULT.json"]) == RESULT_SHA, "fixed result bytes")
    result, progress = json_bytes(new["RESULT.json"]), json_bytes(new["PROGRESS.json"])
    need(result["complete"] is True and result["failures"] == [] and result["protocol_sha256"] == SOURCE_PINS["PROTOCOL.json"], "result completion")
    need(result["checkpoint_scope"] == "New cursor objects restored in the same process and model instance.", "restore scope")
    for field in ("training_steps", "new_noise_draws", "encoder_forward_calls", "clip_forward_calls"):
        need(type(result[field]) is int and result[field] == 0, "zero-work scope: " + field)
    for field in ("prefix_quality_evaluated", "heldout_population_claim"):
        need(result[field] is False, "nonclaim: " + field)
    old_result, old_ledger = json_bytes(old["result.json"]), json_bytes(old["executed_ledger.json"])
    ledger, model = json_bytes(new["EXECUTED_LEDGER.json"]), json_bytes(new["MODEL_BINDING.json"])
    old_bindings = json_bytes(old["muni_weight_bindings.json"])
    decoder = next(x for x in old_bindings["bindings"] if x["model"] == "image_decoder_net")
    expected_tensors = {x["parameter"]: x["sha256"] for x in decoder["tensor_bindings"]}
    need(len(expected_tensors) == 75 and model["before"] == expected_tensors == model["after"], "75 recorded tensor identities")
    for key in ("definition_ast_sha256", "sampler_ast_sha256"):
        need(model["definition"][key] == old_bindings[key], "loaded definition identity")
    global_binding = {"decoder_state_sha256": sha(canonical(expected_tensors)), "source_bundle_sha256": sha(canonical(protocol["cached_sources"])), "new_sources_sha256": sha(canonical(protocol["new_sources"])), "precision": protocol["original_precision_profile"], "packages": protocol["packages"]}
    need(model["binding"] == global_binding, "recorded runtime binding")
    need(result["decoder_weights_unchanged"] is True and result["generation_rng_unchanged"] is True, "producer unchanged flags")
    inventory = {}
    old_arrays = {name: npz(old[name + ".npz"], "old/" + name, inventory) for name in ("inputs", "noises", "outputs", "paired_effects")}
    new_arrays = {name: npz(data, "new/" + name, inventory) for name, data in new.items() if name.endswith(".npz")}
    keys = [f"seed{s}_{p}_{c}_steps25" for s in protocol["flow_seeds"] for p in protocol["posterior_types"] for c in protocol["context_types"]]
    need(len(keys) == 12 and [x["key"] for x in result["cases"]] == keys, "complete fixed case order")
    need(set(new_arrays["ENDPOINTS.npz"]) == {k + ".npy" for k in keys}, "twelve exact endpoint names")
    need(set(new) == {"ENDPOINTS.npz", "EXECUTED_LEDGER.json", "MODEL_BINDING.json", "PROGRESS.json", "RESULT.json", "negative_modified_checkpoint.npz"} | {f"{k}_prefix{s}.npz" for k in keys for s in (1, 7, 25)}, "complete output filename set")
    references = {x["key"]: x for x in old_result["rows"] if x["steps"] == 25}
    need(set(references) == set(keys), "historical 25-step case set")
    trace, old_trace = ledger["image_flow"]["trace"], old_ledger["image_flow"]["trace"]
    need(len(trace) == 600 and ledger["completed_calls"] == 600, "actual trace/completion length")
    need([x["call"] for x in trace] == list(range(1, 601)), "new trace call numbering")
    checkpoint_rows, case_rows, first_checkpoint = [], [], None
    shared_opaque = None
    for case_index, row in enumerate(result["cases"]):
        key, reference = row["key"], references[row["key"]]
        segment = trace[case_index * 50:(case_index + 1) * 50]
        historical = old_trace[reference["flow_trace_start"]:reference["flow_trace_stop"]]
        need(len(segment) == len(historical) == 50, "case trace extent")
        for actual, previous in zip(segment, historical):
            need(all(canonical(actual[k]) == canonical(previous[k]) for k in protocol["trace_fields"]), "exact historical trace fields: " + key)
        seed, posterior, context_kind = reference["seed"], reference["posterior"], reference["context"]
        noise = f32(old_arrays["noises"][f"seed{seed}__flow_noise.npy"], (8, 1, 768))
        context = f32(old_arrays["inputs"][f"seed{seed}__{posterior}__context.npy"], (8, 1, 768))
        if context_kind == "cyclic_shift_1":
            context = context[3072:] + context[:3072]
        need(row["context_sha256"] == reference["context_sha256"] == sha(context), "context array binding")
        need(row["initial_noise_sha256"] == reference["initial_noise_sha256"] == sha(noise), "noise array binding")
        clock = []
        for step in range(25):
            conditional, unconditional = segment[2 * step:2 * step + 2]
            t = conditional["time"][0]
            need(conditional["time"] == unconditional["time"] == [t] * 8, "paired scalar clock")
            need(conditional["raw_sha256"] == unconditional["raw_sha256"], "paired raw state")
            need(conditional["context"] == "conditional" and unconditional["context"] == "unconditional_context_none", "conditional call order")
            need(conditional["context_sha256"] == sha(context) and unconditional["context_sha256"] is None, "conditional trace binding")
            need(conditional["raw_shape"] == unconditional["raw_shape"] == [8, 1, 768] and conditional["class_labels"] == unconditional["class_labels"] == [0] * 8, "call geometry/labels")
            clock.append(t)
        clock.append(1.0)
        need(clock[0] == 0.0 and all(a < b for a, b in zip(clock, clock[1:])), "registered clock ordering")
        endpoint = f32(new_arrays["ENDPOINTS.npz"][key + ".npy"], (8, 768))
        previous = f32(old_arrays["outputs"][key + "__generated_standardized.npy"], (8, 768))
        need(endpoint == previous and row["endpoint_sha256"] == row["historical_endpoint_sha256"] == sha(endpoint), "byte-exact endpoint")
        need(row["complete"] is True and row["endpoint_max_absolute_error"] == 0.0, "reported endpoint completion")
        need([x["step"] for x in row["checkpoints"]] == [1, 7, 25], "checkpoint step order")
        for cp in row["checkpoints"]:
            step, name = cp["step"], cp["file"]
            need(name == f"{key}_prefix{step}.npz" and len(new[name]) == cp["bytes"] and sha(new[name]) == cp["sha256"], "checkpoint receipt identity")
            state, metadata = checkpoint(new_arrays[name])
            opaque = {k: metadata["binding"][k] for k in ("grid_pos_sha256", "null_labels_sha256")}
            need(all(re.fullmatch(r"[0-9a-f]{64}", v) for v in opaque.values()), "opaque binding digest syntax")
            if shared_opaque is None:
                shared_opaque = opaque
            need(opaque == shared_opaque, "opaque binding consistency")
            bound = dict(global_binding, **opaque, context_sha256=sha(context), initial_noise_sha256=sha(noise), grid_sha256=sha(struct.pack("<26f", *clock)), labels_sha256=sha(struct.pack("<8q", *([0] * 8))), grid_steps=25, method="euler", cfg_scale=4.0, pred_type="v", noise_scale=1.0, cfg_rescale_phi=0.0, scheduler_eps=0.05, sampler_eps=0.05)
            expected = {"schema": "muni-fixed-grid-prefix-v1", "binding": bound, "step": step, "u": float(clock[step]), "total_nfe_budget": 50, "spent_nfe": 2 * step, "remaining_nfe": 50 - 2 * step, "state_sha256": sha(state), "terminal": step == 25}
            need(canonical(metadata) == canonical(expected), "checkpoint exact metadata")
            need(cp["state_sha256"] == sha(state) and cp["u"] == metadata["u"], "checkpoint report fields")
            need(sha(state) == segment[2 * step]["raw_sha256"] if step < 25 else state == endpoint, "checkpoint continuation/terminal bytes")
            if first_checkpoint is None:
                first_checkpoint = (state, metadata)
            checkpoint_rows.append({"file": name, "step": step, "state_sha256": sha(state), "npz_crc_members": 2, "metadata_exact": True, "next_trace_or_endpoint_match": True})
        for field in ("entered_calls", "completed_calls", "trace_events_equal"):
            need(row[field] == 50, "per-case calls")
        need(row["decoder_linear_mac"] == 27446476800 and row["terminal_noop_calls"] == 0, "per-case cost/no-op")
        case_rows.append({"key": key, "endpoint_sha256": sha(endpoint), "max_absolute_error": 0.0, "exact_trace_events": 50})
    negative_state, negative_meta = checkpoint(new_arrays["negative_modified_checkpoint.npz"])
    original_state, original_meta = first_checkpoint
    need(canonical(negative_meta) == canonical(original_meta) and negative_state[4:] == original_state[4:], "negative checkpoint isolated mutation")
    need(negative_state[:4] == struct.pack("<f", struct.unpack("<f", original_state[:4])[0] + 1.0) and sha(negative_state) != negative_meta["state_sha256"], "negative state/checksum mismatch")
    need([x["case"] for x in result["boundary_checks"]] == NEGATIVE_NAMES, "eighteen recorded rejection names")
    need(all(x["rejected"] is True and x["new_calls"] == 0 and x["state_unchanged"] is True and x["error_type"] == "ValueError" for x in result["boundary_checks"]), "recorded rejection outcomes")
    flow, original_flow = ledger["image_flow"], old_ledger["image_flow"]
    for section in ("layers", "contexts"):
        need(set(flow[section]) == set(original_flow[section]), "ledger named support")
        for name, fields in original_flow[section].items():
            for field, old_value in fields.items():
                expected = old_value if field in ("in_features", "out_features") else old_value * 25 // 33
                need(field in ("in_features", "out_features") or old_value * 25 % 33 == 0, "exact historical count ratio")
                need(flow[section][name][field] == expected, "layer/context aggregate")
    need(all(x["mac"] == 8 * x["calls"] * x["in_features"] * x["out_features"] for x in flow["layers"].values()), "linear MAC arithmetic")
    need(sum(x["mac"] for x in flow["layers"].values()) == flow["linear_mac"] == 329357721600, "sum of layer MAC")
    need(flow["batch_calls"] == 600 and flow["linear_calls"] == sum(x["calls"] for x in flow["layers"].values()) == 21600, "ledger totals")
    cost = {"entered_batch_calls": 600, "completed_batch_calls": 600, "entered_sample_calls": 4800, "decoder_linear_mac": 329357721600}
    need(result["actual_cost"] == cost and progress == dict(complete=True, cases=12, **cost), "result/progress/ledger costs")
    need(len(checkpoint_rows) == 36 and result["precision_checks"] == 1203, "recorded checkpoint/precision totals")
    for path, expected in captured.items():
        need(sha(read_bytes(path)) == expected, "input changed during read: " + str(path))
    report.update(passed=True, original_files=11, original_bytes=sum(map(len, old.values())), result_files=42, result_bytes=sum(map(len, new.values())), outer_zip_inventory=outer_inventory, cases=case_rows, checkpoints=checkpoint_rows, trace_events=600, trace_fields=protocol["trace_fields"], verified_cost=cost, recorded_rejections=18, npz_inventory=inventory, input_sha256={str(p): h for p, h in captured.items()}, producer_resources={k: result[k] for k in ("cpu_seconds_before_publication", "wall_seconds_before_publication", "peak_rss_bytes")}, limits_of_review=["Same-process/new-cursor evidence only; no crash/process restart test.", "Recorded tensor hashes checked; weights were not loaded or independently rehashed here.", "Grid-position/null-label digests checked for consistency; their hidden tensors were not reconstructed.", "Rejection receipts checked, not re-executed.", "No quality, natural control benefit, training, new RNG or population claim."])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "old", "old-pins", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    need(not args.out.resolve().is_relative_to(args.old.resolve()), "output must be outside original tree")
    args.out.mkdir(parents=True, exist_ok=False)
    started, cpu = time.monotonic(), time.process_time()
    report = {"schema": "hepta.prefix-v2-independent-original-reader.v1", "passed": False, "failures": [], "model_calls": 0, "science_or_model_modules_imported": False, "source_sha256": sha(Path(__file__).read_bytes())}
    resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 * MIB, 2 * MIB))
    def alarm(signum, frame):
        raise TimeoutError("30-second data-reader wall limit")
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(30)
    try:
        validate(args, report)
    except BaseException:
        report["passed"] = False
        report["failures"].append(traceback.format_exc()[-16384:])
    report["reader_cpu_seconds_before_publication"] = time.process_time() - cpu
    report["reader_wall_seconds_before_publication"] = time.monotonic() - started
    usage = resource.getrusage(resource.RUSAGE_SELF)
    report["reader_peak_rss_bytes"] = usage.ru_maxrss if sys.platform == "darwin" else usage.ru_maxrss * 1024
    if report["reader_peak_rss_bytes"] > 256 * MIB:
        report["passed"] = False
        report["failures"].append("observed reader RSS above 256 MiB")
    with (args.out / "verification.json").open("x") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
        handle.write("\n")
    signal.alarm(0)
    print(json.dumps({"passed": report["passed"], "failures": report["failures"], "output": str(args.out / "verification.json"), "verification_sha256": sha((args.out / "verification.json").read_bytes())}))
    return 0 if report["passed"] else 2


if __name__ == "__main__":
    sys.exit(main())
