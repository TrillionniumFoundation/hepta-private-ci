"""Read-only, actual-layer-input Laya capture after external admission/sandbox.

This module does not import torch until run_capture. It never constructs an
optimizer, calls backward, writes a candidate, or manufactures an activation
from an output probability. Private tensor artifacts are historical TRAIN data.
"""
from __future__ import annotations
import hashlib, json, math, os, stat, struct, sys, time
from pathlib import Path

TARGETS = ("scorer.1", "scorer.3", "act_head.2")
WIDTHS = {"scorer.1": 768, "scorer.3": 768, "act_head.2": 256}

def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)

def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode()

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def read_bound(item, limit=16 << 20):
    path = Path(item["path"])
    need(path.is_absolute() and not path.is_symlink(), "ABSOLUTE_REGULAR_INPUT")
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    need(stat.S_ISREG(before.st_mode) and len(raw) <= limit and (before.st_ino, before.st_size, before.st_mtime_ns,
         before.st_ctime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns,
         after.st_ctime_ns), "INPUT_CHANGED_OR_OVERSIZED")
    need(pin(raw) == item["identity"], "INPUT_IDENTITY:" + path.name)
    return raw

def write_once(path, raw):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    path.chmod(0o400)
    return pin(raw)

def checked_rows(request):
    """Bind already extracted historical inputs to original artifact receipts."""
    rows = json.loads(read_bound(request["rows"]))
    job = json.loads(read_bound(request["job"]))
    child = json.loads(read_bound(request["models"]["candidate"]["manifest"]))
    parent = json.loads(read_bound(request["models"]["parent"]["manifest"]))
    need(child["candidate_id"] == request["candidate_id"], "REQUESTED_CANDIDATE_ID")
    for role, manifest in (("parent", parent), ("candidate", child)):
        need(manifest["adapter_sha256"] == request["models"][role]["adapter"]["identity"]["sha256"],
             "MANIFEST_ADAPTER_IDENTITY:" + role)
    need(rows["job"] == request["job"]["identity"] and rows["candidate"] ==
         request["models"]["candidate"]["manifest"]["identity"], "ROW_ORIGIN_BINDING")
    need(child["parent_id"] == parent["candidate_id"] == job["parent_id"], "PARENT_ID")
    need(child["base_id"] == parent["base_id"] and child["price_input_profile"] ==
         child["parent_price_input_profile"] == "LEGACY_RAW_CAUSAL_QUOTES_V1", "MODEL_PROFILE")
    from laya_cell.integrity import digest
    from laya_cell.resident_row_accounting import row_id
    prices = rows["price_rows"]
    ids = [row_id(row) for row in prices]
    need(len(ids) == len(set(ids)) == 32 and set(ids) == set(job["training_row_ids"]), "PRICE32")
    receipts = {}
    for role, key in (("parent", "parent_price_forward_receipts"),
                      ("candidate", "final_price_raw_forward_receipts")):
        rec = child[key]
        need([x["training_row_id"] for x in rec] == ids, "PRICE_ORIGINAL_ROW_ORDER")
        for row, receipt in zip(prices, rec):
            need(receipt["price_input_id"] == digest(row["state"]), "PRICE_INPUT_ID")
            if role == "candidate":
                need(receipt["target_class"] == row["target_class"], "PRICE_TARGET_ID")
        receipts[role] = rec
    actions = {row["row_id"]: row for row in rows["action_rows"]}
    pairs = rows["closed_action_header"]["pair_row_ids"]
    flattened = [identity for pair in pairs for identity in pair]
    need(len(pairs) == 20 and len(flattened) == len(set(flattened)) == 40 and
         set(flattened) == set(actions), "ACT20_DISJOINT_PAIRS")
    for pair in pairs:
        need(len(pair) == 2 and sorted(bool(actions[k]["parent_correct"]) for k in pair) ==
             [False, True], "ORIGINAL_BALANCED_ACT_PAIR")
    need(rows["dataset"] == request["dataset"]["identity"] and
         rows["closed_action_source"] == request["closed_action_source"]["identity"],
         "HISTORICAL_SNAPSHOT_BINDING")
    # These are fixed snapshots. No prospective labels or current live feed is
    # used, and this does not re-certify every original source-prefix archive.
    read_bound(request["dataset"]); read_bound(request["closed_action_source"])
    return job, parent, child, prices, [[actions[k] for k in pair] for pair in pairs], receipts

