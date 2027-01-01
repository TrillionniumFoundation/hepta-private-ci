"""One frozen per-hidden routed full-head native validation; no construction."""
import argparse
import encodings.cp437
import io
import os
from pathlib import Path
import resource
import sys
import time
import zipfile

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE))
import gated_native_inputs as I


def lower(kind, soft, hard):
    a, b = resource.getrlimit(kind)
    cap = lambda old, new: new if old == resource.RLIM_INFINITY else min(old, new)
    hard = cap(b, hard)
    resource.setrlimit(kind, (min(cap(a, soft), hard), hard))
    return list(resource.getrlimit(kind))


def limits():
    out = {"CPU": lower(resource.RLIMIT_CPU, 450, 460),
           "AS": lower(resource.RLIMIT_AS, 8 << 30, 8 << 30),
           "FSIZE": lower(resource.RLIMIT_FSIZE, 32 << 20, 32 << 20),
           "CORE": lower(resource.RLIMIT_CORE, 0, 0),
           "NOFILE": lower(resource.RLIMIT_NOFILE, 128, 128)}
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))
    I.require(len(os.sched_getaffinity(0)) == 1 and os.nice(0) >= 15, "ACTUAL_AFFINITY_NICE")
    return {"rlimits": out, "affinity": sorted(os.sched_getaffinity(0)),
            "nice": os.nice(0), "AS_is_not_RSS_limit": True}


def install_guard(source, paths, out, result):
    cache = out / "empty_hf_cache"
    cache.mkdir(mode=0o700, exist_ok=False)
    os.environ.update(HF_HOME=str(cache), HF_HUB_CACHE=str(cache / "hub"), HF_HUB_OFFLINE="1",
                      TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", CUDA_VISIBLE_DEVICES="")
    for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS",
                 "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS", "RAYON_NUM_THREADS"):
        os.environ[name] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    inputs = set(paths.values())
    weights = {paths[k] for k in ("model", "gate_body", "patch_bundle")}
    counts = {"network_attempts": 0, "process_attempts": 0,
              "unexpected_weight_attempts": 0, "input_write_attempts": 0,
              "allowed_weight_read_open_events": 0}

    def audit(event, args):
        if event in ("socket.connect", "socket.connect_ex", "socket.getaddrinfo", "socket.bind"):
            counts["network_attempts"] += 1
            raise RuntimeError("OFFLINE_NETWORK_FORBIDDEN")
        if event in ("subprocess.Popen", "os.system", "os.posix_spawn", "os.posix_spawnp",
                     "os.fork", "os.forkpty") or event.startswith("os.exec"):
            counts["process_attempts"] += 1
            raise RuntimeError("OFFLINE_CHILD_PROCESS_FORBIDDEN")
        if event == "open" and args and isinstance(args[0], (str, bytes)):
            path = Path(os.fsdecode(args[0])).resolve()
            mode = args[1] if len(args) > 1 else None
            flags = args[2] if len(args) > 2 and type(args[2]) is int else 0
            writing = (isinstance(mode, str) and any(x in mode for x in ("w", "a", "+", "x"))) or \
                      bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            if writing and (path in inputs or path == source or source in path.parents):
                counts["input_write_attempts"] += 1
                raise RuntimeError("BOUND_INPUT_WRITE_FORBIDDEN")
            if path.suffix.lower() in (".safetensors", ".bin", ".pt", ".pth"):
                if path not in weights:
                    counts["unexpected_weight_attempts"] += 1
                    raise RuntimeError("UNEXPECTED_WEIGHT_PATH")
                if writing:
                    counts["input_write_attempts"] += 1
                    raise RuntimeError("BOUND_WEIGHT_WRITE_FORBIDDEN")
                counts["allowed_weight_read_open_events"] += 1
    sys.addaudithook(audit)
    result["offline_guard"] = {"installed": True, "counts": counts,
        "scope": "Python audit events and fixed reviewed code; not native-library or OS isolation"}
    return counts



