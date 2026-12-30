"""Read the original small pinned PRICE captures and already exported ACT data."""
import io
from pathlib import Path
import zipfile


def load(args, protocol, c, k):
    checked, hashes = [], {}

    def read(path, digest, cap, key):
        raw = c.read_bound(path, digest, cap)
        checked.append((Path(path), digest, cap))
        hashes[key] = digest
        return raw

    evidence = {}
    for name, digest in protocol["prior_evidence"].items():
        raw = read(args.evidence/name, digest, 262144, "prior_"+name)
        evidence[name] = c.parsed(raw) if name.endswith(".json") else raw
    prior = evidence["WEIGHTED_V2_RESULT.public.json"]
    old_protocol = evidence["WEIGHTED_V2_PROTOCOL.public.json"]
    c.need(prior["status"] == "PASS_READ_ONLY_WEIGHTED_BOUND_EVALUATION"
           and prior["pinned_inputs_unchanged"] and prior["memory_gate_passed"]
           and prior["all_row_identity_checks_passed"], "PRIOR_WEIGHTED_V2_COMPLETION")
    c.need(prior["selected_rows"] == list(range(768)), "PRIOR_FULL_SUPPORT")
    original_hashes = prior["input_sha256"]
    c.need(original_hashes["executed_source"] == protocol["prior_evidence"]["weighted_full_layer_v2.py"]
           and original_hashes["protocol"] == protocol["prior_evidence"]["WEIGHTED_V2_PROTOCOL.public.json"],
           "PRIOR_EXECUTED_SOURCE_AND_PROTOCOL")
    for name, digest in protocol["original_input_pins"].items():
        c.need(original_hashes[name] == digest, "ORIGINAL_V2_INPUT_MAP_"+name)
    layer = old_protocol["original_per_layer_relative_limit"].as_integer_ratio()
    glob = old_protocol["original_global_relative_limit"].as_integer_ratio()
    c.need(list(layer) == protocol["layer_budget_binary64_rational"]
           and list(glob) == protocol["global_budget_binary64_rational"], "UNCHANGED_BINARY64_BUDGET_VALUES")
    audit = evidence["BINDING_AUDIT.public.json"]
    c.need(audit["status"] == "PASS_BINDING_ONLY" and len(audit["checks"]) == 458
           and all(row["passed"] is True for row in audit["checks"]), "PRIOR_458_BINDING_CHECKS")
    cap = args.learning_root/"wsp-feature-capture-20261205-30796-v1/capture-v1"
    worker = cap/"worker"
    job = c.parsed(read(cap/"ORIGINAL_JOB.json", original_hashes["original_job"], 131072, "original_job"))
    features = c.parsed(read(worker/"FEATURES.json", original_hashes["features"], 262144, "features"))
    targets = c.parsed(read(args.learning_root/"wsp-readout-head-20261205-30796-v1/inputs/CPU_INPUTS.json",
                            original_hashes["cpu_inputs"], 262144, "cpu_inputs"))
    child_path = Path(job["output_directory"])/"adapter.safetensors"
    child = read(child_path, original_hashes["child_adapter"], 65536, "child_adapter")
    parent = read(args.learning_root/"laya-candidates/resume-real-v3/adapter.safetensors",
                  original_hashes["parent_adapter"], 65536, "parent_adapter")
    manifest = c.parsed(read(child_path.with_name("candidate.json"), original_hashes["child_manifest"],
                             131072, "child_manifest"))
    c.need(manifest["adapter_sha256"] == original_hashes["child_adapter"], "CHILD_MANIFEST_IDENTITY")
    c.need(targets["captured_features"]["sha256"] == original_hashes["features"], "TARGET_FEATURE_IDENTITY")
    for audit_key, original_key in (("child_adapter", "child_adapter"), ("child_manifest", "child_manifest"),
                                    ("feature_manifest", "features"), ("cpu_inputs", "cpu_inputs"),
                                    ("original_job", "original_job")):
        c.need(audit["hashes"][audit_key] == original_hashes[original_key], "AUDIT_CURRENT_INPUT_IDENTITY")
    c.need(list(job["profile"]["per_layer_relative_limit"].as_integer_ratio()) == list(layer)
           and list(job["profile"]["global_relative_limit"].as_integer_ratio()) == list(glob), "ORIGINAL_JOB_BUDGET")
    c.need(job["profile"]["action_targets"]["act_head.2"] ==
           {"rows": [0, 1], "cols": list(range(64)), "rank": 1}, "ORIGINAL_ACT_SUPPORT")
    adapter_tensors = {}
    for role, raw in (("parent", parent), ("child", child)):
        stream = io.BytesIO(raw)
        table, start, _ = c.tensor_table(stream, len(raw))
        c.need(set(table) == set(protocol["adapter_keys"][role]), "EXACT_ADAPTER_INVENTORY")
        if role == "child":
            for name in ("model.act_head.2.A", "model.act_head.2.B"):
                adapter_tensors[name] = c.tensor_bytes(stream, start, table[name])
    packet = read(args.act_packet, protocol["act_packet_sha256"], 1048576, "existing_ACT_packet")
    c.need(len(packet) == protocol["act_packet_bytes"], "EXISTING_ACT_PACKET_SIZE")
    with zipfile.ZipFile(io.BytesIO(packet)) as archive:
        infos = archive.infolist()
        c.need(len(infos) <= 20 and len({x.filename for x in infos}) == len(infos)
               and sum(x.file_size for x in infos) <= 1048576, "ACT_PACKET_BOUNDED_INVENTORY")
        for item in infos:
            c.need(not item.is_dir() and not item.flag_bits & 1 and item.file_size <= 524288,
                   "ACT_PACKET_MEMBER_LIMIT")
        mraw = archive.read("PRIVATE_MANIFEST.json")
        c.need(c.sha(mraw) == protocol["act_packet_manifest_sha256"], "ACT_PACKET_MANIFEST_PIN")
        packet_manifest = c.parsed(mraw)
        c.need(packet_manifest["parent_ACT_adapter_absent"] is True
               and packet_manifest["child_ACT_scale"] == "exactly one; no extra scale"
               and packet_manifest["child_ACT_columns"] == [0, 64], "FIXED_ACT_SCALE_AND_SUPPORT")
        for member, digest in protocol["ACT_packet_source_pins"].items():
            raw = archive.read(member)
            c.need(len(raw) <= 131072 and c.sha(raw) == digest
                   and packet_manifest["files"][member]["sha256"] == digest,
                   "ACT_ORIGINAL_SOURCE_PIN")
        c.need(job["runtime_sha256"]["learn/laya_cell/resident_model.py"] ==
               protocol["ACT_packet_source_pins"]["source/resident_model.py"]
               and job["runtime_sha256"]["learn/laya_cell/model.py"] ==
               protocol["ACT_packet_source_pins"]["source/budget_model.py"], "ORIGINAL_JOB_ACT_SOURCE_BINDING")
        act = {}
        for name, spec in protocol["ACT_tensor_pins"].items():
            c.need(packet_manifest["tensors"][name] == spec, "ACT_TENSOR_METADATA_PIN")
            raw = archive.read(spec["member"])
            c.need(len(raw) == spec["bytes"] and c.sha(raw) == spec["sha256"], "ACT_TENSOR_BYTES_PIN")
            if name in adapter_tensors:
                c.need(raw == adapter_tensors[name], "ORIGINAL_CHILD_ACT_FACTOR_BYTES")
            act[name] = k.decode(raw, spec["dtype"])
            hashes["ACT_tensor_"+name] = spec["sha256"]
    c.need(hashes["ACT_tensor_act_head.2.weight"] == original_hashes["base_ACT_tensor"],
           "SAME_FIXED_ACT_BASE_AS_V2")

    def captured(entry, shape):
        name = Path(entry["path"]).name
        c.need(entry["shape"] == shape and entry["dtype"] == "torch.float32"
               and entry["bytes"] == 4*c.math.prod(shape), "CAPTURE_SHAPE_DTYPE_SIZE")
        digest = original_hashes["capture_"+name]
        c.need(digest == entry["sha256"], "ORIGINAL_CAPTURE_MAP_IDENTITY")
        raw = read(worker/name, digest, 4194304, "capture_"+name)
        c.need(len(raw) == entry["bytes"], "CAPTURE_EXACT_BYTE_COUNT")
        return k.decode(raw, "F32")

    weights = {}
    for role in ("parent", "child"):
        spec = features[role+"_scorer_tensors"]
        weights[role] = (captured(spec["scorer.1.effective_f32"], [768, 768]),
                         captured(spec["scorer.3.effective_f32"], [1, 768]))
    pspec, cspec = features["parent_scorer_tensors"], features["child_scorer_tensors"]
    c.need(pspec["1.base.bias"]["sha256"] == cspec["1.base.bias"]["sha256"], "SHARED_FIXED_W1_BIAS")
    bias = captured(pspec["1.base.bias"], [768])
    c.need(len(features["rows"]) == len(targets["targets"]) == 32, "ORIGINAL_32_ROWS")
    rows, pair_records = [], []
    for index, (row, target) in enumerate(zip(features["rows"], targets["targets"])):
        c.need(row["training_row_id"] == target["training_row_id"]
               and row["price_input_id"] == target["price_input_id"], "ORIGINAL_ROW_ORDER")
        x = captured(row["scorer_1_input_after_frozen_layernorm"], [1, 7, 768])
        logits = captured(row["child_logits"], [1, 7])
        y = target["target_class"]
        c.need(type(y) is int and 0 <= y < 7, "ORIGINAL_CLASS_INDEX")
        j = max(range(7), key=lambda column: logits[column])
        if j != y:
            rows.append({"index": index, "j": j, "y": y,
                         "xj": x[j*768:(j+1)*768], "xy": x[y*768:(y+1)*768]})
            pair_records.append([index, j, y])
    prior_indices = [row["row_index"] for row in prior["per_wrong_row"]]
    c.need([row["index"] for row in rows] == prior_indices == protocol["fixed_wrong_row_indices"],
           "UNCHANGED_31_WRONG_PAIRS_FROM_CAPTURED_ARGMAX")
    c.need(len(rows) == 31, "EXACT_31_FIXED_PAIRS")
    return {"weights": weights, "bias": bias, "rows": rows, "act": act,
            "layer": k.Fraction(*layer), "global": k.Fraction(*glob),
            "hashes": hashes, "checked": checked, "pair_records": pair_records,
            "pair_identity_sha256": c.sha(c.canonical(pair_records)), "prior": prior}


def unchanged(inputs, c):
    for path, digest, cap in inputs["checked"]:
        c.read_bound(path, digest, cap)
    return True