def run_capture(request, output, hip_context):
    import torch
    from safetensors.torch import load as load_safetensors_bytes
    from laya_cell.model import (load_verified_laya, require_pocket4_gpu,
                                 tensor_hash, worker_resource_usage)
    from laya_cell.resident_model import ResidentDecisionCell
    from laya_cell.dataset import encode_rows
    from laya_cell.integrity import read_json
    from laya_cell import resident_hip_runtime as hip
    output = Path(output)
    started_cpu, started_wall = time.process_time(), time.monotonic()
    need(torch.__version__ == request["torch_version"], "ORIGINAL_TORCH_VERSION")
    need(sys.byteorder == "little", "F32_LITTLE_ENDIAN_HOST")
    job, parent, child, prices, pairs, receipts = checked_rows(request)
    torch.set_num_threads(2)
    torch.manual_seed(20261007)
    device = require_pocket4_gpu()
    torch.cuda.reset_peak_memory_stats()
    load_cpu, load_wall = time.process_time(), time.monotonic()
    base = Path(job["base_directory"])
    base_manifest = json.loads(read_bound(request["base_manifest"]))
    model, tokenizer, base_id = load_verified_laya(base, base_manifest)
    need(base_id == parent["base_id"], "BASE_ID")
    cell = ResidentDecisionCell(model, base_id)
    load_timing = {"CPU_seconds": time.process_time()-load_cpu,
                   "wall_seconds": time.monotonic()-load_wall}
    counts = {"complete_model_calls": 0, "encoder_calls": 0,
              "target_hook_calls": {name: 0 for name in TARGETS}}
    active = {"record": None, "captures": None}

    def encoder_hook(_module, _args, _result):
        counts["encoder_calls"] += 1

    def capture_hook(name):
        def hook(_module, args):
            need(active["record"] is not None and len(args) == 1, "ACTIVE_SINGLE_INPUT")
            tensor = args[0]
            need(isinstance(tensor, torch.Tensor) and tensor.dtype == torch.float32 and
                 tensor.shape[-1] == WIDTHS[name] and not torch.is_grad_enabled(),
                 "ACTUAL_F32_TARGET_INPUT")
            need(name not in active["captures"], "ONE_TARGET_CALL_PER_COMPLETE_FORWARD")
            # Observe only; returning None never replaces arguments or outputs.
            # Full 256-wide ACT input is retained, not just its 64 editable columns.
            host = tensor.detach().cpu().contiguous()
            need(bool(torch.isfinite(host).all()), "FINITE_TARGET_INPUT")
            raw = host.numpy().astype("<f4", copy=False).tobytes(order="C")
            stem = active["record"]["stem"]
            filename = stem + "/" + name.replace(".", "_") + ".f32le"
            identity = write_once(output/filename, raw)
            active["captures"][name] = {
                "path": filename, "identity": identity,
                "observed_shape": list(tensor.shape), "observed_stride": list(tensor.stride()),
                "observed_dtype": str(tensor.dtype), "observed_device": str(tensor.device),
                "observed_requires_grad": tensor.requires_grad,
                "storage_format": "F32_LE_C_CONTIGUOUS_OBSERVATION_COPY",
                "source": "ACTUAL_MODULE_FORWARD_PRE_HOOK",
                "editable_input_columns": list(range(64)) if name == "act_head.2" else "ALL_768",
                "return_value": None}
            counts["target_hook_calls"][name] += 1
        return hook

    hooks = [cell.model.encoder.register_forward_hook(encoder_hook)]
    hooks.extend(cell.model.get_submodule(name).register_forward_pre_hook(capture_hook(name))
                 for name in TARGETS)
    records, roles = [], {}
    try:
        for role in ("parent", "candidate"):
            item = request["models"][role]
            # Deserialize exactly the bytes that passed the manifest-bound hash,
            # not a second path open that could observe an intermediate ABA.
            state = load_safetensors_bytes(read_bound(item["adapter"]))
            cell.restore_parent(state, allow_scorer_only=role == "parent")
            cell.eval()
            before = {k: tensor_hash(v) for k, v in cell.trainable_state().items()}
            # Parent ACT A is a reproducible wrapper initialization with B=0;
            # it is not falsely presented as a previously observed parent tensor.
            role_record = {"adapter": item["adapter"]["identity"], "trainable_before": before,
                "parent_ACT_initial_A_is_reconstructed_seed_not_observed": role == "parent",
                "parent_ACT_effective_delta_is_zero": role == "parent",
                "call_profile": "FROZEN_EVAL_NO_GRAD",
                "ACT_historical_training_grad_mode_replayed": False}
            role_cpu, role_wall = time.process_time(), time.monotonic()
            discrepancies = []
            for phase, groups in (("PRICE", [[r] for r in prices]), ("ACT", pairs)):
                for index, selected in enumerate(groups):
                    stem = role + "/" + phase + "/" + f"{index:03d}"
                    identity_rows = [r.get("row_id") for r in selected] if phase == "ACT" else [receipts[role][index]["training_row_id"]]
                    inputs = {"state": [r["state"] for r in selected],
                              "question": [r["question"] for r in selected]}
                    active["record"] = {"stem": stem}; active["captures"] = {}
                    batch = encode_rows(tokenizer, selected,
                        price_input_profile=child["price_input_profile"] if phase == "PRICE" else None)
                    encoded_pins = {k: {"shape": list(v.shape), "dtype": str(v.dtype),
                        "normalized_tensor_hash": tensor_hash(v)} for k, v in batch.items()}
                    batch = {k: v.to(device) for k, v in batch.items()}
                    torch.cuda.synchronize(); cpu, wall = time.process_time(), time.monotonic()
                    with torch.no_grad():
                        price_logits, action_logits = cell(**batch)
                        probability = price_logits.softmax(-1)
                    torch.cuda.synchronize()
                    timing = {"CPU_seconds": time.process_time()-cpu,
                              "synchronized_wall_seconds": time.monotonic()-wall}
                    counts["complete_model_calls"] += 1
                    need(set(active["captures"]) == set(TARGETS), "ALL_THREE_INPUTS_CAPTURED")
                    need(bool(torch.isfinite(price_logits).all()) and
                         bool(torch.isfinite(action_logits).all()), "FINITE_COMPLETE_OUTPUT")
                    outputs = {k: v.detach().cpu().tolist() for k, v in (
                        ("price_logits", price_logits), ("action_logits", action_logits),
                        ("raw_PRICE_probabilities", probability))}
                    output_pins = {k: tensor_hash(v) for k, v in (
                        ("price_logits", price_logits), ("action_logits", action_logits))}
                    raw_equal = None
                    if phase == "PRICE":
                        observed = outputs["raw_PRICE_probabilities"][0]
                        expected = receipts[role][index]["raw_probs"]
                        need(len(observed) == len(expected) == 7, "PRICE_SEVEN_OUTPUTS")
                        raw_equal = all(float(a).hex() == float(b).hex() for a,b in zip(observed,expected))
                        if not raw_equal:
                            discrepancies.append({"row": index, "maximum_absolute_error":
                                max(abs(a-b) for a,b in zip(observed,expected)),
                                "saved": expected, "actual": observed})
                    records.append({"role": role, "phase": phase, "index": index,
                        "row_ids": identity_rows, "raw_input_identity": pin(wire(inputs)),
                        "encoded_input_pins": encoded_pins,
                        "actual_layer_inputs": active["captures"], "outputs": outputs,
                        "output_tensor_pins": output_pins,
                        "saved_PRICE_receipt_exact_word_match": raw_equal, "timing": timing,
                        "requires_grad_mode": False, "model_training_mode": False,
                        "ACT_inputs_conditioned_on_this_role_PRICE_parameters": phase == "ACT"})
                    active["record"] = None; active["captures"] = None
                    del batch, price_logits, action_logits, probability
            after = {k: tensor_hash(v) for k, v in cell.trainable_state().items()}
            need(after == before and all(p.grad is None for p in cell.parameters()), "NO_PARAMETER_OR_GRADIENT_MUTATION")
            cell.assert_frozen()
            role_record.update(trainable_after=after, frozen_pretrained_parameters_unchanged=True,
                full_forward_calls=52, PRICE_rows=32, ACT_pairs=20, ACT_rows=40,
                saved_PRICE_discrepancies=discrepancies,
                CPU_seconds=time.process_time()-role_cpu, wall_seconds=time.monotonic()-role_wall)
            roles[role] = role_record
    finally:
        for hook in hooks: hook.remove()
    need(counts["complete_model_calls"] == counts["encoder_calls"] == 104 and
         all(n == 104 for n in counts["target_hook_calls"].values()), "EXACT_CAPTURE_BUDGET")
    # Check the input artifacts again before a completed receipt is published.
    for item in (request["job"], request["rows"], request["base_manifest"],
                 request["dataset"], request["closed_action_source"]):
        read_bound(item)
    for item in request["models"].values():
        read_bound(item["manifest"]); read_bound(item["adapter"])
    row_pin = write_once(output/"CAPTURED_ROWS.private.json", wire(records)+b"\n")
    hip_proof = hip.prove(hip_context, "BEFORE_PUBLISH")
    result = {"schema": "hepta.wsp.laya-actual-layer-input-capture.v1", "roles": roles,
        "counts": counts, "captured_rows": row_pin, "load_timing": load_timing,
        "all_64_saved_PRICE_receipts_match": all(not x["saved_PRICE_discrepancies"] for x in roles.values()),
        "same_seen_historical_TRAIN_data": True, "new_holdout_rows": 0,
        "optimizer_steps": 0, "backward_calls": 0, "candidate_files_written": 0,
        "base_model_copied_or_downloaded": False, "torch_version": torch.__version__,
        "hip_runtime_proof": hip_proof, "resource_usage": worker_resource_usage(),
        "CPU_seconds": time.process_time()-started_cpu, "wall_seconds": time.monotonic()-started_wall,
        "no_historical_ACT_activation_identity_claim": True}
    write_once(output/"RESULT.private.json", wire(result)+b"\n")
    # A backend/dispatch mismatch is retained as a failed qualification. There
    # is no tolerance sweep or silent acceptance of a different historical replay.
    need(result["all_64_saved_PRICE_receipts_match"], "SAVED_PRICE_WORD_REPLAY_FAILED_RETAINED")
    return result