def prepare_gold(np, raw, admitted, result):
    gold = {}
    for name in ("teacher_gold", "free_gold", "parent_a", "parent_b", "candidate_a", "candidate_b"):
        body, info = raw[name], admitted["captures"][name]
        count = 12 if name.endswith("_gold") else 32
        I.bump(result["setup_counts"], "prior_npz_layouts_attempted")
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            members = z.infolist()
            I.require(len(members) == 3 and {m.filename for m in members} ==
                      {"call_ids.npy", "hidden.npy", "logits.npy"} and
                      all(m.compress_type == zipfile.ZIP_STORED and not m.flag_bits & 1 and
                          not m.extra and m.file_size <= 6456106 for m in members),
                      "GOLD_NPZ_LAYOUT")
        I.bump(result["setup_counts"], "prior_npz_layouts_validated")
        I.bump(result["setup_counts"], "prior_npz_opens_attempted")
        arrays = {}
        with np.load(io.BytesIO(body), allow_pickle=False, max_header_size=256) as z:
            I.bump(result["setup_counts"], "prior_npz_opens_returned")
            I.require(set(z.files) == {"call_ids", "hidden", "logits"}, "GOLD_NPZ_ARRAY_ROSTER")
            for key, shape, dtype in (("call_ids", (count,), np.int64),
                                      ("hidden", (count, I.D), np.float32),
                                      ("logits", (count, I.V), np.float32)):
                I.bump(result["setup_counts"], "prior_npz_arrays_attempted")
                value = z[key]
                I.bump(result["setup_counts"], "prior_npz_arrays_returned")
                I.require(value.shape == shape and value.dtype == dtype and value.flags.c_contiguous,
                          "GOLD_ARRAY_FORMAT")
                I.require({"shape": list(value.shape), "dtype": str(value.dtype),
                           **I.identity(value.tobytes(order="C"))} ==
                          info["artifact"]["arrays"][key], "GOLD_ARRAY_IDENTITY")
                I.require(np.isfinite(value).all(), "GOLD_ARRAY_FINITE")
                I.bump(result["setup_counts"], "prior_npz_values_finite_checked", int(value.size))
                I.bump(result["setup_counts"], "prior_npz_arrays_validated")
                arrays[key] = value
        I.require(arrays["call_ids"].tolist() == [r["call_id"] for r in info["records"]],
                  "GOLD_CALL_ID_BINDING")
        for index, rec in enumerate(info["records"]):
            I.require(I.identity(arrays["hidden"][index].tobytes())["sha256"] == rec["hidden_sha256"] and
                      I.identity(arrays["logits"][index].tobytes())["sha256"] == rec["logits_sha256"],
                      "GOLD_ROW_EVENT_BINDING")
            I.bump(result["setup_counts"], "prior_rows_validated")
        I.bump(result["setup_counts"], "prior_npz_decodes_completed")
        gold[name] = arrays
    for suffix in ("a", "b"):
        I.require(gold["parent_" + suffix]["hidden"].tobytes() ==
                  gold["candidate_" + suffix]["hidden"].tobytes(),
                  "PRIOR_PARENT_CANDIDATE_HIDDEN_BYTES")
    result["prior_capture_identities"] = {
        name: {"file": I.identity(raw[name]), "arrays": info["artifact"]["arrays"],
               "row_count": len(info["records"])}
        for name, info in admitted["captures"].items()}
    return gold


def pair_measurement(np, kl_io, kl_metrics, full_metrics, parent, actual, result):
    outside_equal = kl_io.outside_bytes(parent) == kl_io.outside_bytes(actual)
    full_equal = parent.tobytes(order="C") == actual.tobytes(order="C")
    work = result["metric_work"]
    if outside_equal:
        I.bump(work, "exact_native_pairs_attempted")
        exact = kl_metrics.measured_retention(parent, actual)
        I.bump(work, "exact_native_pairs_returned")
        I.bump(work, "exact_native_pairs_validated")
    else:
        # Keep the observed negative; the three-coordinate bound is unavailable.
        I.bump(work, "outside_mismatch_pairs")
        exact = {"passed": False, "max_difference_at_most_1_over_5000": False,
                 "argmax_unchanged": int(np.argmax(parent)) == int(np.argmax(actual)),
                 "before_argmax": int(np.argmax(parent)), "after_argmax": int(np.argmax(actual)),
                 "max_abs_difference_exact": None, "parent_to_candidate_kl_upper_exact": None,
                 "reason": "full_unedited_coordinate_identity_failed",
                 "three_coordinate_bound_applied": False}
    approximate = full_metrics.measured_full_kl(parent, actual, work)
    return {**exact, "outside_bitwise_equal": outside_equal,
            "full_vocabulary_parent_bitwise_equal": full_equal,
            "full_vocabulary_KL": approximate}


