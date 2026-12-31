"""Replay immutable head candidates on five groups with exact rollback."""
import argparse
from fractions import Fraction
import gc
import hashlib
import json
from pathlib import Path
import platform
import signal
import sys
import time
import types


def require(ok, message):
    if not ok:
        raise ValueError(message)


def serial(value):
    if isinstance(value, Fraction):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {k: serial(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [serial(v) for v in value]
    return value


def checked(path, pin):
    require(path.resolve() == path and path.is_file() and path.stat().st_size <= 4 * 1024 ** 2, "bounded reviewed source")
    raw = path.read_bytes()
    require(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"], "reviewed source identity")
    return raw


def load(name, here, pins):
    require(name not in sys.modules, "fresh pinned helper")
    raw = checked(here / (name + ".py"), pins[name + ".py"])
    module = types.ModuleType(name); module.__file__ = str(here / (name + ".py"))
    sys.modules[name] = module
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module


def summaries(torch, io, numeric, model, run, data, image_y, parent):
    objective = model.values(torch, image_y, run["y"])
    lengths = data["lengths"].double()
    mask = torch.arange(4096)[None, :] < data["lengths"][:, None]
    residual = run["reconstruction"] - data["target"]
    weighted_mse = (run["mse"] * lengths).sum() / lengths.sum()
    signal_power = (data["target"].square() * mask).sum() / lengths.sum()
    return {"Y": run["y"].tolist(), "MSE": run["mse"].tolist(), "mean_MSE": float(run["mse"].mean()),
        "valid_sample_weighted_MSE": float(weighted_mse), "valid_sample_weighted_MAE": float((residual.abs() * mask).sum() / lengths.sum()),
        "target_signal_power": float(signal_power),
        "global_SNR_db": float(10 * torch.log10(signal_power / weighted_mse)) if bool(weighted_mse > 0) and bool(signal_power > 0) else None,
        "rounded_terminal_objective": objective, "quality_vs_unchanged": numeric.quality_difference(objective, parent),
        "identities": {k: io.tensor_identity(torch, run[k]) for k in ("h", "z", "y", "mse", "reconstruction")},
        "wall_seconds": run["wall_seconds"], "CPU_seconds": run["CPU_seconds"]}


def bind_results(protocol, data_tools, model):
    fit = json.loads(data_tools.read_pin(protocol["solve_result"])[0])
    candidates = json.loads(data_tools.read_pin(protocol["candidate_manifest"])[0])
    solve_protocol = json.loads(data_tools.read_pin(protocol["solve_protocol"])[0])
    require(fit["schema"] == "hepta.head-refit.solve-result.v1" and fit["status"] == "COMPLETED_ALL_TRAIN_ONLY_HEAD_CANDIDATES_FROZEN"
            and all(fit[k] is True for k in ("execution_completed", "matrix_completed", "all_before_after_identities_pass")), "complete qualified fit")
    require(fit["protocol_sha256"] == protocol["solve_protocol"]["sha256"] == candidates["solve_protocol_sha256"], "fit/candidate protocol lineage")
    require(candidates["schema"] == "hepta.head-refit.candidates.v1" and candidates["status"] == "FROZEN_ALL_24_COMPLETE_HOST_PARAMETER_PAYLOADS"
            and candidates["frozen_before_any_new_train_validation_test_lineage_external_full_Predictor_evaluation"] is True
            and candidates["selection_uses_only_existing_TRAIN_cache"] is True, "candidate freeze before evaluation")
    require({k: fit["frozen_candidates"][k] for k in ("bytes", "sha256")} == {k: protocol["candidate_manifest"][k] for k in ("bytes", "sha256")},
            "full candidate manifest result binding")
    require([a["arm"] for a in fit["arms"]] == [a["arm"] for a in candidates["arms"]] == protocol["arm_order"], "exact four arms")
    for fit_arm, candidate_arm in zip(fit["arms"], candidates["arms"]):
        require(fit_arm["methods"] == candidate_arm["methods"] and fit_arm["selected_gamma"] == candidate_arm["selected_gamma"], "all candidates and selected gamma immutable")
        require([item["method"] for item in candidate_arm["methods"]] == list(model.METHODS), "all six fixed edit methods")
        for item in candidate_arm["methods"]:
            require(item["private_weights"]["file"] == candidate_arm["arm"] + "." + item["method"] + ".f64le"
                    and item["private_weights"]["bytes"] == 2129920
                    and item["generation"] == candidate_arm["original_generation"]
                    and item["host_generated"] is True and item["native_generation_claimed"] is False, "safe complete host artifacts and parent generation")
    require(solve_protocol["future_evaluation_contract"]["methods"] == ["unchanged", *model.METHODS]
            and solve_protocol["future_evaluation_contract"]["complete_Predictor_batches"] == 2080,
            "same evaluation contract fixed before fitting")
    return fit, candidates


def matrix(torch, io, numeric, prior, data_tools, model, a_inputs, protocol, fit, candidates, modules, datasets, result, output):
    counts = result["counts"]
    for index, row in enumerate(a_inputs["arms"]):
        output.guard()
        predictor, refs, current, checkpoint_id, _, _, _, original_arm = prior.prepare_arm(torch, a_inputs, row, modules, counts)
        candidate_arm = candidates["arms"][index]
        old_ids = model.identities(torch, refs)
        require(candidate_arm["arm"] == row["arm"] and candidate_arm["original_generation"] == row["generation"]
                and {k: candidate_arm["checkpoint"][k] for k in ("bytes", "sha256")} == {k: row["checkpoint"][k] for k in ("bytes", "sha256")},
                "same fit checkpoint generation")
        model.require_exclusive_selected_storage(torch, refs)
        old_state = {n: (id(p), p._version, p.requires_grad, p.dtype, p.device) for n, p in refs.items()}
        saved = {n: refs[n].detach().clone() for n in model.EDIT_NAMES}
        arm = {"arm": row["arm"], "checkpoint": checkpoint_id, "generation": row["generation"],
            "selected_gamma": candidate_arm["selected_gamma"], "original_parameter_ids": old_ids,
            "selected_storage_alias_check_pass": True, "splits": {}, "candidates": []}
        result["arms"].append(arm)
        baseline, anchors, parent_values = {}, {}, {}
        for split in data_tools.SPLITS:
            image_y, expected_y, expected_mse, anchor = data_tools.original_values(torch, original_arm, split)
            run = model.replay(torch, predictor, refs, datasets[split], row["generation"], None, modules, counts, output)
            known_baseline = split in ("train", "validation", "test")
            if known_baseline:
                require(io.tensor_bytes(torch, run["y"]) == io.tensor_bytes(torch, expected_y)
                        and io.tensor_bytes(torch, run["mse"]) == io.tensor_bytes(torch, expected_mse), "original TRAIN/development exact baseline")
            baseline[split], anchors[split] = run, image_y
            parent_values[split] = model.values(torch, image_y, run["y"])
            identity_objective = model.values(torch, image_y, torch.full((64,), -.25, dtype=torch.float64))
            arm["splits"][split] = {"exposure": datasets[split]["exposure"], "image_anchor_split": anchor,
                "image_anchor_identity": io.tensor_identity(torch, image_y), "image_forward_calls": 0,
                "known_original_output_bits_pass": known_baseline,
                "analytic_source_identity_upper_bound": {"MSE": 0, "speech_Y": -.25, "rounded_terminal_objective": identity_objective,
                    "is_weight_edit_or_model_ability": False, "source_equals_target": True},
                "methods": [{"method": "unchanged", **summaries(torch, io, numeric, model, run, datasets[split], image_y, parent_values[split])}]}
        for candidate_record in candidate_arm["methods"]:
            output.guard()
            method = candidate_record["method"]
            payload_pin = {**candidate_record["private_weights"], "path": str(Path(protocol["solve_private_directory"]) / candidate_record["private_weights"]["file"]),
                           "label": row["arm"] + "/" + method}
            payload, payload_identity = data_tools.read_pin(payload_pin)
            expected_ids = {**old_ids, model.EDIT_NAMES[0]: candidate_record["weight"], model.EDIT_NAMES[1]: candidate_record["bias"]}
            generation = hashlib.sha256(io.encode({"parent": row["generation"], "method": method,
                "payload_sha256": payload_pin["sha256"], "actual_parameters": expected_ids})).hexdigest()
            require(generation != row["generation"], "new content-bound runtime generation for each candidate")
            candidate = {"method": method, "artifact_parent_generation": candidate_record["generation"],
                "runtime_generation": generation, "host_artifact": payload_identity,
                "original_parameter_ids_replaced_only_in_two_selected_tensors": True}
            arm["candidates"].append(candidate)
            edited = False
            try:
                edited = True
                model.install(torch, refs, payload, expected_ids, counts)
                candidate["all_selected_and_unselected_parameter_ids_pass"] = True
                candidate["actual_full_payload_bytes_pass"] = True
                for split in data_tools.SPLITS:
                    run = model.replay(torch, predictor, refs, datasets[split], generation, baseline[split]["h"], modules, counts, output)
                    if method == "zero":
                        require(bool((run["reconstruction"] == 0).all()), "zero full-model candidate really emits silence")
                    record = {"method": method, "upstream_h_bits_equal_unchanged": True,
                        **summaries(torch, io, numeric, model, run, datasets[split], anchors[split], parent_values[split])}
                    arm["splits"][split]["methods"].append(record)
            except BaseException as error:
                candidate["error"] = {"type": type(error).__name__, "message": str(error)[:768]}
                raise
            finally:
                if edited:
                    try:
                        candidate["tensor_versions_after_restore"] = model.restore(torch, refs, saved, old_ids, old_state, counts)
                        candidate["all_original_parameter_bytes_restored"] = True
                        candidate["restore_replays"] = {}
                        for split in data_tools.SPLITS:
                            restored = model.replay(torch, predictor, refs, datasets[split], row["generation"], baseline[split]["h"], modules, counts, output)
                            require(all(io.tensor_bytes(torch, restored[k]) == io.tensor_bytes(torch, baseline[split][k])
                                        for k in ("h", "z", "y", "mse", "reconstruction")), "complete restore replay bytes")
                            counts["restore_replay_batches"] += 8
                            candidate["restore_replays"][split] = {"all_output_bits_identical": True,
                                "wall_seconds": restored["wall_seconds"], "CPU_seconds": restored["CPU_seconds"]}
                    except BaseException as error:
                        candidate["restore_error"] = {"type": type(error).__name__, "message": str(error)[:768]}
                        raise
            output.event("host_candidate_replayed_and_restored", {"arm": row["arm"], "method": method, "splits": 5})
        for split in data_tools.SPLITS:
            group = arm["splits"][split]
            by_method = {m["method"]: m for m in group["methods"]}
            for method, item in by_method.items():
                for reference in ("zero", "constant", "GD512", "permuted"):
                    other = by_method[reference]
                    item["quality_vs_" + reference] = numeric.quality_difference(item["rounded_terminal_objective"], other["rounded_terminal_objective"])
                    differences = [a - b for a, b in zip(item["MSE"], other["MSE"])]
                    item["paired_MSE_vs_" + reference] = {"better": sum(v < 0 for v in differences), "equal": sum(v == 0 for v in differences),
                        "worse": sum(v > 0 for v in differences), "mean_difference": sum(differences) / 64}
                item["quality_vs_source_identity_upper_bound"] = numeric.quality_difference(item["rounded_terminal_objective"],
                    group["analytic_source_identity_upper_bound"]["rounded_terminal_objective"])
        require({n: io.tensor_identity(torch, p) for n, p in prior.flat_state(torch, current, row["architecture"]).items()}
                == row["all_parameter_identities"], "entire original image/speech CURRENT object unchanged")
        arm["all_original_CURRENT_tensors_unchanged"] = True
        del predictor, refs, current, saved, baseline, anchors, parent_values, run, restored, payload
        gc.collect()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True); parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    require(Path(args.protocol) == here / "EVAL_PROTOCOL.declared.public.json", "fixed evaluation protocol location")
    raw_protocol = Path(args.protocol).read_bytes()
    require(len(raw_protocol) <= 131072 and hashlib.sha256(raw_protocol).hexdigest() == args.protocol_sha256, "frozen evaluation protocol")
    protocol = json.loads(raw_protocol)
    require(protocol["schema"] == "hepta.head-refit.evaluation-protocol.v1"
            and protocol["expected_task_directory"] == str(here) and args.output == protocol["expected_output_directory"], "fixed evaluation task")
    pins = protocol["sources"]
    for name, pin in pins.items():
        checked(here / name, pin)
    helpers = {name: load(name, here, pins) for name in ("capture_io", "capture_models", "capture_sources", "scalar_arithmetic", "edit_scalar_math", "g_data", "g_model")}
    io, data_tools, model = helpers["capture_io"], helpers["g_data"], helpers["g_model"]
    a_inputs = json.loads(checked(here / "STAGE_A_INPUTS.json", protocol["stage_A_inputs_copy"]))
    qualification = json.loads(checked(here / "QUALIFICATION.original.json", protocol["qualification_copy"]))
    require(qualification["schema"] == "hepta.head-refit.replay-synthetic-qualification.v1"
            and qualification["status"] == "PASS" and qualification["tests_run"] == 5
            and qualification["real_checkpoint_loads"] == qualification["real_Predictor_calls"] == 0,
            "five completed data-free replay qualification controls")
    qualified = {row["file"]: {key: row[key] for key in ("bytes", "sha256")} for row in qualification["sources"]}
    require(set(qualified) == {"capture_io.py", "scalar_arithmetic.py", "edit_scalar_math.py", "g_model.py", "test_head_eval.py"}
            and all(qualified[name] == pins[name] for name in qualified), "all qualified helper and test source bytes are the executed versions")
    start, cpu = time.monotonic(), time.process_time()
    class Output(io.Output):
        def guard(self):
            require(time.monotonic() - self.started < 360, "fixed 360-second complete replay deadline")
    output = Output(args.output, start)
    counts = {k: 0 for k in ("checkpoint_load_attempts", "checkpoint_loads_completed", "speech_model_constructions",
        "predictor_attempts", "predictor_completed", "parameter_edit_attempts", "parameter_edits_completed",
        "restore_attempts", "restores_completed", "restore_replay_batches")}
    result = {"schema": "hepta.head-refit.evaluation-result.v1", "status": "FAILED_OR_PARTIAL", "execution_completed": False,
        "protocol_sha256": args.protocol_sha256, "counts": counts, "arms": [], "gradient_calls": 0,
        "image_forward_calls": 0, "original_checkpoint_files_written": 0, "gamma_or_parameter_reselected": False,
        "editable_model_value_head_scores_used": False, "full_BP_replacement_claimed": False,
        "native_generation_claimed": False, "production_eligible": False,
        "pristine_global_unseen_holdout_claimed": False, "external_single_speaker": True}
    def expire(_signal, _frame):
        raise TimeoutError("fixed 360-second complete replay deadline")
    signal.signal(signal.SIGALRM, expire); signal.alarm(360)
    try:
        require(platform.python_version() == a_inputs["interpreter"]["expected_python"]
                and Path(sys.executable).resolve() == Path(a_inputs["interpreter"]["resolved_path"])
                and sys.byteorder == "little", "original Python environment")
        result["cgroup_before"] = io.cgroup_observation()
        result["original_identities_before"] = io.inventory(a_inputs)
        result["additional_identities_before"] = {p["label"]: data_tools.read_pin(p)[1] for p in protocol["read_only_inputs"]}
        fit, candidates = bind_results(protocol, data_tools, model)
        import torch
        require(str(torch.__version__) == a_inputs["interpreter"]["expected_torch"] and torch.version.cuda is None, "same original CPU Torch")
        torch.set_num_threads(1); torch.set_num_interop_threads(1); torch.set_grad_enabled(False)
        result["runtime"] = {"python": platform.python_version(), "torch": str(torch.__version__), "threads": 1}
        modules, result["original_modules"] = helpers["capture_sources"].import_originals(a_inputs)
        datasets, result["data_identities"] = data_tools.prepare(torch, a_inputs, protocol)
        matrix(torch, io, helpers["edit_scalar_math"], helpers["capture_models"], data_tools, model,
               a_inputs, protocol, fit, candidates, modules, datasets, result, output)
        require(counts == {"checkpoint_load_attempts": 4, "checkpoint_loads_completed": 4, "speech_model_constructions": 4,
            "predictor_attempts": 2080, "predictor_completed": 2080, "parameter_edit_attempts": 24,
            "parameter_edits_completed": 24, "restore_attempts": 24, "restores_completed": 24, "restore_replay_batches": 960},
            "complete fixed five-group seven-method matrix")
        result["matrix_completed"] = True
    except BaseException as error:
        result["error"] = {"type": type(error).__name__, "message": str(error)[:1024]}
    finally:
        signal.alarm(0)
        try:
            result["original_identities_after"] = io.inventory(a_inputs)
            result["additional_identities_after"] = {p["label"]: data_tools.read_pin(p)[1] for p in protocol["read_only_inputs"]}
            require(result.get("original_identities_before") == result["original_identities_after"]
                    and result.get("additional_identities_before") == result["additional_identities_after"], "all original sources candidates and inputs unchanged")
            require(Path(args.protocol).read_bytes() == raw_protocol, "evaluation protocol unchanged")
            for name, pin in pins.items():
                checked(here / name, pin)
            checked(here / "STAGE_A_INPUTS.json", protocol["stage_A_inputs_copy"])
            checked(here / "QUALIFICATION.original.json", protocol["qualification_copy"])
            result["cgroup_terminal"] = io.cgroup_observation()
            result["all_before_after_identities_pass"] = True
        except BaseException as error:
            result["postcheck_error"] = {"type": type(error).__name__, "message": str(error)[:1024]}
    result["execution_completed"] = bool(result.get("matrix_completed") and result.get("all_before_after_identities_pass")
        and "error" not in result and "postcheck_error" not in result)
    if result["execution_completed"]:
        result["status"] = "COMPLETED_ALL_FROZEN_HEAD_CANDIDATE_REPLAYS_AND_RESTORES"
    result.update(wall_seconds=time.monotonic() - start, CPU_seconds=time.process_time() - cpu,
        public_progress_records=output.events, private_output_bytes=output.private_bytes)
    output.close()
    receipt = output.new_bytes("RESULT.public.json", io.encode(serial(result)), False)
    print(json.dumps({"status": result["status"], "execution_completed": result["execution_completed"], "result": receipt}))
    return 0 if result["execution_completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
