"""Observe four CPU source94a forwards without changing original model code.

The input bundle and LOCK are frozen before launch. This script never trains,
selects a candidate, computes task quality, or writes outside its create-only
research output directory. It intentionally fails on any old-cache bit mismatch.
"""
from __future__ import annotations
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
import traceback

os.environ.update(
    PYTHONDONTWRITEBYTECODE="1", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
    USE_TF="0", TOKENIZERS_PARALLELISM="false", OMP_NUM_THREADS="2",
    MKL_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2",
    CUDA_VISIBLE_DEVICES="", HIP_VISIBLE_DEVICES="", ROCR_VISIBLE_DEVICES="")
sys.dont_write_bytecode = True
START = time.monotonic()
PIN_PROTOCOL = "b6d9613aaa24b7fb2de6a683cf313765927a839d1d4bd23f5f678b3479783252"
BASE_SHA = "9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204"
BASE_ID = "24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7"
BASE_MANIFEST_SHA = "3e5ec6c86be1cfa0bad3835467a7dd4b06f59f76dc956e920a3fcd2de6428701"
COMMON_SHA = "09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f"
IDS4_SHA = "0f5715e948be5370d364179e64c04c05a9b4635a26e32022fa2182c3e8579096"
IDS32_SHA = "1d42ea525adf3f173454a0ac36ed2e9b2be3044701e0655c4f2b7d21aa6af7e8"
TOKENS = (381, 843, 837, 842)
OUT = None
REPORT = {
    "schema": "wsp.r22.act.latest-source-four-state-capture-result.v1",
    "captured_model": "SOURCE_94A_LATEST_TRAINED_CANDIDATE_NOT_ASSERTED_DEPLOYED",
    "source_sha256": "94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0",
    "configured_parent_sha256": "52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73",
    "protocol_sha256": PIN_PROTOCOL,
    "scope": "ORIGINAL_FOUR_ALREADY_USED_TRAINING_STATES_NOT_HOLDOUT",
    "attempted_model_forwards": 0, "model_forward_count": 0, "model_loaded": False,
    "accepted_capture": False, "optimizer_steps": 0,
    "quality_metrics_computed": False, "labels_emitted": False,
    "production_writes": False, "source_code_modified": False, "ast_rewrite": False,
    "device": "cpu", "threads": 2, "interop_threads": 1, "batch_size": 1
}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def snapshot(path, maximum, keep=True):
    p = Path(path)
    if not p.is_absolute() or p.resolve() != p:
        raise RuntimeError("INPUT_PATH_IDENTITY")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > maximum:
            raise RuntimeError("INPUT_TYPE_OR_SIZE")
        h = hashlib.sha256()
        blocks = []
        while True:
            block = os.read(fd, 1024 * 1024)
            if not block:
                break
            h.update(block)
            if keep:
                blocks.append(block)
        after = os.fstat(fd)
        identity = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
        if identity(before) != identity(after):
            raise RuntimeError("INPUT_CHANGED_DURING_READ")
        return (b"".join(blocks) if keep else None,
                {"bytes": before.st_size, "sha256": h.hexdigest(),
                 "identity": list(identity(before))})
    finally:
        os.close(fd)