def validate_gate(args, result):
    source, out = SOURCE, Path(args.out).resolve()
    I.require(out != source and source not in out.parents, "OUTPUT_MUST_BE_OUTSIDE_SOURCE")
    freeze = protocol = paths = manifest_pin = before_state = model = head = parent_head = evaluator = gate = None
    modules, root_modules, module_before, root_before = [], [], {}, {}
    try:
        result["stage"] = "source_and_all_prior_input_metadata"
        freeze = I.read_freeze(source, args.freeze_sha256, result["io"])
        result["source_before"] = I.verify_sources(source, freeze, result["io"])
        protocol, paths, raw, manifest_pin = I.load_inputs(
            source, Path(args.inputs).resolve(), args.inputs_sha256, freeze, result)
        I.require(all(p != out and out not in p.parents for p in paths.values()), "INPUT_OUTPUT_OVERLAP")
        admitted = I.admit_metadata(protocol, raw, freeze["files"])
        result["input_manifest_identity"] = manifest_pin
        result["gate_body_identity"] = protocol["inputs"]["gate_body"]
        result["candidate_rows_identity"] = protocol["patch_bundle"]
        result["historical_shared_patch_identity"] = protocol["historical_shared_patch"]
        result["prior_observed_outcomes"] = {
            "constant_candidate_native88_passed": admitted["old"]["scientific_gates_passed"],
            "constant_candidate_retention64_status": admitted["prior"]["status"],
            "constant_candidate_retention64_aggregate": admitted["prior"]["aggregate"],
            "scope": "immutable prior evidence, not a fresh run or fitted input"}
        result["input_role"] = {"teacher": "12 fixed target prefixes",
            "protection": "64 already exposed development prefixes, unchanged tokens",
            "free": "four actual argmax chains, cap three each",
            "fixed_complete_positions": admitted["positions_by_stage"], "fresh_holdout": False}
        install_guard(source, paths, out, result)
        result["stage"] = "official_import_and_identity"
        sys.path.insert(0, str(source / "reuse/science"))
        import greedy_io
        import greedy_loader_compat
        import kl_io
        import numpy as np
        import torch
        from safetensors.torch import load_file
        from transformers import GPTNeoXForCausalLM, GPTNeoXConfig, GPTNeoXTokenizerFast
        import kl_metrics
        import kl_native
        import retention64_inputs
        import retention64_metrics
        import frozen_cell_router
        modules = [(greedy_io, "greedy_io.py"), (greedy_loader_compat, "greedy_loader_compat.py"),
                   (kl_io, "kl_io.py"), (kl_metrics, "kl_metrics.py"), (kl_native, "kl_native.py"),
                   (retention64_inputs, "retention64_inputs.py"),
                   (retention64_metrics, "retention64_metrics.py")]
        root_modules = [(I, "gated_native_inputs.py"), (frozen_cell_router, "frozen_cell_router.py")]
        module_before = greedy_io.source_module_bindings(source / "reuse/science", modules)
        root_before = greedy_io.source_module_bindings(source, root_modules)
        for name, digest in module_before.items():
            I.require(freeze["files"]["reuse/science/" + name]["sha256"] == digest, "IMPORTED_SOURCE_PIN")
        for name, digest in root_before.items():
            I.require(freeze["files"][name]["sha256"] == digest, "IMPORTED_ROOT_SOURCE_PIN")
        result["module_before"], result["root_module_before"] = module_before, root_before
        result["software"] = greedy_io.software_identity(GPTNeoXForCausalLM, GPTNeoXTokenizerFast, GPTNeoXConfig)
        software = I.parse(I.read_bound(source / "reuse/data/SOFTWARE_LOCK.json",
                          freeze["files"]["reuse/data/SOFTWARE_LOCK.json"], result["io"]))
        I.require(I.encoded(result["software"]) == I.encoded(software) and
                  result["software"] == admitted["old"]["software"] and sys.byteorder == "little",
                  "EXACT_OFFICIAL_RUNTIME")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        I.require(torch.get_num_threads() == torch.get_num_interop_threads() == 1, "TORCH_THREADS")
        result["stage"] = "six_prior_captures_before_model"
        gold = prepare_gold(np, raw, admitted, result)
        for cell in range(12):
            prototype = raw["gate_body"][cell*544:cell*544+512]
            I.require(prototype == gold["teacher_gold"]["hidden"][cell].tobytes(order="C"),
                      "FACTOR_PROTOTYPE_TEACHER_ORDER")
            I.bump(result["setup_counts"], "factor_prototypes_bound")
        result["stage"] = "single_model_load"
        loads = result["load_counts"]
        loads["config_attempted"] += 1
        cfg = I.parse(I.read_bound(source / "reuse/config.json",
                                  freeze["files"]["reuse/config.json"], result["io"]))
        config = GPTNeoXConfig.from_dict(cfg)
        loads["config_completed"] += 1
        I.require(config.hidden_size == 128 and config.vocab_size == 50304 and
                  config.tie_word_embeddings is False, "OFFICIAL_CONFIG")
        config._attn_implementation = "eager"
        torch.manual_seed(0)
        loads["model_init_attempted"] += 1
        model = GPTNeoXForCausalLM(config)
        loads["model_init_completed"] += 1
        loads["model_to_f32_cpu_attempted"] += 1
        model = model.to(device="cpu", dtype=torch.float32)
        loads["model_to_f32_cpu_completed"] += 1
        loads["safetensors_load_attempted"] += 1
        checkpoint = load_file(str(paths["model"]), device="cpu")
        loads["safetensors_load_completed"] += 1
        head_key, schema_head = greedy_loader_compat.load_checkpoint_strict(
            model, checkpoint, torch.Tensor, greedy_loader_compat.POLICY, out, result, loads)
        del checkpoint
        model.eval()
        model.requires_grad_(False)
        head, embed = model.get_output_embeddings(), model.get_input_embeddings()
        I.require(head_key == "lm_head.weight" and head is schema_head and head is model.lm_head and
                  type(head) is torch.nn.Linear and "forward" not in head.__dict__ and head.bias is None and
                  tuple(head.weight.shape) == (I.V, I.D) and
                  head.weight.untyped_storage().data_ptr() != embed.weight.untyped_storage().data_ptr(),
                  "ACTUAL_ORIGINAL_FULL_UNTIED_LINEAR_HEAD")
        I.require(all(p.dtype == torch.float32 and p.device.type == "cpu" for p in model.parameters()) and
                  not any(m.training for m in model.modules()) and
                  not any(p.requires_grad for p in model.parameters()), "F32_CPU_EVAL")
        I.require(all(not m._forward_pre_hooks and not m._forward_hooks for m in model.modules()),
                  "NO_PREEXISTING_MODEL_HOOKS")
        module_runtime = sys.modules["torch.nn.modules.module"]
        I.require(not getattr(module_runtime, "_global_forward_pre_hooks") and
                  not getattr(module_runtime, "_global_forward_hooks"), "NO_GLOBAL_FORWARD_HOOKS")
        parent_head = head.weight.detach().cpu().contiguous().numpy().copy()

        def state(label):
            rec = {"label": label, "attempted": 1, "completed": 0}
            result["parameter_state_observations"].append(rec)
            value = kl_native.parameter_state(model)
            rec.update(completed=1, fields=len(value),
                       raw_memory_bytes_hashed=sum(v["bytes"] for v in value.values()))
            return value

        before_state = state("parent_before_gate_install")
        I.require(before_state == admitted["old"]["parent_parameter_state"] and
                  kl_io.array_record(parent_head) == before_state[head_key], "FULL_PARENT_76")
        result["parent_parameter_state"] = before_state
        result["stage"] = "install_fixed_router_and_readonly_capture"
        result["capture_constructor_attempted"] += 1
        evaluator = kl_native.NativeEvaluator(model, torch, np, out, 1136, result["io"])
        result["capture_constructor_returned"] += 1
        result["gate_constructor_attempted"] += 1
        gate = frozen_cell_router.ExclusiveCPUHeadGate(
            head, torch, np, raw["gate_body"], raw["patch_bundle"], result["router_setup"])
        result["gate_constructor_returned"] += 1
        result["gate_install_attempted"] += 1
        gate.install()
        result["gate_install_returned"] += 1
        I.require(set(head._forward_pre_hooks) == {evaluator.hook.id, gate.handle.id} and
                  not head._forward_hooks, "ONLY_CAPTURE_AND_ROUTER_HOOKS")
        result["native_graph_contract"] = {"official_model_calls_only": True,
            "one_full_body_invocation_per_evaluator_call": True, "head_shape": [I.V, I.D],
            "head_forward_class": "torch.nn.Linear", "head_forward_replaced": False,
            "capture_is_readonly": True, "route_uses_only_current_hidden_and_frozen_body": True,
            "row_ids": list(I.ROWS), "exclusive_serial_model_owner": True,
            "cache_disabled": True, "separate_three_row_matmul": False,
            "hardware_kernel_graph_introspection": False}
        result["stage_parameter_states"] = []
        parent_raw = parent_head.tobytes(order="C")
        result["expected_selected_head_hash_work"] = {
            "attempted": 0, "returned": 0, "bytes_submitted": 0, "scope": "byte hashing only"}

        def selected_state():
            if gate.current_route == 0:
                return before_state
            import hashlib
            work = result["expected_selected_head_hash_work"]
            work["attempted"] += 1
            digest = hashlib.sha256()
            cursor = 0
            patch = gate.raw_rows[gate.current_route]
            for index, row in enumerate(I.ROWS):
                offset = row * I.D * 4
                segment = parent_raw[cursor:offset]
                digest.update(segment)
                work["bytes_submitted"] += len(segment)
                segment = patch[index*512:(index+1)*512]
                digest.update(segment)
                work["bytes_submitted"] += len(segment)
                cursor = offset + 512
            segment = parent_raw[cursor:]
            digest.update(segment)
            work["bytes_submitted"] += len(segment)
            expected = dict(before_state)
            expected[head_key] = {**before_state[head_key], "sha256": digest.hexdigest()}
            work["returned"] += 1
            return expected

        def stage_state(label):
            observed = state(label)
            expected = selected_state()
            result["stage_parameter_states"].append(
                {"label": label, "last_route": gate.current_route,
                 "last_cell_index": None if gate.current_route == 0 else gate.current_route-1,
                 "selected_rows_sha256": I.identity(gate.raw_rows[gate.current_route])["sha256"],
                 "expected_head_identity": expected[head_key], "state": observed,
                 "matches_bound_selected_state": observed == expected})
            I.require(observed == expected, "STAGE_ONLY_BOUND_THREE_ROWS_CHANGED")

        def call(ids, stage, label, target=None):
            I.require(stage in I.STAGES and evaluator.attempted < 88 and
                      evaluator.positions + len(ids) <= 1136 and
                      evaluator.stage_counts[stage]["attempted"] < I.STAGES[stage],
                      "GATED_CALL_CAP")
            prior_count = evaluator.attempted
            I.require(len(gate.router.records) == len(gate.records) == prior_count,
                      "PRIOR_ONE_QUERY_PER_FORWARD")
            x = evaluator.call(ids, stage, label, target, None)
            I.require(len(gate.router.records) == len(gate.records) == prior_count + 1,
                      "ONE_CURRENT_HIDDEN_QUERY_PER_FORWARD")
            query, hook = gate.router.records[-1], gate.records[-1]
            I.require(query["returned"] is True and hook["returned"] is True and
                      hook["copy_attempted"] is True and hook["copy_returned"] is True and
                      query["query"] == hook["query"] == x["call_id"] and
                      query["hidden_sha256"] == hook["hidden_sha256"] == x["record"]["hidden_sha256"] and
                      hook["input_shape"] == [1, len(ids), I.D] and
                      hook["route"] == query["route"] in range(13) and
                       hook["cell_index"] == query["cell_index"] ==
                       (None if query["route"] == 0 else query["route"]-1),
                       "ACTUAL_ROUTING_CALL_LINK")
            x["route"], x["cell_index"] = query["route"], query["cell_index"]
            result["routing_call_links"].append({"call_id": x["call_id"], "stage": stage,
                "label": label, "query": query["query"], "route": query["route"],
                "cell_index": query["cell_index"], "selected_rows_sha256": hook["selected_rows_sha256"],
                "hidden_sha256": query["hidden_sha256"], "head_input_shape": hook["input_shape"],
                "head_input_stride": hook["input_stride"]})
            kl_native.append_event(out / "ROUTE_EVENTS.jsonl",
                {"call_id": x["call_id"], "query": query, "hook": hook}, result["io"])
            return x

        def compare_gold(x, name, index, available=True, full_required=False):
            rec = {"call_id": x["call_id"], "stage": x["record"]["stage"],
                   "label": x["record"]["label"], "actual_route": x["route"],
                   "actual_cell_index": x["cell_index"],
                   "reference_name": name if available else None,
                   "reference_row": index if available else None,
                   "reference_available_for_actual_prefix": bool(available),
                   "full_logits_required": bool(full_required),
                   "edited_rows_compared_as_gate": bool(full_required),
                   "expected_cell_index": index if available and not full_required else None,
                   "selected_cell_matches_reference": False,
                   "hidden_bitwise_equal": False, "full_logits_bitwise_equal": None,
                   "outside_bitwise_equal": False}
            if available:
                source_rec = admitted["captures"][name]["records"][index]
                I.require(source_rec["input_ids"] == x["record"]["input_ids"], "GOLD_ACTUAL_PREFIX_BINDING")
                h, logits = gold[name]["hidden"][index], gold[name]["logits"][index]
                rec.update(reference_call_id=source_rec["call_id"],
                    reference_hidden_sha256=source_rec["hidden_sha256"],
                    reference_logits_sha256=source_rec["logits_sha256"],
                    selected_cell_matches_reference=(x["route"] == 0 if full_required
                                                     else x["cell_index"] == index),
                    hidden_bitwise_equal=x["hidden"].tobytes() == h.tobytes(),
                    full_logits_bitwise_equal=(x["logits"].tobytes() == logits.tobytes()
                                               if full_required else None),
                    outside_bitwise_equal=kl_io.outside_bytes(x["logits"]) == kl_io.outside_bytes(logits))
            else:
                rec["reason"] = "no_saved_reference_for_actual_recursive_prefix"
            result["golden_comparisons"].append(rec)
            return rec

        result["stage"] = "gated_teacher12"
        for index, row in enumerate(admitted["teacher"]):
            x = call(row["input_ids"], "kl_teacher", row["label"], row["metrics"]["target"])
            comparison = compare_gold(x, "teacher_gold", index)
            result["teacher"].append({"id": row["label"], "call_id": x["call_id"],
                "route": x["route"], "cell_index": x["cell_index"], "expected_cell_index": index,
                "gold_comparison_index": len(result["golden_comparisons"]) - 1,
                **x["record"]["metrics"]})
        evaluator.flush("kl_teacher")
        stage_state("after_teacher12")
        for suffix, start, stage in (("a", 0, "kl_protect"), ("b", 32, "kl_new32")):
            result["stage"] = "gated_exposed64_" + suffix
            for index, row in enumerate(admitted["new64"][start:start + 32]):
                x = call(row["input_ids"], stage, row["id"])
                name = "parent_" + suffix
                compare_gold(x, name, index, full_required=True)
                parent = gold["parent_" + suffix]["logits"][index]
                result["exposed64_protection"].append({"id": row["id"], "index": start + index,
                    "call_id": x["call_id"], "route": x["route"], "cell_index": x["cell_index"],
                    "reference_parent_capture": "parent_" + suffix, "reference_parent_row": index,
                    **pair_measurement(np, kl_io, kl_metrics, retention64_metrics, parent, x["logits"], result)})
            evaluator.flush(stage)
            stage_state("after_exposed64_" + suffix)
        result["aggregate"] = retention64_metrics.aggregate(result["exposed64_protection"])
        result["stage"] = "gated_recursive_greedy"
        free_lookup = {tuple(row["input_ids"]): index for index, row in enumerate(admitted["free"])}
        for sequence in admitted["targets"]:
            def predict(ids, step, wanted):
                x = call(ids, "kl_free", sequence["id"] + "_step_" + str(step), wanted)
                index = free_lookup.get(tuple(ids))
                compare_gold(x, "free_gold", index, index is not None)
                return x
            decoded = kl_native.greedy_decode(predict, sequence["prompt_ids"], sequence["target_ids"], 0)
            result["free"].append({"id": sequence["id"], **decoded})
        evaluator.flush("kl_free")
        stage_state("after_actual_recursive_greedy")
        expected_calls = dict(I.STAGES)
        expected_calls["kl_free"] = sum(row["forward_calls"] for row in result["free"])
        for stage, number in expected_calls.items():
            I.require(all(evaluator.stage_counts[stage][key] == number for key in
                          ("attempted", "returned", "invocations", "validated")), "GATED_STAGE_COVERAGE")
        I.require(all(evaluator.stage_counts[s]["attempted"] == 0 for s in ("parent_new32", "v3_new32")),
                  "NO_REFERENCE_MODEL_FORWARD")
        I.require(len(result["golden_comparisons"]) == len(result["routing_call_links"]) ==
                  len(gate.router.records) == len(gate.records) == evaluator.attempted,
                  "COMPLETE_ROUTING_REFERENCE_LINKS")
        comparisons = result["golden_comparisons"]
        result["scientific_gates"] = {
            "teacher12_margin_at_least_one": all(row["margin_at_least_one"] for row in result["teacher"]),
            "teacher12_select_corresponding_cell": all(
                row["cell_index"] == index and row["route"] == index+1
                for index, row in enumerate(result["teacher"])),
            "exposed64_select_parent": all(row["route"] == 0 for row in result["exposed64_protection"]),
            "exposed64_retention_threshold_and_argmax": all(row["passed"] for row in result["exposed64_protection"]),
            "exposed64_full_vocab_parent_bitwise": all(
                row["full_vocabulary_parent_bitwise_equal"] for row in result["exposed64_protection"]),
            "four_recursive_sequences_including_eos_and_margin": all(
                row["exact_sequence_including_eos"] and row["stopped_on_eos"] and
                all(step["margin_at_least_one"] for step in row["steps"]) for row in result["free"]),
            "actual_hidden_and_unedited_logits_bitwise": all(
                row["reference_available_for_actual_prefix"] and row["selected_cell_matches_reference"] and
                row["hidden_bitwise_equal"] and row["outside_bitwise_equal"] and
                (not row["full_logits_required"] or row["full_logits_bitwise_equal"])
                for row in comparisons)}
        result["all_stages_completed"] = True
    finally:
        if gate is not None:
            if gate.installed and not gate.removed:
                result["gate_remove_attempted"] += 1
                try:
                    gate.remove()
                    result["gate_remove_returned"] += 1
                except BaseException as error:
                    result["cleanup_errors"].append({"stage": "gate_remove",
                        "type": type(error).__name__, "message": str(error)[:2048]})
            result["gate_work"] = {
                "queries_attempted": len(gate.router.records),
                "queries_returned": sum(r["returned"] for r in gate.router.records),
                "domain_word_inspections": sum(r["words_inspected"] for r in gate.router.records),
                "exact_integer_quantizations_returned": sum(len(r["quantized"]) for r in gate.router.records),
                "distance_coordinates": sum(r["distance_coordinates"] for r in gate.router.records),
                "complete_distances": sum(len(r["distances"]) for r in gate.router.records),
                "parent_routes": sum(r["route"] == 0 for r in gate.router.records),
                "candidate_routes": sum(r["route"] is not None and r["route"] > 0 for r in gate.router.records),
                "cell_routes": [sum(r["cell_index"] == i for r in gate.router.records) for i in range(12)],
                "invalid_domain_parent_routes": sum(r["reason"] == "invalid_domain_parent" for r in gate.router.records),
                "hook_attempts": len(gate.records),
                "hook_returns": sum(r["returned"] for r in gate.records),
                "row_copy_attempts": sum(r["copy_attempted"] for r in gate.records),
                "row_copy_returns": sum(r["copy_returned"] for r in gate.records),
                "logical_copy_bytes_returned": 1536 * sum(r["copy_returned"] for r in gate.records),
                "native_memory_traffic_measurement": False}
            try:
                result["gate_trace"] = I.write_bound(out / "GATE_TRACE.json",
                    {"schema": "pft.cell.disjoint-rank-one-native88.gate-trace.v1",
                     "body": protocol["inputs"]["gate_body"], "patch_bundle": protocol["patch_bundle"],
                      "setup": result["router_setup"], "geometry": protocol["geometry"],
                     "queries": gate.router.records, "hooks": gate.records,
                     "work": result["gate_work"], "installed": gate.installed, "removed": gate.removed},
                    result["io"], 524288)
            except BaseException as error:
                result["cleanup_errors"].append({"stage": "gate_trace",
                    "type": type(error).__name__, "message": str(error)[:2048]})
        if evaluator is not None:
            result["capture_close_attempted"] += 1
            try:
                evaluator.close()
                result["capture_close_returned"] += 1
            except BaseException as error:
                result["cleanup_errors"].append({"stage": "capture",
                    "type": type(error).__name__, "message": str(error)[:2048]})
            result["legacy_evaluator_counts"] = evaluator.counts()
            result["legacy_processed_token_positions_semantics"] = (
                "reserved before model invocation; forward_counts separates submitted/returned/validated")
            result["native_capture_cleanup_details"] = list(evaluator.cleanup_errors)
            records = evaluator.records
            result["forward_records"], result["stage_artifacts"] = records, evaluator.artifacts
            result["forward_counts"] = {"attempted": evaluator.attempted, "invoked": evaluator.invocations,
                "returned": evaluator.completed, "native_schema_validated": evaluator.validated,
                "reserved_input_positions": evaluator.positions,
                "invoked_input_positions": sum(r["input_length"] for r in records if r["invocation_attempted"]),
                "returned_input_positions": sum(r["input_length"] for r in records if r["returned"]),
                "validated_input_positions": sum(r["input_length"] for r in records if r["validated"]),
                "scope": "submitted lengths, not hardware operation or layer counters"}
        if head is not None and parent_head is not None:
            result["parent_restore_attempted"] += 1
            try:
                with torch.no_grad():
                    head.weight.copy_(torch.from_numpy(parent_head))
                result["parent_restore_completed"] += 1
                observation = {"label": "parent_after_restore", "attempted": 1, "completed": 0}
                result["parameter_state_observations"].append(observation)
                restored = kl_native.parameter_state(model)
                observation.update(completed=1, fields=len(restored),
                    raw_memory_bytes_hashed=sum(v["bytes"] for v in restored.values()))
                result["restored_parent_state"] = restored
                result["parent_restored_bitwise"] = before_state is not None and restored == before_state
                I.require(result["parent_restored_bitwise"], "FULL_PARENT_RESTORE")
            except BaseException as error:
                result["cleanup_errors"].append({"stage": "restore",
                    "type": type(error).__name__, "message": str(error)[:2048]})
        if freeze is not None:
            try:
                result["source_after"] = I.verify_sources(source, freeze, result["io"])
                I.require(result["source_after"] == result["source_before"], "SOURCE_AFTER")
                I.read_freeze(source, args.freeze_sha256, result["io"])
                if modules:
                    result["module_after"] = greedy_io.source_module_bindings(source / "reuse/science", modules)
                    result["root_module_after"] = greedy_io.source_module_bindings(source, root_modules)
                    I.require(result["module_after"] == module_before and
                              result["root_module_after"] == root_before, "MODULE_AFTER")
                    I.require(greedy_io.software_identity(GPTNeoXForCausalLM, GPTNeoXTokenizerFast, GPTNeoXConfig)
                              == result["software"], "SOFTWARE_AFTER")
            except BaseException as error:
                result["cleanup_errors"].append({"stage": "source_after",
                    "type": type(error).__name__, "message": str(error)[:2048]})
        if paths is not None:
            try:
                result["input_after"] = {name: I.identity(I.read_bound(paths[name], pin, result["io"]))
                                        for name, pin in protocol["inputs"].items()}
                I.require(result["input_after"] == result["input_before"], "INPUT_AFTER")
                I.read_bound(Path(args.inputs).resolve(), manifest_pin, result["io"], 65536)
            except BaseException as error:
                result["cleanup_errors"].append({"stage": "input_after",
                    "type": type(error).__name__, "message": str(error)[:2048]})


