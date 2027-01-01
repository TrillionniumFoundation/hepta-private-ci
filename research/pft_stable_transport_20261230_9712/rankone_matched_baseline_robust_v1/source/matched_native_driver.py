"""New same-process matched176 experiment. Source-only until Root admission."""
import argparse
import encodings.cp437
import os
from pathlib import Path
import resource
import sys
import time

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE))
import gated_native_inputs as I
from shared_native_setup import limits, install_guard, prepare_gold


def validate(args, result):
    source, out = SOURCE, Path(args.out).resolve()
    I.require(out != source and source not in out.parents, "OUTPUT_OUTSIDE_SOURCE")
    freeze = protocol = paths = manifest_pin = before_state = model = head = parent_head = evaluator = gate = None
    modules, roots, module_before, root_before = [], [], {}, {}
    construction_progress, construction_written = {}, False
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
        result["historical_rankone_patch_identity"] = protocol["inputs"]["patch_bundle"]
        result["historical_shared_patch_identity"] = protocol["historical_shared_patch"]
        result["input_role"] = {"teacher": "12 fixed teacher prefixes, current parent anchors",
            "protection": "64 exposed development prefixes, no construction access",
            "free": "four candidate-driven actual argmax chains, at most three steps",
            "maximum_calls": 176, "maximum_positions": 2272, "fresh_holdout": False}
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
        import retention64_inputs
        import retention64_metrics
        import frozen_cell_router
        import matched_native
        import matched_exact_metrics
        import robust_rankone
        import exact_binary32_rne
        import shared_native_setup
        modules = [(greedy_io, "greedy_io.py"), (greedy_loader_compat, "greedy_loader_compat.py"),
                   (kl_io, "kl_io.py"), (kl_metrics, "kl_metrics.py"),
                   (retention64_inputs, "retention64_inputs.py"),
                   (retention64_metrics, "retention64_metrics.py")]
        roots = [(I, "gated_native_inputs.py"), (frozen_cell_router, "frozen_cell_router.py"),
                 (matched_native, "matched_native.py"), (matched_exact_metrics, "matched_exact_metrics.py"),
                 (robust_rankone, "robust_rankone.py"), (exact_binary32_rne, "exact_binary32_rne.py"),
                 (shared_native_setup, "shared_native_setup.py")]
        module_before = greedy_io.source_module_bindings(source / "reuse/science", modules)
        root_before = greedy_io.source_module_bindings(source, roots)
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
        result["stage"] = "prior_captures_before_model"
        gold = prepare_gold(np, raw, admitted, result)
        for cell in range(12):
            I.require(raw["gate_body"][cell*544:cell*544+512] ==
                      gold["teacher_gold"]["hidden"][cell].tobytes(order="C"),
                      "FROZEN_GEOMETRY_OLD_ANCHOR_BINDING")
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
                  "ACTUAL_FULL_UNTIED_LINEAR_HEAD")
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
            value = matched_native.parameter_state(model)
            rec.update(completed=1, fields=len(value),
                       raw_memory_bytes_hashed=sum(v["bytes"] for v in value.values()))
            return value

        before_state = state("parent_before_anchor_capture")
        I.require(before_state == admitted["old"]["parent_parameter_state"] and
                  kl_io.array_record(parent_head) == before_state[head_key], "FULL_PARENT_76")
        result["parent_parameter_state"] = before_state
        result["capture_constructor_attempted"] += 1
        evaluator = matched_native.NativeEvaluator(model, torch, np, out, 2272, result["io"])
        result["capture_constructor_returned"] += 1
        result["stage"] = "current_parent_teacher12"
        parent_teachers = []
        for row in admitted["teacher"]:
            result["baseline_model_forward_calls"] += 1
            x = evaluator.call(row["input_ids"], "parent_kl_teacher", row["label"], None, None)
            parent_teachers.append(x)
        evaluator.flush("parent_kl_teacher")
        I.require(state("parent_after_anchor_capture") == before_state, "PARENT_ANCHOR_STATE_UNCHANGED")
        result["stage"] = "one_same_device_robust_construction"
        parent_rows = parent_head[list(I.ROWS)].tobytes(order="C")
        I.require(I.identity(parent_rows) == protocol["parent_rows"], "EXACT_PARENT_THREE_ROWS")
        result["candidate_constructions"] += 1
        patches, construction = robust_rankone.construct(parent_rows,
            [{"hidden": x["hidden"].tobytes(order="C"),
              "logits": x["logits"].tobytes(order="C"), "call_id": x["call_id"]}
             for x in parent_teachers],
            [row["metrics"]["target"] for row in admitted["teacher"]], result["construction_work"],
            construction_progress)
        result["candidate_weight_RNE"] = result["construction_work"]["rne_returned"]
        result["candidate_rows_identity"] = I.identity(patches)
        result["construction_record"] = I.write_bound(out / "ROBUST_CONSTRUCTION.json",
            construction, result["io"], 4 << 20)
        construction_written = True
        I.require(evaluator.attempted == 12 and
                  sum(evaluator.stage_counts[s]["attempted"] for s in I.CANDIDATE_STAGES) == 0,
                  "CANDIDATE_FROZEN_BEFORE_FIRST_CANDIDATE")
        result["candidate_frozen_before_first_candidate_forward"] = True
        result["stage"] = "install_current_hidden_router"
        result["gate_constructor_attempted"] += 1
        gate = frozen_cell_router.ExclusiveCPUHeadGate(
            head, torch, np, raw["gate_body"], patches, result["router_setup"], result["candidate_rows_identity"])
        result["gate_constructor_returned"] += 1
        result["gate_install_attempted"] += 1
        gate.install()
        result["gate_install_returned"] += 1
        I.require(set(head._forward_pre_hooks) == {evaluator.hook.id, gate.handle.id} and
                  not head._forward_hooks, "ONLY_CAPTURE_AND_ROUTER_HOOKS")
        result["native_graph_contract"] = {"one_full_body_per_model_call": True,
            "head_shape": [I.V, I.D], "head_forward_class": "torch.nn.Linear",
            "head_forward_replaced": False, "capture_is_readonly": True,
            "candidate_route_uses_only_actual_hidden": True, "explicit_parent_counterfactual_role": True,
            "cache_disabled": True, "exclusive_serial_model_owner": True,
            "separate_three_row_matmul": False, "hardware_kernel_graph_introspection": False}
        parent_raw = parent_head.tobytes(order="C")
        result["expected_selected_head_hash_work"] = {"attempted": 0, "returned": 0, "bytes_submitted": 0}

        def selected_state():
            if gate.current_route == 0:
                return before_state
            import hashlib
            work = result["expected_selected_head_hash_work"]
            work["attempted"] += 1
            digest, cursor = hashlib.sha256(), 0
            patch = gate.raw_rows[gate.current_route]
            for index, row in enumerate(I.ROWS):
                offset = row * I.D * 4
                for segment in (parent_raw[cursor:offset], patch[index*512:(index+1)*512]):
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
            observed, expected = state(label), selected_state()
            result["stage_parameter_states"].append({"label": label, "state": observed,
                "last_route": gate.current_route, "expected_head_identity": expected[head_key],
                "matches_bound_selected_state": observed == expected})
            I.require(observed == expected, "STAGE_ONLY_BOUND_ROWS_CHANGED")

        def single(ids, stage, label, target, role):
            I.require(stage in I.STAGES and evaluator.attempted < 176 and
                      evaluator.positions + len(ids) <= 2272 and
                      evaluator.stage_counts[stage]["attempted"] < I.STAGES[stage], "MATCHED_CALL_CAP")
            prior_hooks, prior_queries = len(gate.records), len(gate.router.records)
            gate.arm(role)
            if role == "parent":
                result["baseline_model_forward_calls"] += 1
            x = evaluator.call(ids, stage, label, target, None)
            I.require(gate.armed_role is None and len(gate.records) == prior_hooks + 1,
                      "ONE_ARMED_HOOK_PER_FORWARD")
            hook = gate.records[-1]
            expected_queries = prior_queries + int(role == "candidate")
            I.require(len(gate.router.records) == expected_queries and hook["returned"] is True and
                      hook["role"] == role and hook["copy_attempted"] and hook["copy_returned"] and
                      hook["hidden_sha256"] == x["record"]["hidden_sha256"] and
                      hook["input_shape"] == [1, len(ids), I.D], "REAL_HOOK_FORWARD_LINK")
            query = gate.router.records[-1] if role == "candidate" else None
            if query is not None:
                I.require(query["returned"] is True and hook["query"] == query["query"] and
                          hook["hidden_sha256"] == query["hidden_sha256"] and
                          hook["route"] == query["route"] and hook["cell_index"] == query["cell_index"],
                          "REAL_QUERY_FORWARD_LINK")
            else:
                I.require(hook["query"] is None and hook["route"] == 0 and hook["cell_index"] is None,
                          "PARENT_ROLE_HAS_NO_FIELD_QUERY")
            x["route"], x["cell_index"] = hook["route"], hook["cell_index"]
            result["routing_call_links"].append({"call_id": x["call_id"], "stage": stage,
                "role": role, "query": hook["query"], "route": hook["route"],
                "cell_index": hook["cell_index"], "selected_rows_sha256": hook["selected_rows_sha256"],
                "hidden_sha256": hook["hidden_sha256"], "head_input_shape": hook["input_shape"]})
            matched_native.append_event(out / "ROUTE_EVENTS.jsonl",
                {"call_id": x["call_id"], "query": query, "hook": hook}, result["io"])
            return x

        def paired(ids, stage, label, target=None, parent=None):
            if parent is None:
                parent = single(ids, "parent_" + stage, label, None, "parent")
            I.require(parent["record"]["input_ids"] == ids, "MATCHED_EXACT_INPUT_PREFIX")
            x = single(ids, stage, label, target, "candidate")
            pair = matched_exact_metrics.matched_pair(parent, x, result["exact_metric_work"])
            pair.update(stage=stage, label=label, route=x["route"], cell_index=x["cell_index"])
            # For target-only patches, all non-target coordinates must also agree.
            selected_target = (None if x["route"] == 0 else
                               admitted["teacher"][x["cell_index"]]["metrics"]["target"])
            a, b = parent["logits"].tobytes(), x["logits"].tobytes()
            if selected_target is None:
                other_equal = a == b
            else:
                offset = 4 * selected_target
                other_equal = a[:offset] == b[:offset] and a[offset+4:] == b[offset+4:]
            pair["selected_patch_target"] = selected_target
            pair["all_unmodified_competitor_logits_bitwise"] = other_equal
            result["matched_pairs"].append(pair)
            x["matched_parent"], x["matched_pair"] = parent, pair
            return x

        def historical(x, name, index):
            available = index is not None
            rec = {"call_id": x["call_id"], "reference_name": name if available else None,
                   "reference_row": index, "reference_available_for_actual_prefix": available,
                   "actual_route": x["route"], "actual_cell_index": x["cell_index"],
                   "historical_bitwise_gate": False}
            if available:
                source_rec = admitted["captures"][name]["records"][index]
                I.require(source_rec["input_ids"] == x["record"]["input_ids"], "HISTORY_PREFIX_BINDING")
                rec.update(matched_exact_metrics.historical_drift(
                    gold[name]["hidden"][index], gold[name]["logits"][index], x,
                    result["exact_metric_work"], full_parent=name.startswith("parent_")))
            else:
                rec["reason"] = "no_historical_capture_for_actual_recursive_prefix"
            result["historical_comparisons"].append(rec)

        result["stage"] = "matched_teacher12"
        for index, row in enumerate(admitted["teacher"]):
            x = paired(row["input_ids"], "kl_teacher", row["label"],
                       row["metrics"]["target"], parent_teachers[index])
            historical(x, "teacher_gold", index)
            result["teacher"].append({"id": row["label"], "call_id": x["call_id"],
                "parent_call_id": parent_teachers[index]["call_id"], "route": x["route"],
                "cell_index": x["cell_index"], "expected_cell_index": index, **x["record"]["metrics"]})
        evaluator.flush("kl_teacher")
        stage_state("after_teacher12")
        for suffix, start, stage in (("a", 0, "kl_protect"), ("b", 32, "kl_new32")):
            result["stage"] = "matched_protection_" + suffix
            for index, row in enumerate(admitted["new64"][start:start+32]):
                x = paired(row["input_ids"], stage, row["id"])
                historical(x, "parent_" + suffix, index)
                exact = x["matched_pair"]["logits"]
                approximate = retention64_metrics.measured_full_kl(
                    x["matched_parent"]["logits"], x["logits"], result["metric_work"])
                result["exposed64_protection"].append({"id": row["id"], "index": start+index,
                    "call_id": x["call_id"], "parent_call_id": x["matched_parent"]["call_id"],
                    "route": x["route"], "cell_index": x["cell_index"], **exact,
                    "full_vocabulary_parent_bitwise_equal": exact["full_bitwise_equal"],
                    "full_vocabulary_KL": approximate})
            evaluator.flush("parent_" + stage)
            evaluator.flush(stage)
            stage_state("after_protection_" + suffix)
        result["aggregate"] = retention64_metrics.aggregate(result["exposed64_protection"])
        result["stage"] = "matched_recursive_greedy"
        free_lookup = {tuple(row["input_ids"]): index for index, row in enumerate(admitted["free"])}
        for sequence in admitted["targets"]:
            def predict(ids, step, wanted):
                x = paired(ids, "kl_free", sequence["id"] + "_step_" + str(step), wanted)
                historical(x, "free_gold", free_lookup.get(tuple(ids)))
                return x
            result["free"].append({"id": sequence["id"], **matched_native.greedy_decode(
                predict, sequence["prompt_ids"], sequence["target_ids"], 0)})
        evaluator.flush("parent_kl_free")
        evaluator.flush("kl_free")
        stage_state("after_recursive")
        free_calls = sum(x["forward_calls"] for x in result["free"])
        expected = {**I.CANDIDATE_STAGES, "kl_free": free_calls}
        for stage, count in expected.items():
            for key in (stage, "parent_" + stage):
                I.require(all(evaluator.stage_counts[key][field] == count for field in
                              ("attempted", "returned", "invocations", "validated")), "MATCHED_STAGE_COUNTS")
        n = 76 + free_calls
        I.require(evaluator.attempted == 2 * n and len(result["matched_pairs"]) == n and
                  len(result["historical_comparisons"]) == n and len(gate.router.records) == n and
                  len(gate.records) == 2*n-12 and result["baseline_model_forward_calls"] == n,
                  "COMPLETE_MATCHED_PAIR_COVERAGE")
        pairs = result["matched_pairs"]
        result["matched_scientific_gates"] = {
            "teacher12_margin_at_least_one": all(x["margin_at_least_one"] for x in result["teacher"]),
            "teacher12_select_corresponding_cell": all(x["route"] == i+1 and x["cell_index"] == i
                                                      for i, x in enumerate(result["teacher"])),
            "all_matched_raw_hidden_equal": all(x["same_raw_hidden"] for x in pairs),
            "all_matched_unmodified_logits_equal": all(x["all_unmodified_competitor_logits_bitwise"] for x in pairs),
            "exposed64_select_parent": all(x["route"] == 0 for x in result["exposed64_protection"]),
            "exposed64_full_vocab_parent_bitwise": all(x["full_bitwise_equal"] for x in result["exposed64_protection"]),
            "exposed64_threshold_and_argmax": all(x["passed"] for x in result["exposed64_protection"]),
            "four_recursive_sequences_including_eos_and_margin": all(x["exact_sequence_including_eos"] and
                x["stopped_on_eos"] and all(s["margin_at_least_one"] for s in x["steps"]) for x in result["free"])}
        result["historical_gates"] = {
            "historical_actual_hidden_and_unedited_logits_bitwise": all(
                x["historical_bitwise_gate"] for x in result["historical_comparisons"])}
        result["all_stages_completed"] = True
    finally:
        if construction_progress and not construction_written:
            try:
                result["partial_construction_record"] = I.write_bound(
                    out / "ROBUST_CONSTRUCTION.partial.json", construction_progress, result["io"], 4 << 20)
            except BaseException as error:
                result["cleanup_errors"].append({"stage": "partial_construction_retention",
                    "type": type(error).__name__, "retention_incomplete": True})
        if gate is not None:
            if gate.installed and not gate.removed:
                result["gate_remove_attempted"] += 1
                try:
                    gate.remove()
                    result["gate_remove_returned"] += 1
                except BaseException as error:
                    result["cleanup_errors"].append({"stage": "gate_remove", "type": type(error).__name__})
            result["gate_work"] = {
                "queries_attempted": len(gate.router.records),
                "queries_returned": sum(x["returned"] for x in gate.router.records),
                "distance_coordinates": sum(x["distance_coordinates"] for x in gate.router.records),
                "domain_word_inspections": sum(x["words_inspected"] for x in gate.router.records),
                "quantizations_returned": sum(len(x["quantized"]) for x in gate.router.records),
                "hook_attempts": len(gate.records), "hook_returns": sum(x["returned"] for x in gate.records),
                "parent_reference_hooks": sum(x["role"] == "parent" for x in gate.records),
                "field_hooks": sum(x["role"] == "candidate" for x in gate.records),
                "row_copy_attempts": sum(x["copy_attempted"] for x in gate.records),
                "row_copy_returns": sum(x["copy_returned"] for x in gate.records),
                "logical_copy_bytes_returned": 1536 * sum(x["copy_returned"] for x in gate.records)}
            try:
                result["gate_trace"] = I.write_bound(out / "GATE_TRACE.json",
                    {"schema": "pft.cell.matched-robust-rankone176.gate-trace.v1",
                     "body": protocol["inputs"]["gate_body"], "candidate": result["candidate_rows_identity"],
                     "setup": result["router_setup"], "geometry": protocol["geometry"],
                     "queries": gate.router.records, "hooks": gate.records, "work": result["gate_work"],
                     "installed": gate.installed, "removed": gate.removed}, result["io"], 1 << 20)
            except BaseException as error:
                result["cleanup_errors"].append({"stage": "gate_trace", "type": type(error).__name__})
        if evaluator is not None:
            result["capture_close_attempted"] += 1
            try:
                evaluator.close()
                result["capture_close_returned"] += 1
            except BaseException as error:
                result["cleanup_errors"].append({"stage": "capture", "type": type(error).__name__})
            result["evaluator_counts"] = evaluator.counts()
            result["native_capture_cleanup_details"] = list(evaluator.cleanup_errors)
            records = evaluator.records
            result["forward_records"], result["stage_artifacts"] = records, evaluator.artifacts
            result["forward_counts"] = {"attempted": evaluator.attempted, "invoked": evaluator.invocations,
                "returned": evaluator.completed, "native_schema_validated": evaluator.validated,
                "reserved_input_positions": evaluator.positions,
                "invoked_input_positions": sum(x["input_length"] for x in records if x["invocation_attempted"]),
                "returned_input_positions": sum(x["input_length"] for x in records if x["returned"]),
                "validated_input_positions": sum(x["input_length"] for x in records if x["validated"]),
                "scope": "submitted input lengths, not hardware operation counters"}
        result["candidate_weight_RNE"] = result["construction_work"].get("rne_returned", 0)
        if head is not None and parent_head is not None:
            result["parent_restore_attempted"] += 1
            try:
                with torch.no_grad():
                    head.weight.copy_(torch.from_numpy(parent_head))
                result["parent_restore_completed"] += 1
                observation = {"label": "parent_after_restore", "attempted": 1, "completed": 0}
                result["parameter_state_observations"].append(observation)
                restored = matched_native.parameter_state(model)
                observation.update(completed=1, fields=len(restored),
                    raw_memory_bytes_hashed=sum(x["bytes"] for x in restored.values()))
                result["restored_parent_state"] = restored
                result["parent_restored_bitwise"] = before_state is not None and restored == before_state
                I.require(result["parent_restored_bitwise"], "FULL_PARENT_RESTORE")
            except BaseException as error:
                result["cleanup_errors"].append({"stage": "restore", "type": type(error).__name__})
        if freeze is not None:
            try:
                result["source_after"] = I.verify_sources(source, freeze, result["io"])
                I.require(result["source_after"] == result["source_before"], "SOURCE_AFTER")
                I.read_freeze(source, args.freeze_sha256, result["io"])
                if modules:
                    result["module_after"] = greedy_io.source_module_bindings(source / "reuse/science", modules)
                    result["root_module_after"] = greedy_io.source_module_bindings(source, roots)
                    I.require(result["module_after"] == module_before and result["root_module_after"] == root_before,
                              "MODULE_AFTER")
                    I.require(greedy_io.software_identity(GPTNeoXForCausalLM, GPTNeoXTokenizerFast, GPTNeoXConfig)
                              == result["software"], "SOFTWARE_AFTER")
            except BaseException as error:
                result["cleanup_errors"].append({"stage": "source_after", "type": type(error).__name__})
        if paths is not None:
            try:
                result["input_after"] = {name: I.identity(I.read_bound(paths[name], pin, result["io"]))
                                       for name, pin in protocol["inputs"].items()}
                I.require(result["input_after"] == result["input_before"], "INPUT_AFTER")
                I.read_bound(Path(args.inputs).resolve(), manifest_pin, result["io"], 65536)
            except BaseException as error:
                result["cleanup_errors"].append({"stage": "input_after", "type": type(error).__name__})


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
        "scalar_logs_validated", "KL_sum_batches_attempted", "KL_sum_batches_returned", "KL_sum_batches_validated")
    result = {"schema": "pft.cell.matched-robust-rankone176.result.v1", "stage": "entry", "completed": False,
        "all_stages_completed": False, "matched_scientific_gates_passed": False,
        "historical_gates_passed": False, "combined_gates_passed": False,
        "matched_scientific_gates": {}, "historical_gates": {},
        "io": {}, "setup_counts": {}, "metric_work": {key: 0 for key in metric_keys},
        "exact_metric_work": {}, "construction_work": {}, "cleanup_errors": [],
        "source_freeze_sha256": args.freeze_sha256,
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
        "teacher": [], "exposed64_protection": [], "free": [], "historical_comparisons": [],
        "matched_pairs": [], "routing_call_links": [], "parameter_state_observations": [],
        "stage_parameter_states": [], "forward_records": [], "forward_counts": {},
        "tokenizer_operations": 0, "candidate_constructions": 0, "candidate_weight_RNE": 0,
        "solver_calls": 0, "optimizer_or_backprop_calls": 0, "baseline_model_forward_calls": 0,
        "radius_changes": 0, "HIA_calls": 0, "automatic_retry": False,
        "candidate_frozen_before_first_candidate_forward": False,
        "general_knowledge_or_fresh_holdout_claim": False,
        "native_arithmetic_contract_verified": False,
        "scope": "new current-parent anchors and exact rank-one construction; fixed-fixture native measurement",
        "io_cutoff": "serialized before this result's own write/fsync/stdout"}
    os.umask(0o077)
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    try:
        result["limits"] = limits()
        I.require(sys.platform.startswith("linux") and sys.flags.isolated == 1 and
                  sys.dont_write_bytecode, "RUNTIME_FLAGS")
        I.write_bound(out / "PROCESS_LIMITS.json", result["limits"], result["io"], 16384)
        validate(args, result)
        I.require(result["all_stages_completed"] and not result["cleanup_errors"] and
                  result["parent_restored_bitwise"] and result["gate_remove_returned"] == 1 and
                  result["capture_close_returned"] == 1, "COMPLETE_AFTER_CLEANUP")
        guard = result["offline_guard"]["counts"]
        I.require(all(guard[k] == 0 for k in ("network_attempts", "process_attempts",
                  "unexpected_weight_attempts", "input_write_attempts")), "GUARD_REJECTIONS")
        result["matched_scientific_gates_passed"] = all(result["matched_scientific_gates"].values())
        result["historical_gates_passed"] = all(result["historical_gates"].values())
        result["combined_gates_passed"] = result["matched_scientific_gates_passed"] and result["historical_gates_passed"]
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
    result["status"] = ("completed_all_gates_passed" if result["completed"] and result["combined_gates_passed"] else
        "completed_matched_pass_historical_drift" if result["completed"] and result["matched_scientific_gates_passed"] else
        "completed_with_failed_matched_gates" if result["completed"] else "execution_failed")
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result["cost_before_receipt"] = {"wall_seconds": time.monotonic() - started,
        "self_cpu_seconds": time.process_time() - cpu, "cpu_user_seconds": usage.ru_utime,
        "cpu_system_seconds": usage.ru_stime, "peak_rss_kib": usage.ru_maxrss,
        "scope": "inside whole outer wait4 child; excludes final serialization/stdout/exit"}
    try:
        pin = I.write_bound(out / "MATCHED_NATIVE_RESULTS.json", result, result["io"], 2 << 20)
        print(I.encoded({"status": result["status"], "completed": result["completed"],
            "matched_scientific_gates_passed": result["matched_scientific_gates_passed"],
            "historical_gates_passed": result["historical_gates_passed"],
            "combined_gates_passed": result["combined_gates_passed"],
            "forward_counts": result["forward_counts"], "result": pin}).decode(), flush=True)
    except BaseException as problem:
        sys.stderr.write(I.encoded({"result_write_failed": type(problem).__name__,
            "completed": False, "retention_incomplete": True}).decode())
        sys.stderr.flush()
        return 1
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
