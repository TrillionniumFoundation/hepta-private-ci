"""Orchestrate the fixed six original and thirty cached downstream CPU paths."""
import copy
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import resource
import socket
import struct
import sys
import time
import forward_reporting as reporting
from forward_support import (need, sha, canonical, parsed, file_sha, cgroup, write_json,
                             load_payload, source_module, source_class, derived_tails)


def run(args, tracker):
    start, cpu_start = time.perf_counter(), time.process_time()
    protocol_raw = args.protocol.read_bytes()
    need(sha(protocol_raw) == args.protocol_sha256, "PROTOCOL_SHA")
    protocol = parsed(protocol_raw)
    need(file_sha(Path(__file__)) == protocol["helper_source_sha256"]["forward_engine.py"], "FROZEN_EXECUTION_SOURCE_SHA")
    need(protocol["measurement_indices"] == [0, 15, 31], "EXACT_THREE_FIXED_ROWS")
    need(protocol["orders"] == [list(range(7)), [1, 2, 3, 4, 5, 6, 0]], "EXACT_TWO_FIXED_ORDERS")
    need(int(cgroup()["memory.max"]) == protocol["resources"]["memory_max_bytes"],
         "DECLARED_MEMORY_LIMIT")
    need(cgroup()["cpu.max"] == "100000 100000", "DECLARED_ONE_CPU_QUOTA")
    need(os.getpriority(os.PRIO_PROCESS, 0) >= 15, "DECLARED_NICE")
    meminfo = dict((line.split(":", 1)[0], line.split(":", 1)[1].strip())
                   for line in Path("/proc/meminfo").read_text().splitlines())
    host_available_before = int(meminfo["MemAvailable"].split()[0])*1024
    need(host_available_before >= protocol["resources"]["memory_max_bytes"], "OBSERVED_HOST_MEMORY_CAPACITY")
    for key, value in protocol["required_environment"].items():
        need(os.environ.get(key) == value, "DECLARED_ENV_"+key)
    affinity = os.sched_getaffinity(0)
    need(bool(affinity), "CPU_AFFINITY_AVAILABLE")
    os.sched_setaffinity(0, {min(affinity)})
    os.umask(0o077)
    args.output.mkdir(mode=0o700, exist_ok=False)
    tracker["output_created"] = True
    def progress(stage, **values):
        with (args.output/"PROGRESS.public.ndjson").open("ab") as stream:
            stream.write(canonical({"stage": stage, "elapsed_seconds": time.perf_counter()-start,
                                    "counts": tracker["counts"], **values})+b"\n")
    network_attempts = []
    def deny_network(*_args, **_kwargs):
        network_attempts.append("BLOCKED_PYTHON_NETWORK_ATTEMPT")
        raise RuntimeError("NETWORK_DISABLED_DURING_SCIENCE")
    socket.socket.connect = deny_network
    socket.socket.connect_ex = deny_network
    socket.create_connection = deny_network
    socket.getaddrinfo = deny_network
    lock_raw = args.lock.read_bytes()
    probe_raw = args.probe.read_bytes()
    prior_raw = args.prior_native_result.read_bytes()
    need(sha(lock_raw) == protocol["environment"]["lock_sha256"], "DEPENDENCY_LOCK_SHA")
    need(sha(probe_raw) == protocol["environment"]["probe_sha256"], "DEPENDENCY_PROBE_SHA")
    need(sha(prior_raw) == protocol["prior_native_result_sha256"], "PRIOR_NATIVE_RESULT_SHA")
    lock, probe, prior = parsed(lock_raw), parsed(probe_raw), parsed(prior_raw)
    need(probe["status"] == "PASS_CPU_DEPENDENCY_IMPORT_ONLY", "ACTUAL_DEPENDENCY_PROBE_REQUIRED")
    versions = {x["name"]: importlib.metadata.version(x["name"]) for x in lock["packages"]}
    need(all(versions[x["name"]] == x["version"] for x in lock["packages"]), "INSTALLED_PACKAGE_LOCK")
    need(sys.version.split()[0] == protocol["environment"]["python"], "PYTHON_VERSION")
    import numpy as np
    import torch
    from torch import nn
    from torch.nn import functional as F
    from safetensors.torch import load_file
    import transformers.models.modernbert.modeling_modernbert as modernbert
    need(torch.__version__ == "2.13.0+cpu" and torch.version.hip is None
         and torch.version.cuda is None and not torch.cuda.is_initialized(), "OFFICIAL_CPU_BUILD_ONLY")
    for name, expected in probe["module_source_sha256"].items():
        module = sys.modules.get(name)
        if module is None:
            module = __import__(name, fromlist=["*"])
        need(file_sha(Path(module.__file__)) == expected, "PINNED_IMPORTED_MODULE")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    need(torch.get_num_threads() == torch.get_num_interop_threads() == 1, "SINGLE_TORCH_THREADS")
    files, manifest = load_payload(args.payload, protocol)
    need(manifest["original_input_pins"] == protocol["original_input_pins"], "ORIGINAL_PIN_CONTRACT")
    pins = protocol["original_input_pins"]
    job = parsed(files["binding/ORIGINAL_JOB.json"])
    features = parsed(files["binding/FEATURES.json"])
    targets = parsed(files["binding/CPU_INPUTS.json"])
    candidate = parsed(files["binding/CHILD_CANDIDATE.json"])
    for name, key in (("binding/ORIGINAL_JOB.json", "original_job"),
                      ("binding/FEATURES.json", "features"),
                      ("binding/CPU_INPUTS.json", "cpu_inputs"),
                      ("binding/CHILD_CANDIDATE.json", "child_manifest"),
                      ("source/laya_common.py", "common_source"),
                      ("binding/TOKENIZER_REPLAY_RESULT.public.json", "tokenizer_replay_result")):
        need(sha(files[name]) == pins[key], "ORIGINAL_BINDING_MEMBER")
    for name, raw in files.items():
        if name.startswith("runtime/learn/laya_cell/"):
            need(sha(raw) == job["runtime_sha256"][name[len("runtime/"):]], "ORIGINAL_RUNTIME_PIN")
    common_raw = files["source/laya_common.py"]
    common = source_module("pinned_laya_common", common_raw)
    tokenizer_raw = files["runtime/learn/laya_cell/tokenizer.py"]
    need(sha(tokenizer_raw) == protocol["tokenizer_source_sha256"], "ORIGINAL_TOKENIZER_HELPER")
    tokenizer_module = source_module("pinned_laya_tokenizer", tokenizer_raw)
    model_raw = files["runtime/learn/laya_cell/model.py"]
    action_raw = files["runtime/learn/laya_cell/resident_model.py"]
    need(sha(model_raw) == protocol["row_lora_source_sha256"], "ORIGINAL_ROW_LORA_SOURCE")
    need(sha(action_raw) == pins["resident_model"], "ORIGINAL_MASKED_ACTION_SOURCE")
    namespace = {"torch": torch, "nn": nn, "F": F, "ContractError": ValueError}
    RowLoRA, row_ast_sha = source_class(model_raw, "RowLoRALinear", namespace)
    ActionLoRA, action_ast_sha = source_class(action_raw, "MaskedActionLinear", namespace)
    need(row_ast_sha == protocol["row_lora_AST_sha256"], "ORIGINAL_ROW_LORA_AST")
    cached_tail, act_input_only, tail_ast_sha = derived_tails(common_raw, common)
    base_manifest_raw = (args.base/"base-manifest.json").read_bytes()
    need(base_manifest_raw == files["base_small/base-manifest.json"], "COMPLETE_BASE_MANIFEST_IDENTITY")
    need(sha(base_manifest_raw) == pins["base_manifest"], "BASE_MANIFEST_SHA")
    base_manifest = parsed(base_manifest_raw)
    base_stats = {}
    for name, item in base_manifest["files"].items():
        path = args.base/name
        need(path.is_file() and not path.is_symlink() and path.stat().st_size == item["size"],
             "BASE_REGULAR_FILE_SIZE")
        need(file_sha(path) == item["sha256"], "BASE_FULL_FILE_SHA")
        st = path.stat()
        base_stats[name] = (st.st_ino, st.st_size, st.st_mtime_ns)
    cfg = parsed((args.base/"rl_agent_config.json").read_bytes())
    ecfg = parsed((args.base/"encoder/config.json").read_bytes())
    need(cfg.get("option_layout", "sequential") == "sequential" and cfg["head_layers"] == 2,
         "ORIGINAL_SEQUENTIAL_TWO_LAYER_HEAD")
    need(ecfg["model_type"] == "modernbert" and ecfg["hidden_size"] == 768 and not ecfg.get("auto_map"),
         "ORIGINAL_REVIEWED_ENCODER")
    tokenizer = tokenizer_module.load_local_tokenizer(args.base/"tokenizer")
    need(type(tokenizer).__name__ == "TokenizersBackend" and tokenizer.is_fast, "ORIGINAL_TOKENIZER_CLASS")
    sample_doc = parsed(files["inputs/samples.json"])
    samples = sample_doc["samples"]
    need([s["measurement_index"] for s in samples] == [0, 15, 31], "PAYLOAD_THREE_ROWS")
    need(sample_doc["profile"] == "LEGACY_RAW_CAUSAL_QUOTES_V1", "RAW_INPUT_PROFILE")
    prepared, token_records = [], []
    for sample in samples:
        index = sample["measurement_index"]
        row, q, state = sample["original_training_row"], sample["question"], sample["model_state_RAW"]
        need(sha(canonical(state)) == sample["price_input_id"], "RAW_STATE_CANONICAL_ID")
        need(common.serialize_state(state) == sample["original_serialized_state_text"], "RAW_STATE_TEXT_ORDER")
        need(sha(common.serialize_state(state).encode()) == sample["serialized_state_utf8_sha256"],
             "RAW_STATE_TEXT_SHA")
        need(row["question"] == q and row["target_class"] == sample["target_class"]
             and row["horizon_sec"] == 300, "SAME_ORIGINAL_ROW_QUESTION_TARGET")
        target = targets["targets"][index]
        capture = features["rows"][index]
        receipt = candidate["final_price_raw_forward_receipts"][index]
        need(sample["training_row_id"] == target["training_row_id"] == capture["training_row_id"]
             == receipt["training_row_id"], "SAME_ROW_BINDING")
        need(sample["price_input_id"] == target["price_input_id"] == capture["price_input_id"]
             == receipt["price_input_id"], "SAME_PRICE_BINDING")
        need(sample["target_class"] == target["target_class"] == receipt["target_class"],
             "SAME_TARGET_BINDING")
        need(list(q["crit"]) == [str(i) for i in range(7)] and q["t"] == "choice", "ORIGINAL_SEVEN_CLASS_ORDER")
        for order_index, order in enumerate(protocol["orders"]):
            qq = copy.deepcopy(q)
            qq["crit"] = {str(i): q["crit"][str(i)] for i in order}
            need(qq["ins"] == q["ins"] and qq["t"] == q["t"], "UNCHANGED_QUESTION_CONTEXT")
            ids, markers, stats, truncation = common.build_sequence(
                tokenizer, state, qq, max_len=1024, head_max_len=256,
                return_stats=True, return_truncation_stats=True)
            need(len(markers) == 7 and markers == sorted(set(markers))
                 and all(ids[p] == tokenizer.mask_token_id for p in markers), "SEVEN_CORRECT_MARKERS")
            need(len(ids) <= 1024 and stats["options"] == stats["options_distinct"] == 7
                 and stats["tokens_per_option"] is None
                 and not truncation["truncated"] and truncation["state_tokens_dropped"] == 0,
                 "NO_INPUT_OPTION_OR_STATE_TRUNCATION")
            expected_options = [str(i)+": "+common.render_criterion(q["crit"][str(i)]) for i in order]
            need(common.render_options(qq) == expected_options, "EXACT_RENDERED_SEMANTIC_OPTION_ORDER")
            head, head_markers, head_stats = common.build_head(tokenizer, qq, head_max_len=256)
            full_options = [common.encode_text(tokenizer, " "+text.replace(tokenizer.mask_token, " "),
                                               add_special_tokens=False)["input_ids"]
                            for text in expected_options]
            spans = [head[pos+1:(head_markers[k+1] if k+1 < 7 else len(head)-1)]
                     for k, pos in enumerate(head_markers)]
            need(head_markers == markers and head_stats == stats and ids[:len(head)] == head
                 and spans == full_options, "COMPLETE_OPTION_SPANS_IN_DECLARED_CYCLIC_ORDER")
            full_instruction = common.encode_text(tokenizer, qq["t"]+" question: "+str(qq["ins"]).replace(
                tokenizer.mask_token, " "), add_special_tokens=False)["input_ids"]
            full_state = common.encode_text(tokenizer, common.serialize_state(state).replace(
                tokenizer.mask_token, " "), add_special_tokens=False)["input_ids"]
            need(head[1:head_markers[0]-1] == full_instruction and ids[len(head):-1] == full_state
                 and ids[-1] == tokenizer.sep_token_id, "UNCHANGED_COMPLETE_INSTRUCTION_AND_STATE_TOKENS")
            ids_sha = sha(canonical(ids))
            if order_index == 1:
                need(ids_sha != protocol["original_token_replay"][str(index)]["input_ids_sha256"],
                     "CYCLIC_COUNTERFACTUAL_CHANGES_ACTUAL_INPUT_IDS")
            if order_index == 0:
                expected = protocol["original_token_replay"][str(index)]
                need(len(ids) == expected["sequence_length"] and sha(canonical(ids)) == expected["input_ids_sha256"],
                     "ORIGINAL_CURRENT_TOKEN_REPLAY_IDENTITY")
                need(markers == expected["marker_positions"], "ORIGINAL_CURRENT_MARKER_IDENTITY")
            item = {"ids": ids, "markers": markers, "qtype": common.QTYPES[qq["t"]],
                    "label": order.index(sample["target_class"])}
            collated = common.collate_items([[item]], tokenizer.pad_token_id)
            batch = {k: collated[k] for k in ("input_ids", "attention_mask", "marker_pos", "marker_mask", "qtype")}
            need(list(batch["input_ids"].shape) == [1, len(ids)]
                 and bool(batch["attention_mask"].all()) and bool(batch["marker_mask"].all()),
                 "ORIGINAL_SINGLE_ROW_COLLATION")
            prepared.append((sample, order_index, order, batch))
            token_records.append({"measurement_index": index, "order_index": order_index,
                                  "sequence_length": len(ids), "marker_positions": markers,
                                  "input_ids_canonical_sha256": sha(canonical(ids)),
                                  "marker_canonical_sha256": sha(canonical(markers)),
                                  "complete_option_spans_in_declared_order": True,
                                  "full_option_token_lengths_in_slot_order": [len(v) for v in full_options],
                                  "original_instruction_and_state_tokens_preserved": True,
                                  "actual_ids_differ_from_original": order_index == 1,
                                  "truncation": truncation, "options": stats})
    need(len(prepared) == 6, "EXACT_SIX_PREPARED_INPUTS")
    progress("all_six_inputs_verified_before_model_construction")
    model = common.build_model(cfg, encoder_dir=str(args.base/"encoder"), pretrained=False)
    state_dict = load_file(str(args.base/"model.safetensors"), device="cpu")
    need(any(k.startswith("encoder.") for k in state_dict) and any(k.startswith("scorer.") for k in state_dict),
         "COMPLETE_PRETRAINED_MODEL")
    model.load_state_dict(state_dict, strict=True)
    del state_dict
    model = model.float().cpu().eval().requires_grad_(False)
    need(all(p.device.type == "cpu" and p.dtype == torch.float32 for p in model.parameters()),
         "ALL_FULL_MODEL_PARAMETERS_CPU_FP32")
    need(not torch.cuda.is_initialized(), "NO_GPU_INITIALIZATION")
    need(model.encoder.config._attn_implementation == "sdpa", "ORIGINAL_SDPA_IMPLEMENTATION")
    need(type(model.encoder) is modernbert.ModernBertModel, "PINNED_MODERNBERT_IMPLEMENTATION")
    base1, base3, base_action = model.scorer[1], model.scorer[3], model.act_head[2]
    row1 = RowLoRA(base1, [0, 1, 2, 3], 2, 20261007)
    row3 = RowLoRA(base3, [0], 1, 20261008)
    action = ActionLoRA(base_action)
    model.scorer[1], model.scorer[3] = row1, row3
    expected_shapes = {"model.scorer.1.A": [2, 768], "model.scorer.1.B": [4, 2],
                       "model.scorer.3.A": [1, 768], "model.scorer.3.B": [1, 1],
                       "model.act_head.2.A": [1, 64], "model.act_head.2.B": [2, 1]}
    def factors(raw, is_parent=False):
        n = struct.unpack("<Q", raw[:8])[0]
        need(0 < n <= 65536 and 8+n <= len(raw), "ADAPTER_HEADER_SIZE")
        header = parsed(raw[8:8+n])
        records = {k: v for k, v in header.items() if k != "__metadata__"}
        expected = {k: v for k, v in expected_shapes.items() if not (is_parent and "act_head" in k)}
        need({k: v["shape"] for k, v in records.items()} == expected, "EXACT_ADAPTER_SUPPORT")
        out, ranges = {}, {}
        for key, spec in records.items():
            need(spec["dtype"] == "F32", "ADAPTER_FP32")
            lo, hi = [8+n+i for i in spec["data_offsets"]]
            need(8+n <= lo < hi <= len(raw) and hi-lo == 4*math.prod(spec["shape"]), "ADAPTER_RANGE")
            value = torch.frombuffer(bytearray(raw[lo:hi]), dtype=torch.float32).clone().reshape(spec["shape"])
            need(bool(torch.isfinite(value).all()), "FINITE_ADAPTER")
            out[key], ranges[key] = value, (lo, hi)
        return out, ranges
    configurations = protocol["configurations"]
    need([c["id"] for c in configurations[:2]] == ["child", "parent"] and len(configurations) == 6,
         "EXACT_SIX_CONFIGURATION_ORDER")
    fac, adapter_bytes = {}, {}
    for config in configurations:
        raw = files["adapters/"+config["filename"]]
        need(sha(raw) == config["sha256"], "CONFIGURATION_ADAPTER_SHA")
        adapter_bytes[config["id"]] = raw
        fac[config["id"]], _ = factors(raw, config["id"] == "parent")
    _, child_ranges = factors(adapter_bytes["child"])
    a3lo, a3hi = child_ranges["model.scorer.3.A"]
    for config in configurations[2:]:
        raw = adapter_bytes[config["id"]]
        child = adapter_bytes["child"]
        need(len(raw) == len(child) and raw[:a3lo] == child[:a3lo] and raw[a3hi:] == child[a3hi:],
             "FROZEN_EDIT_ONLY_ORIGINAL_A3_BYTES")
        old = [r for r in prior["candidate_records"] if r["id"] == config["id"]]
        need(len(old) == 1 and old[0]["candidate_sha256"] == config["sha256"]
             and old[0]["status"] == "PASS_ISOLATED_CPU_CACHE_VALIDATION"
             and all(old[0]["gates"].values()), "PRIOR_ORIGINAL_PARENT_BUDGET_VALIDATION")
    need(prior["candidate_passes"] == 4 and prior["candidate_failures"] == 0
         and prior["original_GPU_bit_identity_claimed"] is False, "PRIOR_SCOPE_BOUND")
    def set_config(config_id):
        f = fac[config_id]
        with torch.no_grad():
            for layer, name in ((row1, "model.scorer.1"), (row3, "model.scorer.3")):
                layer.A.copy_(f[name+".A"])
                layer.B.copy_(f[name+".B"])
            if config_id == "parent":
                model.act_head[2] = base_action
            else:
                action.A.copy_(f["model.act_head.2.A"])
                action.B.copy_(f["model.act_head.2.B"])
                model.act_head[2] = action
        model.eval().requires_grad_(False)
    def tensor_hash(tensor):
        t = tensor.detach().cpu().contiguous()
        digest = hashlib.sha256(canonical({"shape": list(t.shape), "dtype": str(t.dtype)}))
        digest.update(memoryview(t.numpy()).cast("B"))
        return digest.hexdigest()
    fixed_modules = {"encoder": model.encoder, "type_emb": model.type_emb, "head": model.head,
                     "scorer.0": model.scorer[0], "scorer.1.base": base1, "scorer.3.base": base3,
                     "act_head.0": model.act_head[0], "act_head.2.base": base_action}
    def fixed_hash():
        hashes = {}
        for name, module in fixed_modules.items():
            if module is not None:
                for key, tensor in module.state_dict().items():
                    hashes[name+"."+key] = tensor_hash(tensor)
        hashes["temperature"] = tensor_hash(model.temperature)
        return sha(canonical(hashes)), len(hashes)
    fixed_before, fixed_count = fixed_hash()
    def effective():
        return {"scorer.1": row1.full_effective_weight().detach().clone(),
                "scorer.3": row3.full_effective_weight().detach().clone(),
                "act_head.2": (base_action.weight if model.act_head[2] is base_action
                               else action.full_effective_weight()).detach().clone()}
    set_config("parent")
    reference = effective()
    current_norms = {}
    for config in configurations:
        set_config(config["id"])
        current = effective()
        numerator, denominator, layers = 0.0, 0.0, {}
        for name in reference:
            n = float((current[name].double()-reference[name].double()).square().sum())
            d = float(reference[name].double().square().sum())
            need(d > 0 and math.isfinite(n+d), "FINITE_PARENT_NORM")
            layers[name] = {"relative_l2": math.sqrt(n/d), "delta_squared": n, "parent_squared": d}
            numerator += n
            denominator += d
        relative = math.sqrt(numerator/denominator)
        passed = relative <= 0.0025 and all(x["relative_l2"] <= 0.005 for x in layers.values())
        current_norms[config["id"]] = {"layers": layers, "global_relative_l2": relative,
                                      "within_original_numeric_limits": passed,
                                      "reference": "same new CPU environment materialized original parent"}
        need(passed, "CURRENT_CPU_PARENT_WEIGHT_BUDGET_REJECTED")
    set_config("child")
    need(fixed_hash()[0] == fixed_before, "SHARED_UPSTREAM_AND_BASE_UNCHANGED_BEFORE_FORWARD")
    progress("strict_full_base_loaded_and_six_adapters_bound")
    capture = {}
    def count(name):
        tracker["counts"][name] += 1
        need(tracker["counts"][name] <= protocol["forward_caps"][name], "FORWARD_CAP_"+name)
    def before_encoder(_module, _inputs):
        count("encoder")
    def before_full(_module, _inputs):
        count("original_full_child")
    def before_scorer(_module, inputs):
        count("PRICE")
        capture["m"] = inputs[0].detach().clone()
    def after_ln(_module, _inputs, output):
        capture["h1"] = output.detach().clone()
    def before_last_scorer(_module, inputs):
        capture["h3"] = inputs[0].detach().clone()
    def before_act(_module, inputs):
        count("ACT")
        capture["act_input"] = inputs[0].detach().clone()
    hooks = [model.encoder.register_forward_pre_hook(before_encoder),
             model.register_forward_pre_hook(before_full),
             model.scorer.register_forward_pre_hook(before_scorer),
             model.scorer[0].register_forward_hook(after_ln),
             model.scorer[3].register_forward_pre_hook(before_last_scorer),
             model.act_head.register_forward_pre_hook(before_act)]
    caches = {x["measurement_index"]: x for x in parsed(files["inputs/selected_cache_bindings.json"])}
    private_tensors, records = {}, []
    def historical(index, role):
        spec = caches[index]["tensors"][role]
        raw = files[spec["bundle_path"]]
        need(sha(raw) == spec["sha256"], "HISTORICAL_CACHE_SHA")
        dtype = torch.bool if spec["dtype"] == "torch.bool" else torch.float32
        need(spec["dtype"] in ("torch.bool", "torch.float32"), "HISTORICAL_CACHE_DTYPE")
        return torch.frombuffer(bytearray(raw), dtype=dtype).clone().reshape(spec["shape"])
    def maxdiff(a, b):
        return float((a.double()-b.double()).abs().max())
    def save_private(name, tensor):
        private_tensors[name] = tensor.detach().cpu().contiguous().numpy().copy()
    try:
        with torch.inference_mode():
            for sample, order_index, order, batch in prepared:
                set_config("child")
                capture.clear()
                need(not torch.is_grad_enabled() and not model.training, "EVAL_NO_GRAD_FULL_PATH")
                logits, act_logits = model(**batch)
                need(set(capture) == {"m", "h1", "h3", "act_input"}, "ALL_NATIVE_CAPTURE_POINTS")
                native_capture = {k: v.clone() for k, v in capture.items()}
                m, pooled = native_capture["m"], native_capture["act_input"][:, :768].clone()
                need(list(m.shape) == list(native_capture["h1"].shape) == [1, 7, 768]
                     and list(pooled.shape) == [1, 768], "EXACT_NATIVE_REUSE_BOUNDARY")
                synthetic_h = pooled.unsqueeze(1)
                rebuilt_act_input = act_input_only(model, logits, synthetic_h, batch["marker_mask"])
                need(torch.equal(rebuilt_act_input, native_capture["act_input"]),
                     "ACT_PREFIX_MATCHES_UNMODIFIED_NATIVE_FORWARD_BITS")
                child_logits, child_act_logits = logits.clone(), act_logits.clone()
                child_result = reporting.evaluate(sample, order_index, order, configurations[0], logits, act_logits, native_capture,
                                                  torch, F, tensor_hash, historical, save_private, maxdiff)
                child_result["original_ACT_prefix_bitwise_matches_hook"] = True
                records.append(child_result)
                for config in configurations[1:]:
                    set_config(config["id"])
                    capture.clear()
                    need(not torch.is_grad_enabled() and not model.training, "EVAL_NO_GRAD_CACHED_PATH")
                    tracker["counts"]["cached_downstream"] += 1
                    need(tracker["counts"]["cached_downstream"] <= 30, "CACHED_DOWNSTREAM_CAP")
                    logits, act_logits = cached_tail(model, m, synthetic_h, batch["marker_mask"])
                    need(torch.equal(capture["m"], m) and torch.equal(capture["h1"], native_capture["h1"])
                         and torch.equal(capture["act_input"][:, :768], pooled),
                         "EXACT_SAME_THIS_FORWARD_UPSTREAM_BOUNDARY")
                    if config["id"] != "parent":
                        need(torch.equal(capture["h3"], native_capture["h3"]), "FROZEN_CHILD_H3_FOR_A3_ONLY_EDIT")
                    record = reporting.evaluate(sample, order_index, order, config, logits, act_logits, capture,
                                                torch, F, tensor_hash, historical, save_private, maxdiff)
                    record["same_fresh_upstream_reuse_verified"] = True
                    delta_centered = (logits.double()-logits.double().mean(-1, keepdim=True)
                                      - child_logits.double()+child_logits.double().mean(-1, keepdim=True))
                    fresh_drift = float(delta_centered.abs().max())
                    record["fresh_centered_PRICE_logit_delta_vs_child"] = fresh_drift
                    if config.get("protection") == "protected":
                        in_original_domain = (order_index == 0 and sample["measurement_index"]
                                              in prior["protected_historical_row_indices"])
                        record["fresh_protection_subset_diagnostic"] = {
                            "selected_original_anchor_and_order": in_original_domain,
                            "original_engineering_tolerance": 2e-6,
                            "within_tolerance": fresh_drift <= 2e-6,
                            "all_original_protected_rows_requalified": False,
                            "scope": "New CPU/current-input representation; no extension of original captured-h3 protection domain"}
                    if config["id"] != "parent":
                        record["same_ACT_weights_as_child_stale_cache_comparison"] = {
                            "fresh_scalar_bits_changed": not torch.equal(capture["act_input"][:, -4:], native_capture["act_input"][:, -4:]),
                            "fresh_scalar_max_abs_delta": maxdiff(capture["act_input"][:, -4:], native_capture["act_input"][:, -4:]),
                            "fresh_ACT_logit_bits_changed": not torch.equal(act_logits, child_act_logits),
                            "fresh_ACT_logit_max_abs_delta": maxdiff(act_logits, child_act_logits),
                            "stale_child_ACT_logits": child_act_logits.tolist()[0],
                            "additional_ACT_forwards_for_this_comparison": 0}
                    records.append(record)
                progress("completed_fixed_input", measurement_index=sample["measurement_index"], order_index=order_index)
    finally:
        for hook in hooks:
            hook.remove()
        set_config("child")
    restored = all(torch.equal(layer.A, fac["child"][name+".A"]) and torch.equal(layer.B, fac["child"][name+".B"])
                   for layer, name in ((row1, "model.scorer.1"), (row3, "model.scorer.3"), (action, "model.act_head.2")))
    need(restored and model.act_head[2] is action, "ORIGINAL_CHILD_IN_MEMORY_FACTOR_RESTORATION")
    fixed_after, _ = fixed_hash()
    need(fixed_before == fixed_after, "ALL_FROZEN_WEIGHTS_AND_SHARED_UPSTREAM_UNCHANGED")
    need(tracker["counts"] == protocol["expected_completed_counts"], "EXACT_COMPLETE_FORWARD_COUNTS")
    need(len(records) == 36 and not network_attempts and not torch.cuda.is_initialized(), "COMPLETE_OFFLINE_CPU_MATRIX")
    for name, item in base_manifest["files"].items():
        path = args.base/name
        st = path.stat()
        need((st.st_ino, st.st_size, st.st_mtime_ns) == base_stats[name] and file_sha(path) == item["sha256"],
             "ALL_BASE_FILES_UNCHANGED_AFTER_SCIENCE")
    need(file_sha(args.payload) == protocol["private_payload"]["archive_sha256"], "PRIVATE_ARCHIVE_UNCHANGED")
    with (args.output/"PRIVATE_FRESH_TENSORS.npz").open("xb") as stream:
        np.savez_compressed(stream, **private_tensors)
    private_path = args.output/"PRIVATE_FRESH_TENSORS.npz"
    need(private_path.stat().st_size <= protocol["maximum_private_output_bytes"], "PRIVATE_FRESH_OUTPUT_BOUND")
    aggregate, order_diagnostics = reporting.summaries(records, configurations, samples)
    mem = cgroup()
    events = dict(line.split() for line in mem["memory.events"].splitlines())
    memory_pass = (int(mem["memory.max"]) == protocol["resources"]["memory_max_bytes"]
                   and int(mem["memory.peak"]) <= protocol["resources"]["memory_max_bytes"]
                   and int(events["oom"]) == int(events["oom_kill"]) == 0)
    need(memory_pass, "FINAL_SCIENTIFIC_RESOURCE_GATE")
    result = {"schema": "hepta.laya.fixed-three-full-CPU-forward.v2", "status": "PASS_FIXED_SCIENTIFIC_MATRIX",
              "source_sha256": protocol["source_sha256"], "protocol_sha256": sha(protocol_raw),
              "helper_source_sha256": protocol["helper_source_sha256"],
              "private_archive_sha256": protocol["private_payload"]["archive_sha256"],
              "private_manifest_sha256": protocol["private_payload"]["manifest_sha256"],
              "base_manifest_sha256": pins["base_manifest"], "base_model_sha256": base_manifest["files"]["model.safetensors"]["sha256"],
              "dependency_lock_sha256": sha(lock_raw), "dependency_probe_sha256": sha(probe_raw),
              "prior_native_result_sha256": sha(prior_raw), "package_versions": versions,
              "python": sys.version, "torch": str(torch.__version__), "CPU_independent_environment": True,
              "original_GPU_bit_identity_claimed": False, "historical_GPU_token_bytes_available": False,
              "all_rows_historical_TRAIN_and_selection_exposed": True,
              "common_source_sha256": pins["common_source"], "RowLoRALinear_AST_sha256": row_ast_sha,
              "MaskedActionLinear_AST_sha256": action_ast_sha, "derived_original_forward_tail_AST_sha256": tail_ast_sha,
              "forward_counts": tracker["counts"], "tokenization_records": token_records,
              "current_CPU_parent_norms": current_norms, "fixed_parameter_fingerprint_before": fixed_before,
              "fixed_parameter_fingerprint_after": fixed_after, "fixed_state_tensor_count": fixed_count,
              "original_child_factors_restored": restored, "records": records, "aggregate": aggregate,
              "two_order_diagnostics": order_diagnostics,
              "ACT_meanings": ["ACT", "ESCALATE"], "ACT_is_trade_permission": False,
              "ACT_input": "Original slot-order detached-softmax scalars and same-forward post-type_emb/post-head pooled",
              "reuse_boundary": "scorer input before shared LayerNorm; same current forward pooled; no historical h1 or pooled reuse",
              "historical_comparisons_are_diagnostics_not_admission_or_bit_identity": True,
              "native_ACT_prefix_checks_have_no_extra_PRICE_or_ACT_module_calls": True,
              "private_fresh_output": {"filename": private_path.name, "bytes": private_path.stat().st_size,
                                       "sha256": file_sha(private_path), "array_count": len(private_tensors)},
              "network_guard_scope": "Python connect/DNS guard plus HF offline flags; not a kernel network-isolation proof",
              "blocked_python_network_attempts": len(network_attempts), "GPU_calls": 0,
              "new_fitting_steps": 0, "new_candidates_created": 0, "new_observations": 0,
              "production_writes": 0, "NDU_or_financial_return_evaluated": False,
              "holdout_generalization_or_training_superiority_claimed": False,
              "cgroup": mem, "memory_gate_passed": memory_pass, "cpu_affinity_count": len(os.sched_getaffinity(0)),
              "host_MemAvailable_bytes_before": host_available_before,
              "nice": os.getpriority(os.PRIO_PROCESS, 0), "torch_threads": torch.get_num_threads(),
              "torch_interop_threads": torch.get_num_interop_threads(),
              "process_peak_RSS_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
              "wall_seconds": time.perf_counter()-start, "CPU_seconds": time.process_time()-cpu_start}
    write_json(args.output/"RESULT.public.json", result)
    print(json.dumps({"status": result["status"], "forward_counts": tracker["counts"],
                      "result_sha256": file_sha(args.output/"RESULT.public.json"),
                      "private_fresh_output": result["private_fresh_output"],
                      "wall_seconds": result["wall_seconds"], "cgroup": mem}, sort_keys=True))