def main():
    parser = argparse.ArgumentParser()
    for name in ("inputs", "out", "freeze-sha256", "inputs-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    started, cpu = time.monotonic(), time.process_time()
    out = Path(args.out).resolve()
    metric_keys = ("pairs_attempted", "pairs_validated", "exp_batches_attempted", "exp_batches_returned",
        "exp_batches_validated", "exp_arguments_submitted", "exp_arguments_returned",
        "underflowed_exp_arguments", "normalization_sums_attempted", "normalization_sums_returned",
        "normalization_sums_validated", "scalar_logs_attempted", "scalar_logs_returned",
        "scalar_logs_validated", "KL_sum_batches_attempted", "KL_sum_batches_returned",
        "KL_sum_batches_validated", "exact_native_pairs_attempted", "exact_native_pairs_returned",
        "exact_native_pairs_validated", "outside_mismatch_pairs")
    result = {"schema": "pft.cell.disjoint-rank-one-native88.result.v1", "stage": "entry", "completed": False,
        "all_stages_completed": False, "scientific_gates_passed": False, "scientific_gates": {},
        "io": {}, "setup_counts": {}, "metric_work": {key: 0 for key in metric_keys},
        "cleanup_errors": [], "source_freeze_sha256": args.freeze_sha256,
        "load_counts": {key: 0 for key in ("config_attempted", "config_completed",
            "model_init_attempted", "model_init_completed", "model_to_f32_cpu_attempted",
            "model_to_f32_cpu_completed", "safetensors_load_attempted", "safetensors_load_completed",
            "strict_state_load_attempted", "strict_state_load_completed")},
        "gate_constructor_attempted": 0, "gate_constructor_returned": 0, "router_setup": {},
        "gate_install_attempted": 0, "gate_install_returned": 0,
        "gate_remove_attempted": 0, "gate_remove_returned": 0,
        "capture_constructor_attempted": 0, "capture_constructor_returned": 0,
        "capture_close_attempted": 0, "capture_close_returned": 0,
        "parent_restore_attempted": 0, "parent_restore_completed": 0, "parent_restored_bitwise": False,
        "teacher": [], "exposed64_protection": [], "free": [], "golden_comparisons": [],
        "routing_call_links": [], "parameter_state_observations": [], "forward_records": [],
        "forward_counts": {"attempted": 0, "invoked": 0, "returned": 0, "native_schema_validated": 0,
            "reserved_input_positions": 0, "invoked_input_positions": 0,
            "returned_input_positions": 0, "validated_input_positions": 0},
        "tokenizer_operations": 0, "candidate_constructions": 0, "candidate_weight_RNE": 0,
        "solver_calls": 0, "optimizer_or_backprop_calls": 0, "reference_model_forward_calls": 0,
        "baseline_model_forward_calls": 0, "radius_changes": 0, "HIA_calls": 0,
        "automatic_retry": False, "general_knowledge_or_fresh_holdout_claim": False,
        "scope": "one fixed field, one body/full-head graph per invocation; no reference forward",
        "io_cutoff": "serialized before this result's own write/fsync/stdout; outer wait4 covers child completion"}
    os.umask(0o077)
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    try:
        result["limits"] = limits()
        I.require(sys.platform.startswith("linux") and sys.flags.isolated == 1 and
                  sys.dont_write_bytecode, "RUNTIME_FLAGS")
        I.write_bound(out / "PROCESS_LIMITS.json", result["limits"], result["io"], 16384)
        validate_gate(args, result)
        I.require(result["all_stages_completed"] and not result["cleanup_errors"] and
                  result["parent_restored_bitwise"] and result["gate_remove_returned"] == 1 and
                  result["capture_close_returned"] == 1, "COMPLETE_AFTER_CLEANUP")
        guard = result["offline_guard"]["counts"]
        I.require(all(guard[key] == 0 for key in ("network_attempts", "process_attempts",
                  "unexpected_weight_attempts", "input_write_attempts")), "GUARD_REJECTIONS")
        result["scientific_gates_passed"] = all(result["scientific_gates"].values())
        result["completed"] = True
    except BaseException as error:
        import traceback
        message = str(error).encode("utf-8", "backslashreplace")
        stack = "".join(traceback.format_exception(error)).encode("utf-8", "backslashreplace")
        result["failure"] = {"type": type(error).__name__, "stage": result["stage"],
            "message_identity": I.identity(message), "traceback_identity": I.identity(stack)}
        detail = {**result["failure"], "message": message[:32768].decode("utf-8", "replace"),
                  "traceback": stack[:65536].decode("utf-8", "replace"),
                  "truncated": len(message) > 32768 or len(stack) > 65536}
        try:
            result["failure_record"] = I.write_bound(out / "EXCEPTION.private.json", detail, result["io"], 262144)
        except BaseException as problem:
            result["failure_record_error_type"] = type(problem).__name__
            sys.stderr.write(I.encoded(detail).decode())
    result["status"] = ("completed_passed" if result["completed"] and result["scientific_gates_passed"]
        else "completed_with_failed_scientific_gates" if result["completed"] else "execution_failed")
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result["cost_before_receipt"] = {"wall_seconds": time.monotonic() - started,
        "self_cpu_seconds": time.process_time() - cpu, "cpu_user_seconds": usage.ru_utime,
        "cpu_system_seconds": usage.ru_stime, "peak_rss_kib": usage.ru_maxrss,
        "scope": "inside whole outer wait4 child; excludes final serialization/stdout/exit"}
    try:
        pin = I.write_bound(out / "GATED_NATIVE_RESULTS.json", result, result["io"], 1048576)
        print(I.encoded({"status": result["status"], "completed": result["completed"],
            "scientific_gates_passed": result["scientific_gates_passed"],
            "forward_counts": result["forward_counts"], "result": pin}).decode(), flush=True)
    except BaseException as problem:
        sys.stderr.write(I.encoded({"result_write_failed": type(problem).__name__,
            "completed": False, "retention_incomplete": True,
            "scope": "partial files retained; no claim that the final in-memory record was preserved"}).decode())
        sys.stderr.flush()
        return 1
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
