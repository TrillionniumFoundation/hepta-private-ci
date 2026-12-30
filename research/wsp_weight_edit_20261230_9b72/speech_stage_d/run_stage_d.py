"""Frozen-weight HIA artifact replay on exposed and lineage-only unseen inputs."""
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


def checked(path, row):
    p = Path(path)
    require(p.resolve() == p and p.is_file() and p.stat().st_size <= 4 * 1024 ** 2, "own bounded regular file")
    raw = p.read_bytes()
    require(len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"], "own file identity")
    return raw


def load(name, here, pins):
    require(name not in sys.modules, "fresh pinned helper")
    filename = name + ".py"
    raw = checked(here / filename, pins[filename])
    module = types.ModuleType(name)
    module.__file__ = str(here / filename)
    sys.modules[name] = module
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module


def summaries(torch, io, math, model, run, data, image_y, parent):
    objective = model.values(torch, image_y, run["y"])
    lengths = data["lengths"].double()
    mask = torch.arange(4096)[None, :] < data["lengths"][:, None]
    residual = run["reconstruction"] - data["target"]
    weighted_mse = (run["mse"] * lengths).sum() / lengths.sum()
    signal_power = (data["target"].square() * mask).sum() / lengths.sum()
    return {"Y": [float(x) for x in run["y"]], "MSE": [float(x) for x in run["mse"]],
        "mean_MSE": float(run["mse"].mean()), "valid_sample_weighted_MSE": float(weighted_mse),
        "valid_sample_weighted_MAE": float((residual.abs() * mask).sum() / lengths.sum()),
        "target_signal_power": float(signal_power),
        "global_SNR_db": float(10 * torch.log10(signal_power / weighted_mse)) if bool(weighted_mse > 0) and bool(signal_power > 0) else None,
        "rounded_terminal_objective": objective, "quality_vs_unchanged": math.quality_difference(objective, parent),
        "identities": {k: io.tensor_identity(torch, run[k]) for k in ("h", "z", "y", "mse", "reconstruction")},
        "wall_seconds": run["wall_seconds"], "CPU_seconds": run["CPU_seconds"]}


def bind_results(protocol, data_tools, model):
    c = json.loads(data_tools.read_pin(protocol["stage_C_result"])[0])
    bridge = json.loads(data_tools.read_pin(protocol["bridge_result"])[0])
    require(c["schema"] == "hepta.ndu.speech-stage-c-result.v1" and c["execution_completed"]
            and c["all_before_after_identities_pass"] and c["matrix_completed"], "qualified actual C")
    require(c["protocol_sha256"] == protocol["stage_C_protocol"]["sha256"], "C protocol binding")
    c_protocol = json.loads(data_tools.read_pin(protocol["stage_C_protocol"])[0])
    require(all(c_protocol["stage_A_inputs_copy"][k] == protocol["stage_A_inputs_copy"][k]
                for k in ("bytes", "sha256")), "same original A inputs as C")
    require(bridge["schema"] == "hepta.speech-native-scale-bridge.result.v1"
            and bridge["status"] == "COMPLETED_ALL_NATIVE_ARTIFACTS"
            and bridge["execution_completed"] and bridge["matrix_completed"]
            and bridge["all_before_after_identities_pass"], "complete native bridge qualification")
    require(bridge["protocol_sha256"] == protocol["bridge_protocol"]["sha256"], "bridge protocol binding")
    for key in ("stage_C_result", "stage_C_protocol"):
        require(all(bridge[key][k] == protocol[key][k] for k in ("bytes", "sha256")), "bridge C lineage")
    require([a["arm"] for a in bridge["arms"]] == [a["arm"] for a in c["arms"]]
            == protocol["arm_order"], "same four arms")
    for ca, ba in zip(c["arms"], bridge["arms"]):
        require([m["method"] for m in ca["methods"]] == ["unchanged", *model.METHODS]
                and [m["method"] for m in ba["methods"]] == list(model.METHODS), "same method order")
        for cm, bm in zip(ca["methods"][1:], ba["methods"]):
            require(bm["all_bytes_equal_C"] is True and bm["native_scale_calls"] == 266240
                    and bm["k_hex"] == cm["k_hex"] and bm["generation"] == cm["generation"]
                    and bm["source_C_private_weights"] == cm["private_weights"]
                    and bm["private_weights"] == cm["private_weights"], "complete identical native candidate")
            require(bm["private_weights"]["file"] == ca["arm"] + "." + cm["method"] + ".f64le",
                    "fixed safe native filename")
    return c, bridge


def matrix(torch, io, math, prior, data_tools, model, a_inputs, protocol, c, bridge, modules, datasets, result, output):
    counts = result["counts"]
    for index, row in enumerate(a_inputs["arms"]):
        output.guard()
        predictor, refs, current, checkpoint_id, _, _, _, original_arm = prior.prepare_arm(torch, a_inputs, row, modules, counts)
        ca, ba = c["arms"][index], bridge["arms"][index]
        old_ids = model.identities(torch, refs)
        require(ca["arm"] == row["arm"] and ca["original_generation"] == row["generation"]
                and ca["original_parameter_ids"] == old_ids, "same unmodified original generation as C")
        old_state = {n: (id(p), p._version, p.requires_grad, p.dtype, p.device) for n, p in refs.items()}
        saved = {n: refs[n].detach().clone() for n in model.EDIT_NAMES}
        arm = {"arm": row["arm"], "checkpoint": checkpoint_id, "generation": row["generation"],
               "original_parameter_ids": old_ids, "splits": {}, "native_candidates": []}
        result["arms"].append(arm)
        baseline, anchors, parent_values = {}, {}, {}
        for split in data_tools.SPLITS:
            dataset = datasets[split]
            image_y, expected_y, expected_mse, anchor = data_tools.original_values(torch, original_arm, split)
            run = model.replay(torch, predictor, refs, dataset, row["generation"], None, modules, counts, output)
            if split != "lineage_unseen":
                require(io.tensor_bytes(torch, run["y"]) == io.tensor_bytes(torch, expected_y)
                        and io.tensor_bytes(torch, run["mse"]) == io.tensor_bytes(torch, expected_mse), "original development output exact")
            baseline[split], anchors[split] = run, image_y
            parent_values[split] = model.values(torch, image_y, run["y"])
            arm["splits"][split] = {"exposure": dataset["exposure"], "image_anchor_split": anchor,
                "image_anchor_identity": io.tensor_identity(torch, image_y), "image_forward_calls": 0,
                "original_development_output_bits_pass": split != "lineage_unseen",
                "methods": [{"method": "unchanged", "k_hex": float(1).hex(),
                    **summaries(torch, io, math, model, run, dataset, image_y, parent_values[split])}]}
        for cm, bm in zip(ca["methods"][1:], ba["methods"]):
            output.guard()
            method = cm["method"]
            payload_row = {**bm["private_weights"], "path": str(Path(protocol["bridge_private_directory"]) / bm["private_weights"]["file"]),
                           "label": row["arm"] + "/" + method}
            payload, payload_id = data_tools.read_pin(payload_row)
            candidate = {"method": method, "k_hex": cm["k_hex"], "generation": cm["generation"],
                         "native_artifact": payload_id, "native_scale_calls_prior_bridge": bm["native_scale_calls"]}
            arm["native_candidates"].append(candidate)
            edited = False
            try:
                edited = True
                model.install(torch, refs, payload, cm["parameter_ids"], counts)
                candidate["all_parameter_identities_equal_stage_C"] = True
                for split in data_tools.SPLITS:
                    run = model.replay(torch, predictor, refs, datasets[split], cm["generation"], baseline[split]["h"], modules, counts, output)
                    if method == "zero_endpoint":
                        require(bool((run["reconstruction"] == 0).all()), "native zero candidate really decodes silence")
                    record = {"method": method, "k_hex": cm["k_hex"],
                        **summaries(torch, io, math, model, run, datasets[split], anchors[split], parent_values[split])}
                    record["upstream_h_bits_equal_unchanged"] = True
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
                                        for k in ("h", "z", "y", "mse", "reconstruction")), "full restore replay byte identity")
                            counts["restore_replay_batches"] += 8
                            candidate["restore_replays"][split] = {"all_output_bits_identical": True,
                                "wall_seconds": restored["wall_seconds"], "CPU_seconds": restored["CPU_seconds"]}
                    except BaseException as error:
                        candidate["restore_error"] = {"type": type(error).__name__, "message": str(error)[:768]}
                        raise
            output.event("native_candidate_replayed_and_restored", {"arm": row["arm"], "method": method, "splits": 3})
        for split in data_tools.SPLITS:
            rows_by_method = {m["method"]: m for m in arm["splits"][split]["methods"]}
            zero, direct, pg = (rows_by_method[n] for n in ("zero_endpoint", "direct_B", "projected_gradient_512"))
            for method in model.METHODS:
                item = rows_by_method[method]
                item["quality_vs_zero"] = math.quality_difference(item["rounded_terminal_objective"], zero["rounded_terminal_objective"])
                diffs = [a - b for a, b in zip(item["MSE"], zero["MSE"])]
                item["paired_MSE_vs_zero"] = {"better": sum(v < 0 for v in diffs), "equal": sum(v == 0 for v in diffs),
                    "worse": sum(v > 0 for v in diffs), "mean_difference": sum(diffs) / 64}
            arm["splits"][split]["direct_vs_PG_F"] = math.quality_difference(direct["rounded_terminal_objective"], pg["rounded_terminal_objective"])
        require({n: io.tensor_identity(torch, p) for n, p in prior.flat_state(torch, current, row["architecture"]).items()}
                == row["all_parameter_identities"], "entire original image/speech CURRENT unchanged")
        arm["all_original_CURRENT_tensors_unchanged"] = True
        del predictor, refs, current, saved, baseline, anchors, parent_values, run, restored, payload
        gc.collect()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True); parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    raw_protocol = Path(args.protocol).read_bytes()
    require(hashlib.sha256(raw_protocol).hexdigest() == args.protocol_sha256, "D protocol SHA")
    protocol, here = json.loads(raw_protocol), Path(__file__).resolve().parent
    require(protocol["schema"] == "hepta.speech-stage-d.protocol.v1" and str(here) == protocol["expected_task_directory"]
            and args.output == protocol["expected_output_directory"], "fixed D execution locations")
    pins = {p["file"]: p for p in protocol["sources"]}
    for name, pin in pins.items():
        checked(here / name, pin)
    helpers = {name: load(name, here, pins) for name in ("capture_io", "capture_models", "capture_sources", "scalar_arithmetic",
                                                          "edit_scalar_math", "d_data", "d_model")}
    io, data_tools, model = helpers["capture_io"], helpers["d_data"], helpers["d_model"]
    a_inputs = json.loads(checked(here / "STAGE_A_INPUTS.json", protocol["stage_A_inputs_copy"]))
    start, cpu = time.monotonic(), time.process_time()
    output = io.Output(args.output, start)
    counts = {k: 0 for k in ("checkpoint_load_attempts", "checkpoint_loads_completed", "speech_model_constructions",
        "predictor_attempts", "predictor_completed", "parameter_edit_attempts", "parameter_edits_completed",
        "restore_attempts", "restores_completed", "restore_replay_batches")}
    result = {"schema": "hepta.speech-stage-d.result.v1", "status": "FAILED_OR_PARTIAL", "execution_completed": False,
        "protocol_sha256": args.protocol_sha256, "counts": counts, "arms": [], "parameter_or_scalar_gradient_calls": 0,
        "weight_scaling_calls": 0, "image_forward_calls": 0, "original_checkpoint_files_written": 0,
        "k_reselected": False, "pristine_new_holdout_rows": 0, "lineage_only_unseen_rows": 64, "production_eligible": False}
    def expire(signum, frame):
        raise TimeoutError("D fixed 150-second activity deadline")
    signal.signal(signal.SIGALRM, expire); signal.alarm(150)
    try:
        require(platform.python_version() == a_inputs["interpreter"]["expected_python"]
                and Path(sys.executable).resolve() == Path(a_inputs["interpreter"]["resolved_path"])
                and sys.byteorder == "little", "same original Python")
        result["cgroup_before"] = io.cgroup_observation()
        result["original_identities_before"] = io.inventory(a_inputs)
        result["additional_identities_before"] = {p["label"]: data_tools.read_pin(p)[1] for p in protocol["read_only_inputs"]}
        c, bridge = bind_results(protocol, data_tools, model)
        import torch
        require(str(torch.__version__) == a_inputs["interpreter"]["expected_torch"] and torch.version.cuda is None, "same CPU Torch")
        torch.set_num_threads(1); torch.set_num_interop_threads(1); torch.set_grad_enabled(False)
        result["runtime"] = {"python": platform.python_version(), "torch": str(torch.__version__), "threads": 1}
        modules, result["original_modules"] = helpers["capture_sources"].import_originals(a_inputs)
        datasets, result["data_identities"] = data_tools.prepare(torch, a_inputs, protocol)
        matrix(torch, io, helpers["edit_scalar_math"], helpers["capture_models"], data_tools, model,
               a_inputs, protocol, c, bridge, modules, datasets, result, output)
        require(counts == {"checkpoint_load_attempts": 4, "checkpoint_loads_completed": 4, "speech_model_constructions": 4,
            "predictor_attempts": 672, "predictor_completed": 672, "parameter_edit_attempts": 12,
            "parameter_edits_completed": 12, "restore_attempts": 12, "restores_completed": 12,
            "restore_replay_batches": 288}, "complete frozen matrix counts")
        result["matrix_completed"] = True
    except BaseException as error:
        result["error"] = {"type": type(error).__name__, "message": str(error)[:1024]}
    finally:
        signal.alarm(0)
        try:
            result["original_identities_after"] = io.inventory(a_inputs)
            result["additional_identities_after"] = {p["label"]: data_tools.read_pin(p)[1] for p in protocol["read_only_inputs"]}
            require(result.get("original_identities_before") == result["original_identities_after"]
                    and result.get("additional_identities_before") == result["additional_identities_after"], "all source files unchanged")
            require(Path(args.protocol).read_bytes() == raw_protocol, "D protocol unchanged")
            for name, pin in pins.items():
                checked(here / name, pin)
            checked(here / "STAGE_A_INPUTS.json", protocol["stage_A_inputs_copy"])
            result["cgroup_terminal"] = io.cgroup_observation()
            result["all_before_after_identities_pass"] = True
        except BaseException as error:
            result["postcheck_error"] = {"type": type(error).__name__, "message": str(error)[:1024]}
        result["execution_completed"] = bool(result.get("matrix_completed") and result.get("all_before_after_identities_pass")
            and "error" not in result and "postcheck_error" not in result)
        if result["execution_completed"]:
            result["status"] = "COMPLETED_FIXED_NATIVE_REPLAY_AND_RESTORE_MATRIX"
        result.update(wall_seconds=time.monotonic() - start, CPU_seconds=time.process_time() - cpu,
            public_progress_records=output.events, private_output_bytes=output.private_bytes)
        output.close()
        receipt = output.new_bytes("RESULT.public.json", io.encode(serial(result)), False)
        print(json.dumps({"status": result["status"], "execution_completed": result["execution_completed"], "result": receipt}))
    return 0 if result["execution_completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