def write_new(name, raw):
    if OUT is None or Path(name).name != name:
        raise RuntimeError("OUTPUT_SCOPE")
    fd = os.open(OUT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
    try:
        view = memoryview(raw)
        while view:
            done = os.write(fd, view)
            view = view[done:]
        os.fsync(fd)
    finally:
        os.close(fd)

def checkpoint_time():
    if time.monotonic() - START > 240:
        raise RuntimeError("COOPERATIVE_CAPTURE_TIME_LIMIT")

def event(name, **fields):
    print(json.dumps({"event": name, **fields}, sort_keys=True), flush=True)

def memory_available():
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("MEMAVAILABLE_UNAVAILABLE")

def main():
    global OUT
    bundle = json.loads(sys.stdin.read())
    protocol_raw = bundle["protocol_text"].encode()
    if sha(protocol_raw) != PIN_PROTOCOL:
        raise RuntimeError("LOCK_CHANGED")
    protocol = json.loads(protocol_raw)
    original_argv = sys.orig_argv
    if "-c" not in original_argv:
        raise RuntimeError("CAPTURE_REQUIRES_PINNED_DURABLE_C_ARGUMENT")
    actual_source = original_argv[original_argv.index("-c") + 1].encode()
    if sha(actual_source) != bundle["capture_source_sha256"]:
        raise RuntimeError("CAPTURE_SOURCE_DIGEST_CHANGED")
    closure_raw = bundle["source_closure_receipt_text"].encode()
    closure = bundle["source_closure"]
    if (sha(closure_raw) != bundle["source_closure_receipt_sha256"]
            or json.loads(closure_raw) != closure):
        raise RuntimeError("SOURCE_CLOSURE_RECEIPT_BINDING")
    if (closure.get("original_verify_source_prefixes_passed") is not True
            or closure.get("model_executed") is not False
            or closure.get("torch_imported") is not False
            or closure.get("base_id") != BASE_ID):
        raise RuntimeError("SOURCE_CLOSURE_NOT_PASSED")
    if bundle.get("source_closure_terminal_state") != "succeeded":
        raise RuntimeError("SOURCE_CLOSURE_NOT_TERMINAL")
    out = Path(bundle["output"])
    if not out.is_absolute() or out.parent.resolve() != out.parent:
        raise RuntimeError("OUTPUT_PARENT_IDENTITY")
    out.mkdir(mode=0o700, exist_ok=False)
    OUT = out
    write_new("LOCK.json", protocol_raw)
    REPORT["source_closure_receipt_sha256"] = bundle["source_closure_receipt_sha256"]
    REPORT["capture_source_sha256"] = bundle["capture_source_sha256"]
    REPORT["mem_available_before_import_bytes"] = memory_available()
    if REPORT["mem_available_before_import_bytes"] < 4 * 1024**3:
        raise RuntimeError("MEMAVAILABLE_BELOW_FROZEN_4GIB_GATE")
    event("start", mem_available=REPORT["mem_available_before_import_bytes"])
    inputs, observations = {}, {}
    for role, pin in bundle["inputs"].items():
        raw, observed = snapshot(pin["path"], pin["max_bytes"])
        if observed["sha256"] != protocol["pinned_input_sha256"][role]:
            raise RuntimeError("INPUT_PIN_CHANGED_" + role)
        inputs[role], observations[role] = raw, observed
    job = json.loads(inputs["job"])
    if sha(Path(job["base_directory"], "base-manifest.json").read_bytes()) != BASE_MANIFEST_SHA:
        raise RuntimeError("BASE_MANIFEST_CHANGED")
    runtime = Path(job["runtime_directory"])
    runtime_before = {}
    for relative, expected in job["runtime_sha256"].items():
        if not relative.endswith(".py"):
            continue
        if (Path(relative).is_absolute() or ".." in Path(relative).parts
                or Path(relative).parts[0] not in ("learn", "scripts")):
            raise RuntimeError("RUNTIME_PATH")
        _, item = snapshot(runtime / relative, 2 * 1024**2, keep=False)
        if item["sha256"] != expected:
            raise RuntimeError("RUNTIME_SOURCE_CHANGED_" + relative)
        runtime_before[relative] = item
    sys.path.insert(0, str(runtime / "learn"))
    import numpy as np
    import torch
    if torch.__version__ != "2.13.0+rocm7.14.0" or np.__version__ != "2.4.1":
        raise RuntimeError("NUMERIC_PACKAGE_VERSION_CHANGED")
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    from safetensors.torch import load as load_safetensors
    from laya_cell.integrity import read_json, CODE_BLOBS, git_blob
    from laya_cell.dataset import rows_for_training, verify_source_prefixes, encode_rows
    from laya_cell.source_read_budget import source_read_budget
    from laya_cell.resident_row_accounting import row_id
    from laya_cell import resident_training_v8, resident_training_v3
    from laya_cell.model import load_verified_laya
    from laya_cell.resident_model import ResidentDecisionCell
    dataset = json.loads(inputs["dataset"])
    with source_read_budget(int(time.time() * 1000) + 60000):
        verify_source_prefixes(dataset)
    rows, _ = rows_for_training(dataset, job["window"])
    rows = resident_training_v3.primary_rows(resident_training_v8.timed_rows(rows, dataset))
    indexed = {row_id(row): row for row in rows}
    ids = job["training_row_ids"]
    canonical_ids = lambda value: json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()
    if (len(ids) != 32 or len(set(ids)) != 32
            or sha(canonical_ids(ids)) != IDS32_SHA
            or sha(canonical_ids(ids[:4])) != IDS4_SHA):
        raise RuntimeError("ORIGINAL_ROW_ORDER_CHANGED")
    selected = [indexed[value] for value in ids[:4]]
    if any(row["horizon_sec"] != 300 for row in selected):
        raise RuntimeError("ORIGINAL_HORIZON_CHANGED")
    # The NPZ loader is lazy; the label array is never requested.
    feature_archive = np.load(io.BytesIO(inputs["features"]), allow_pickle=False)
    old_features = np.array(feature_archive["features"], copy=True)
    old_hidden = np.array(feature_archive["parent_final_hidden"], copy=True)
    old_probabilities = np.array(feature_archive["parent_probs"], copy=True)
    old_source_probabilities = np.array(feature_archive["latest_probs"], copy=True)
    feature_archive.close()
    old4_archive = np.load(io.BytesIO(inputs["snapshot4"]), allow_pickle=False)
    old4 = {name: np.array(old4_archive[name], copy=True) for name in old4_archive.files}
    old4_archive.close()
    parent_act_receipt = json.loads(inputs["parent_act_receipt"])
    if (parent_act_receipt["accepted_capture"] is not True
            or parent_act_receipt["parent_ACT_B_zero"] is not True
            or parent_act_receipt["model_forward_count"] != 4):
        raise RuntimeError("PARENT_CAPTURE_STATUS")
    with np.load(io.BytesIO(inputs["parent_act_capture"]), allow_pickle=False) as archive:
        if set(archive.files) != set(parent_act_receipt["arrays"]) or len(archive.files) != 27:
            raise RuntimeError("PARENT_CAPTURE_ARRAY_SET")
        parent_act = {name: np.array(archive[name], copy=True) for name in archive.files}
    for name, value in parent_act.items():
        pin = parent_act_receipt["arrays"][name]
        if (list(value.shape) != pin["shape"] or str(value.dtype) != pin["dtype"]
                or sha(value.tobytes(order="C")) != pin["raw_c_order_sha256"]
                or not np.isfinite(value).all()):
            raise RuntimeError("PARENT_CAPTURE_ARRAY_PIN_" + name)
    if (old_source_probabilities.shape != (32, 7)
            or old_source_probabilities.dtype != np.float32):
        raise RuntimeError("ORIGINAL_SOURCE_PROBABILITY_SHAPE")
    if (old_features.shape != (32, 7, 768) or old_features.dtype != np.float32
            or old_hidden.shape != (32, 7, 768) or old_hidden.dtype != np.float32
            or old_probabilities.shape != (32, 7) or old_probabilities.dtype != np.float32):
        raise RuntimeError("ORIGINAL_CACHE_SHAPE")
    checkpoint_time()
    before_load = memory_available()
    REPORT["mem_available_before_model_bytes"] = before_load
    if before_load < 4 * 1024**3:
        raise RuntimeError("MEMAVAILABLE_BEFORE_MODEL_BELOW_FROZEN_4GIB_GATE")
    base_dir = Path(job["base_directory"])
    raw, tokenizer, base_id = load_verified_laya(
        base_dir, read_json(base_dir / "base-manifest.json"), enforce_gpu=False)
    REPORT["model_loaded"] = True
    if base_id != BASE_ID:
        raise RuntimeError("BASE_ID_CHANGED")
    import laya
    common_path = Path(laya.__file__).parent / "common.py"
    if sha(common_path.read_bytes()) != COMMON_SHA:
        raise RuntimeError("UPSTREAM_COMMON_CHANGED")
    upstream_before = {}
    for name, expected in CODE_BLOBS.items():
        path = Path(laya.__file__).parent / name
        raw_source, observed = snapshot(path, 1024**2)
        if git_blob(raw_source) != expected:
            raise RuntimeError("UPSTREAM_BLOB_CHANGED")
        upstream_before[str(path)] = observed
    parent = load_safetensors(inputs["parent"])
    if set(parent) != {"model.scorer.1.A", "model.scorer.1.B",
                       "model.scorer.3.A", "model.scorer.3.B"}:
        raise RuntimeError("PARENT_MASK_CHANGED")
    cell = ResidentDecisionCell(raw, base_id)
    cell.restore_parent(parent, allow_scorer_only=True)
    cell.eval()
    complete_parent = {name: value.detach().clone()
                       for name, value in cell.trainable_state().items()}
    parent_bytes = {name: value.detach().cpu().contiguous().numpy().tobytes()
                    for name, value in complete_parent.items()}
    if (set(complete_parent) != set(parent) |
            {"model.act_head.2.A", "model.act_head.2.B"}
            or torch.count_nonzero(complete_parent["model.act_head.2.B"]).item() != 0):
        raise RuntimeError("PARENT_ACTION_FACTORS_CHANGED")
    if any(p.dtype != torch.float32 or p.device.type != "cpu" for p in cell.parameters()):
        raise RuntimeError("PARENT_NOT_CPU_FP32")
    if any(module.training for module in cell.modules()):
        raise RuntimeError("PARENT_NOT_EVAL")
    def array(value):
        return value.detach().cpu().contiguous().numpy().copy()
    def exact(left, right, name):
        if (left.dtype != right.dtype or left.shape != right.shape
                or left.tobytes(order="C") != right.tobytes(order="C")):
            raise RuntimeError("EXACT_PARITY_FAILED_" + name)
    exact(array(cell.model.scorer[1].base.weight[:4]), old4["base_first4_weight"], "base_first4_weight")
    exact(array(cell.model.scorer[1].base.bias[:4]), old4["base_first4_bias"], "base_first4_bias")
    exact(array(cell.model.scorer[3].base.weight), old4["base_output_weight"], "base_output_weight")
    exact(array(cell.model.scorer[3].base.bias), old4["base_output_bias"], "base_output_bias")
    if (tuple(cell.model.act_head[0].weight.shape) != (256, 772)
            or tuple(cell.model.act_head[0].bias.shape) != (256,)
            or tuple(cell.model.act_head[2].base.weight.shape) != (2, 256)
            or tuple(cell.model.act_head[2].base.bias.shape) != (2,)):
        raise RuntimeError("ACT_LAYER_SHAPE_CHANGED")
    for name, value in complete_parent.items():
        exact(array(value), parent_act["parent_factor__" + name], "complete_parent_" + name)
    for name, value in (
            ("act_first_weight", cell.model.act_head[0].weight),
            ("act_first_bias", cell.model.act_head[0].bias),
            ("act_final_base_weight", cell.model.act_head[2].base.weight),
            ("act_final_base_bias", cell.model.act_head[2].base.bias)):
        exact(array(value), parent_act[name], name)
    source = load_safetensors(inputs["source"])
    if set(source) != set(complete_parent):
        raise RuntimeError("SOURCE_MASK_CHANGED")
    source_bytes = {name: array(value).tobytes() for name, value in source.items()}
    if any(value.dtype != torch.float32 or value.shape != complete_parent[name].shape
           for name, value in source.items()):
        raise RuntimeError("SOURCE_FACTOR_SHAPE_DTYPE")
    if torch.count_nonzero(source["model.act_head.2.B"]).item() != 2:
        raise RuntimeError("SOURCE_ACTION_FACTORS_CHANGED")
    captured_rows = []
    row_evidence = []
    event("verified_loaded", base_id=base_id, seconds=time.monotonic() - START)
    with torch.no_grad():
        for index, row in enumerate(selected):
            checkpoint_time()
            cell.restore_trainable(source)
            batch = encode_rows(tokenizer, [row], price_input_profile="LEGACY_RAW_CAUSAL_QUOTES_V1")
            if tuple(batch["input_ids"].shape) != (1, TOKENS[index]):
                raise RuntimeError("ORIGINAL_TOKEN_COUNT_CHANGED")
            if (tuple(batch["marker_pos"].shape) != (1, 7)
                    or tuple(batch["marker_mask"].shape) != (1, 7)
                    or not bool(batch["marker_mask"].all())):
                raise RuntimeError("ORIGINAL_MARKER_SHAPE_CHANGED")
            seen = {}
            def save(name, value):
                if name in seen:
                    raise RuntimeError("DUPLICATE_CAPTURE_" + name)
                seen[name] = value.detach().clone()
                return None
            def pre(name):
                def hook(_module, args):
                    save(name, args[0])
                    return None
                return hook
            def post(name):
                def hook(_module, _args, output):
                    save(name, output)
                    return None
                return hook
            hooks = [
                cell.model.scorer.register_forward_pre_hook(pre("features")),
                cell.model.scorer[0].register_forward_hook(post("post_ln_z")),
                cell.model.scorer[2].register_forward_hook(post("source_hidden")),
                cell.model.act_head[0].register_forward_pre_hook(pre("act_input")),
                cell.model.act_head[0].register_forward_hook(post("act_pre")),
                cell.model.act_head[1].register_forward_hook(post("act_hidden")),
                cell.model.act_head[2].register_forward_pre_hook(pre("act_final_input")),
                cell.model.act_head[2].register_forward_hook(post("act_logits"))]
            try:
                REPORT["attempted_model_forwards"] += 1
                event("forward_started", index=index, attempts=REPORT["attempted_model_forwards"])
                price_logits, act_logits = cell(**batch)
                REPORT["model_forward_count"] += 1
            finally:
                for hook in hooks:
                    hook.remove()
            if set(seen) != {"features", "post_ln_z", "source_hidden", "act_input",
                             "act_pre", "act_hidden", "act_final_input", "act_logits"}:
                raise RuntimeError("CAPTURE_TAP_SET")
            observed = {name: array(value).squeeze(0) for name, value in seen.items()}
            observed["source_logits"] = array(price_logits).squeeze(0)
            observed["source_probs"] = array(price_logits.softmax(-1)).squeeze(0)
            observed["marker_pos"] = array(batch["marker_pos"]).squeeze(0)
            exact(observed["features"], old_features[index], "old_features_row_" + str(index))
            exact(observed["source_hidden"][:, :4], old4["source_hidden_first4"][index],
                  "source_first4_hidden_" + str(index))
            exact(observed["source_hidden"][:, 4:], old4["parent_hidden"][index, :, 4:],
                  "unchanged_hidden764_" + str(index))
            exact(observed["source_probs"], old_source_probabilities[index],
                  "old_source_probs_" + str(index))
            for name in ("post_ln_z", "source_logits", "source_probs"):
                exact(observed[name], old4[name][index], "snapshot4_" + name + "_" + str(index))
            exact(observed["act_hidden"], observed["act_final_input"], "ACT_hidden_final_input")
            exact(observed["act_logits"], array(act_logits).squeeze(0), "ACT_return")
            if (observed["act_input"].shape != (772,) or observed["act_pre"].shape != (256,)
                    or observed["act_hidden"].shape != (256,) or observed["act_logits"].shape != (2,)):
                raise RuntimeError("ACT_CAPTURE_SHAPE")
            if not all(np.isfinite(value).all() for value in observed.values()):
                raise RuntimeError("CAPTURE_NONFINITE")
            observed["pooled_h"] = observed["act_input"][:768].copy()
            observed["price_confidence_features"] = observed["act_input"][768:].copy()
            exact(observed["pooled_h"], parent_act["pooled_h"][index], "parent_pooled_" + str(index))
            exact(observed["act_input"][771:], parent_act["act_input"][index, 771:],
                  "fixed_marker_count_" + str(index))
            if (sha(array(batch["input_ids"]).tobytes()) != parent_act_receipt["row_evidence"][index]["input_ids_sha256"]
                    or sha(array(batch["attention_mask"]).tobytes()) != parent_act_receipt["row_evidence"][index]["attention_mask_sha256"]):
                raise RuntimeError("PARENT_TOKEN_OR_MASK_BYTES_CHANGED")
            captured_rows.append(observed)
            row_evidence.append({
                "index": index, "tokens": TOKENS[index], "markers": 7,
                "input_ids_sha256": sha(array(batch["input_ids"]).tobytes()),
                "attention_mask_sha256": sha(array(batch["attention_mask"]).tobytes()),
                "exact_old_feature_parity": True, "exact_old_source_hidden_parity": True,
                "exact_old_source_probability_parity": True, "exact_snapshot4_source_parity": True,
                "exact_parent_pooled_parity": True, "exact_parent_token_mask_parity": True,
                "exact_unchanged_hidden764": True})
            event("row_accepted", index=index, exact_old_feature_parity=True)
    cell.assert_frozen()
    after_source = cell.trainable_state()
    if any(array(after_source[name]).tobytes() != value for name, value in source_bytes.items()):
        raise RuntimeError("SOURCE_FACTOR_CHANGED")
    if any(array(complete_parent[name]).tobytes() != value for name, value in parent_bytes.items()):
        raise RuntimeError("SAVED_PARENT_FACTOR_CHANGED")
    for relative, before in runtime_before.items():
        _, current = snapshot(runtime / relative, 2 * 1024**2, keep=False)
        if current != before:
            raise RuntimeError("RUNTIME_CHANGED_DURING_CAPTURE")
    for path, before in upstream_before.items():
        _, current = snapshot(path, 1024**2, keep=False)
        if current != before:
            raise RuntimeError("UPSTREAM_CHANGED_DURING_CAPTURE")
    for role, pin in bundle["inputs"].items():
        _, current = snapshot(pin["path"], pin["max_bytes"], keep=False)
        if current != observations[role]:
            raise RuntimeError("INPUT_CHANGED_DURING_CAPTURE")
    _, after_base = snapshot(base_dir / "model.safetensors", 1024**3, keep=False)
    if after_base["sha256"] != BASE_SHA:
        raise RuntimeError("BASE_CHANGED_DURING_CAPTURE")
    arrays = {name: np.stack([row[name] for row in captured_rows]) for name in captured_rows[0]}
    arrays.update(
        act_first_weight=array(cell.model.act_head[0].weight),
        act_first_bias=array(cell.model.act_head[0].bias),
        act_final_base_weight=array(cell.model.act_head[2].base.weight),
        act_final_base_bias=array(cell.model.act_head[2].base.bias),
        base_first4_weight=array(cell.model.scorer[1].base.weight[:4]),
        base_first4_bias=array(cell.model.scorer[1].base.bias[:4]),
        base_output_weight=array(cell.model.scorer[3].base.weight),
        base_output_bias=array(cell.model.scorer[3].base.bias))
    arrays.update({"parent_factor__" + name: array(value) for name, value in complete_parent.items()})
    arrays.update({"source_factor__" + name: array(value) for name, value in source.items()})
    if not all(np.isfinite(value).all() for value in arrays.values()):
        raise RuntimeError("OUTPUT_NONFINITE")
    buffer = io.BytesIO()
    np.savez_compressed(buffer, **arrays)
    payload = buffer.getvalue()
    write_new("source_act_snapshot_4.npz", payload)
    def statistics(value):
        z = np.asarray(value, dtype=np.float64)
        return {"min": float(z.min()), "max": float(z.max()),
                "l2": float(np.linalg.norm(z)), "max_abs": float(np.abs(z).max())}
    def scale_row(context, index, identity):
        V = arrays["act_first_weight"].astype(np.float64)
        v = arrays["act_first_bias"].astype(np.float64)
        pooled = context["pooled_h"][index].astype(np.float64)
        confidence = context["act_input"][index, 768:].astype(np.float64)
        p = V[:, :768] @ pooled
        q = V[:, 768:771] @ confidence[:3]
        k = V[:, 771] * confidence[3]
        pre = context["act_pre"][index].astype(np.float64)
        logits = context["act_logits"][index].astype(np.float64)
        return {"identity": identity, "state_index": index,
                "pooled_768": statistics(pooled), "ACT_pre": statistics(pre),
                "ACT_hidden": statistics(context["act_hidden"][index]),
                "ACT_hidden_first64": statistics(context["act_hidden"][index, :64]),
                "ACT_logits": [float(x) for x in logits],
                "ACT_raw_logit_margin": float(logits[0]-logits[1]),
                "ACT_raw_argmax": int(np.argmax(logits)),
                "first_affine_pooled_contribution": statistics(p),
                "first_affine_PRICE_confidence3_contribution": statistics(q),
                "first_affine_marker_count_contribution": statistics(k),
                "first_affine_bias": statistics(v),
                "pooled_over_confidence_l2_ratio": float(np.linalg.norm(p)/np.linalg.norm(q)),
                "F64_affine_vs_actual_pre_max_abs": float(np.abs(p+q+k+v-pre).max()),
                "float64_diagnostic_not_outward_or_quality": True}
    diagnostics = []
    for index in range(4):
        cf = arrays["act_input"][index, 768:771].astype(np.float64) - parent_act["act_input"][index, 768:771].astype(np.float64)
        pred = arrays["act_first_weight"][:, 768:771].astype(np.float64) @ cf
        actual = arrays["act_pre"][index].astype(np.float64) - parent_act["act_pre"][index].astype(np.float64)
        diagnostics.append({
            "state_index": index,
            "parent": scale_row(parent_act, index, "CONFIGURED_PARENT_52ADEC_ACT_B_ZERO"),
            "source": scale_row(arrays, index, "SOURCE94A_ALL6_ACT_B_NONZERO"),
            "PRICE_source_parent_probability_max_abs": float(np.abs(arrays["source_probs"][index].astype(np.float64)-parent_act["parent_probs"][index].astype(np.float64)).max()),
            "PRICE_source_parent_logit_max_abs": float(np.abs(arrays["source_logits"][index].astype(np.float64)-parent_act["parent_logits"][index].astype(np.float64)).max()),
            "confidence_three_change": statistics(cf),
            "ACT_pre_actual_change": statistics(actual),
            "ACT_pre_confidence_F64_prediction": statistics(pred),
            "ACT_pre_delta_F64_prediction_residual_max_abs": float(np.abs(actual-pred).max()),
            "ACT_hidden_change": statistics(arrays["act_hidden"][index].astype(np.float64)-parent_act["act_hidden"][index].astype(np.float64)),
            "ACT_logits_change": [float(x) for x in arrays["act_logits"][index].astype(np.float64)-parent_act["act_logits"][index].astype(np.float64)],
            "final_logit_change_has_both_hidden_and_ACT_weight_paths": True,
            "no_action_correctness_NDU_or_holdout_claim": True})
    REPORT["layer_scale_and_coupling_diagnostics_F64"] = diagnostics
    REPORT["additional_Torch_or_model_head_forward_calls"] = 0
    REPORT.update(
        accepted_capture=True, original_source_prefixes_verified=True,
        all_original_python_runtime_sources_verified=len(runtime_before),
        base_id=base_id, base_sha256=BASE_SHA, upstream_common_sha256=COMMON_SHA,
        torch_version=torch.__version__, numpy_version=np.__version__,
        torch_matmul_precision=torch.get_float32_matmul_precision(),
        torch_deterministic_algorithms=torch.are_deterministic_algorithms_enabled(),
        torch_cuda_initialized=torch.cuda.is_initialized(),
        source_files_unchanged=True, pretrained_frozen_tensors_unchanged=True,
        source_factors_unchanged=True, saved_parent_factors_unchanged=True,
        parent_ACT_B_zero=True, source_ACT_B_nonzero_count=2,
        parent_capture_arrays_exact=True, frozen_ACT_first_and_base_final_parameters_exact=True,
        scorer_GELU_approximate=cell.model.scorer[2].approximate,
        ACT_GELU_approximate=cell.model.act_head[1].approximate,
        input_sha256={role: value["sha256"] for role, value in observations.items()},
        row_evidence=row_evidence, snapshot_bytes=len(payload), snapshot_sha256=sha(payload),
        arrays={name: {"shape": list(value.shape), "dtype": str(value.dtype),
                       "raw_c_order_sha256": sha(value.tobytes(order="C"))}
                for name, value in arrays.items()},
        GPU_bitwise_equivalence_claim=False, family_wide_FP32_proof=False)

if __name__ == "__main__":
    exit_code = 0
    try:
        main()
    except BaseException as error:
        exit_code = 2
        REPORT.update(status="FAILED", error_type=type(error).__name__, error=str(error),
                      exception_traceback=traceback.format_exc())
    else:
        REPORT["status"] = "SUCCEEDED"
    finally:
        REPORT["elapsed_seconds"] = time.monotonic() - START
        REPORT["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        payload = (json.dumps(REPORT, indent=2, sort_keys=True) + "\n").encode()
        if OUT is not None:
            try:
                write_new("RESULT.json", payload)
            except BaseException as error:
                event("result_write_failed", error_type=type(error).__name__, error=str(error))
                exit_code = 2
        event("terminal", status=REPORT.get("status"), accepted=REPORT["accepted_capture"],
              attempted_forwards=REPORT["attempted_model_forwards"],
              forwards=REPORT["model_forward_count"], receipt_sha256=sha(payload),
              snapshot_sha256=REPORT.get("snapshot_sha256"),
              seconds=REPORT["elapsed_seconds"], peak_rss=REPORT["peak_rss_bytes"],
              error=REPORT.get("error"))
    sys.exit(exit_code)
