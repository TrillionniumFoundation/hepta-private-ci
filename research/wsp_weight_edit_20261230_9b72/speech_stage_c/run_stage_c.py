"""Frozen TRAIN-only actual-weight replay and same-family PG comparison."""
import argparse
from fractions import Fraction
import gc
import hashlib
import json
from pathlib import Path
import platform
import signal
import struct
import sys
import time
import types


def require(value, message):
    if not value:
        raise ValueError(message)


def checked(path, pin):
    path = Path(path)
    require(path.resolve() == path and path.is_file() and path.stat().st_size <= 4 * 1024 ** 2,
            "bounded fixed own file")
    raw = path.read_bytes()
    require(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"],
            "own file identity")
    return raw


def load(name, here, pins):
    require(name not in sys.modules, "fresh helper module")
    file = name + ".py"
    raw = checked(here / file, pins[file])
    module = types.ModuleType(name)
    module.__file__ = str(here / file)
    sys.modules[name] = module
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module


def serial(value):
    if isinstance(value, Fraction):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {str(k): serial(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(v) for v in value]
    return value


def ratio(row):
    return Fraction(int(row["numerator"]), int(row["denominator"]))


def summary(torch, io, math_tools, models, run, image_y, parent_value=None):
    value = models.values(torch, image_y, run["y"])
    record = {"Y": [float(x) for x in run["y"]], "MSE": [float(x) for x in run["mse"]],
              "mean_MSE": float(run["mse"].mean()), "mean_Y": float(run["y"].mean()),
              "h": io.tensor_identity(torch, run["h"]), "z": io.tensor_identity(torch, run["z"]),
              "reconstruction": io.tensor_identity(torch, run["reconstruction"]),
              "Y_identity": io.tensor_identity(torch, run["y"]),
              "MSE_identity": io.tensor_identity(torch, run["mse"]),
              "rounded_terminal_objective": value,
              "wall_seconds": run["wall_seconds"], "CPU_seconds": run["CPU_seconds"],
              "actual_upstream_h_bits_equal_stage_A": run["h_identity_pass"]}
    if parent_value is not None:
        record["quality_vs_parent"] = math_tools.quality_difference(value, parent_value)
    return record


def matrix(torch, io, math_tools, prior_models, scalar_input, scalar_io, models,
           a_inputs, b_inputs, a_result, b_result, modules, data, result, output):
    counts = result["counts"]
    for index, row in enumerate(a_inputs["arms"]):
        output.guard()
        predictor, refs, current, checkpoint_id, image_y, old_y, old_loss, original_arm = prior_models.prepare_arm(
            torch, a_inputs, row, modules, counts)
        require(data["config"] == original_arm["original_metadata"]["speech"]["original_config"], "original speech config")
        cache_row = b_inputs["arms"][index]
        cache = scalar_input.load_arm(cache_row, a_result["records"][index], a_result)
        raw = scalar_io.read_pinned({**cache_row["binary"], "label": row["arm"] + "/tensor_read"})[0]
        h = torch.frombuffer(bytearray(raw[:32768]), dtype=torch.float64).reshape(64, 64)
        z = torch.frombuffer(bytearray(raw[32768:2129920]), dtype=torch.float64).reshape(64, 4096)
        require(io.tensor_bytes(torch, image_y) == raw[2654336:2654848]
                and io.tensor_bytes(torch, old_y) == raw[2654848:2655360], "actual CURRENT to cached TRAIN values")
        old_ids = models.identities(torch, refs)
        old_state = {name: (id(p), p._version, p.requires_grad, p.dtype, p.device) for name, p in refs.items()}
        saved = {name: refs[name].detach().clone() for name in models.EDIT_NAMES}
        arm = {"arm": row["arm"], "original_generation": row["generation"], "checkpoint": checkpoint_id,
               "methods": [], "train_unique_rows": 64, "original_parameter_ids": old_ids}
        result["arms"].append(arm)
        baseline = models.replay(torch, predictor, refs, data, row["generation"], h, modules, counts, output)
        require(io.tensor_bytes(torch, baseline["y"]) == io.tensor_bytes(torch, old_y)
                and io.tensor_bytes(torch, baseline["mse"]) == io.tensor_bytes(torch, old_loss)
                and io.tensor_bytes(torch, baseline["z"]) == io.tensor_bytes(torch, z), "complete original replay bits")
        original_value = models.values(torch, image_y, baseline["y"])
        no_op = {"method": "unchanged", "k": 1., "k_hex": float(1).hex(),
                 **summary(torch, io, math_tools, models, baseline, image_y, original_value)}
        objective, proxy_y, _, _ = models.proxy(torch, torch.tensor(1., dtype=torch.float64), z, data,
                                                image_y, modules["training_models"].terminal, counts)
        no_op["proxy_F"] = float(objective)
        no_op["actual_proxy_Y_max_abs"] = float((baseline["y"] - proxy_y).abs().max())
        arm["methods"].append(no_op)
        step_started, step_cpu = time.monotonic(), time.process_time()
        step = math_tools.derive_train_step(cache["z"], cache["lengths"], output.guard)
        arm["train_step"] = {**step, "wall_seconds": time.monotonic() - step_started,
                             "CPU_seconds": time.process_time() - step_cpu}
        pg_k, training = models.train_scalar(torch, z, data, image_y, modules["training_models"].terminal,
                                              step, counts, output)
        trajectory = training.pop("trajectory")
        training["trajectory_artifact"] = output.new_bytes("PG." + row["arm"] + ".json", io.encode(trajectory), False)
        arm["PG"] = training
        b_arm = b_result["arms"][index]
        require(b_arm["arm"] == row["arm"] and b_arm["generation"] == row["generation"]
                and b_arm["capture_sha256"] == cache_row["binary"]["sha256"], "direct result lineage")
        search = b_arm["search"]
        require(search["resolved"] is True and search["status"] == "GLOBAL_GAP_MET"
                and ratio(search["selected_global_gap_upper_bound"]) <= Fraction(1, 10 ** 12), "original direct global gap")
        direct_q = ratio(search["selected_k"])
        direct_k = float(direct_q)
        require(Fraction(*direct_k.as_integer_ratio()) == direct_q and 0 <= direct_q <= 1, "exact original B selected k")
        arm["stage_B_cost"] = {key: b_arm[key] for key in ("wall_seconds", "CPU_seconds")}
        arm["stage_B_evaluations"] = search["evaluations"]
        for method, k in (("direct_B", direct_k), ("projected_gradient_512", pg_k), ("zero_endpoint", 0.)):
            output.guard()
            candidate = {"method": method, "k": k, "k_hex": k.hex(), "k_ratio": Fraction(*k.as_integer_ratio())}
            arm["methods"].append(candidate)
            edited = False
            try:
                edited = True
                generation, ids = models.install(torch, refs, saved, k, row["generation"], method, counts)
                require(all(ids[name] == old_ids[name] for name in refs if name not in models.EDIT_NAMES),
                        "only two allowed decoder tensors change")
                candidate["generation"] = generation
                candidate["parameter_ids"] = ids
                payload = b"".join(io.tensor_bytes(torch, refs[name]) for name in models.EDIT_NAMES)
                require(len(payload) == 2129920, "complete two-tensor private payload")
                candidate["private_weights"] = output.new_bytes(row["arm"] + "." + method + ".f64le", payload, True)
                candidate["weight_layout"] = [{"name": models.EDIT_NAMES[0], "shape": [4096, 64], "offset": 0,
                    "bytes": 2097152}, {"name": models.EDIT_NAMES[1], "shape": [4096], "offset": 2097152, "bytes": 32768}]
                candidate["parameter_update_norms"] = {
                    name: {"parent_l2": float(torch.linalg.vector_norm(saved[name])),
                           "delta_l2": float(torch.linalg.vector_norm(refs[name] - saved[name]))}
                    for name in models.EDIT_NAMES}
                actual = models.replay(torch, predictor, refs, data, generation, h, modules, counts, output)
                candidate.update(summary(torch, io, math_tools, models, actual, image_y, original_value))
                objective, py, ploss, prec = models.proxy(torch, torch.tensor(k, dtype=torch.float64), z, data,
                    image_y, modules["training_models"].terminal, counts)
                candidate.update(proxy_F=float(objective), actual_proxy_Y_max_abs=float((actual["y"] - py).abs().max()),
                                 actual_proxy_MSE_max_abs=float((actual["mse"] - ploss).abs().max()),
                                 actual_proxy_reconstruction_max_abs=float((actual["reconstruction"] - prec).abs().max()),
                                 actual_z_vs_k_captured_z_max_abs=float((actual["z"] - k * z).abs().max()))
                if method == "projected_gradient_512":
                    arm["PG"]["landmarks"]["512"] = {"k": k, "proxy_F": float(objective)}
                candidate["quality_scope"] = "exact F of observed rounded TRAIN terminal Y; no generalization claim"
                candidate["production_eligible"] = False
            except BaseException as error:
                candidate["evaluation_error"] = {"type": type(error).__name__, "message": str(error)[:768]}
                raise
            finally:
                if edited:
                    try:
                        candidate["tensor_versions_after_restore"] = models.restore(torch, refs, saved, old_ids, old_state, counts)
                        candidate["all_parameter_bytes_restored"] = True
                        restored = models.replay(torch, predictor, refs, data, row["generation"], h, modules, counts, output)
                        require(all(io.tensor_bytes(torch, restored[key]) == io.tensor_bytes(torch, baseline[key])
                                    for key in ("h", "z", "y", "mse", "reconstruction")), "complete restored forward byte identity")
                        counts["restore_replay_batches"] += 8
                        candidate["full_restore_replay_bits_identical"] = True
                        candidate["restore_replay_cost"] = {key: restored[key] for key in ("wall_seconds", "CPU_seconds")}
                    except BaseException as error:
                        candidate["restore_error"] = {"type": type(error).__name__, "message": str(error)[:768]}
                        raise
            output.event("candidate_replayed_and_restored", {"arm": row["arm"], "method": method,
                "quality": candidate["quality_vs_parent"]["decision"], "full_restore_replay_bits_identical": True})
        require({name: io.tensor_identity(torch, p) for name, p in prior_models.flat_state(
            torch, current, row["architecture"]).items()} == row["all_parameter_identities"], "entire loaded CURRENT unchanged")
        arm["all_original_CURRENT_tensors_unchanged"] = True
        arm["all_methods_complete"] = True
        output.event("arm_complete", {"arm": row["arm"], "methods": 4, "restores": 3})
        del predictor, refs, current, cache, raw, h, z, saved, baseline, actual, restored, payload
        gc.collect()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    raw_protocol = Path(args.protocol).read_bytes()
    require(hashlib.sha256(raw_protocol).hexdigest() == args.protocol_sha256, "protocol SHA")
    protocol = json.loads(raw_protocol)
    here = Path(__file__).resolve().parent
    require(protocol["schema"] == "hepta.ndu.speech-stage-c-protocol.v1"
            and str(here) == protocol["expected_task_directory"]
            and args.output == protocol["expected_output_directory"], "fixed C input/output locations")
    pins = {row["file"]: row for row in protocol["sources"]}
    own = {name: hashlib.sha256(checked(here / name, pin)).hexdigest() for name, pin in pins.items()}
    loaded = {}
    for name in ("capture_io", "capture_models", "capture_sources", "scalar_arithmetic",
                 "scalar_io", "scalar_input", "edit_scalar_math", "edit_model"):
        loaded[name] = load(name, here, pins)
    io, smath, sio = loaded["capture_io"], loaded["edit_scalar_math"], loaded["scalar_io"]
    a_inputs = json.loads(checked(here / "STAGE_A_INPUTS.json", protocol["stage_A_inputs_copy"]))
    b_inputs = json.loads(checked(here / "STAGE_B_INPUTS.json", protocol["stage_B_inputs_copy"]))
    started, cpu = time.monotonic(), time.process_time()
    output = io.Output(args.output, started)
    counters = {k: 0 for k in ("checkpoint_load_attempts", "checkpoint_loads_completed", "speech_model_constructions",
        "predictor_attempts", "predictor_completed", "proxy_tanh", "scalar_autograd_attempts", "scalar_autograd_completed",
        "parameter_edit_attempts", "parameter_edits_completed", "restore_attempts", "restores_completed", "restore_replay_batches")}
    result = {"schema": "hepta.ndu.speech-stage-c-result.v1", "status": "FAILED_OR_PARTIAL", "execution_completed": False,
              "protocol_sha256": args.protocol_sha256, "source_hashes": own, "counts": counters, "arms": [],
              "original_checkpoint_files_written": 0, "model_parameter_backward_calls": 0,
              "image_forwards": 0, "new_samples": 0, "validation_test_read_or_selected": False, "production_eligible": False}
    def expired(signum, frame):
        raise TimeoutError("stage C fixed 150-second deadline")
    b_original = None
    signal.signal(signal.SIGALRM, expired)
    signal.alarm(150)
    try:
        require(platform.python_version() == a_inputs["interpreter"]["expected_python"]
                and Path(sys.executable).resolve() == Path(a_inputs["interpreter"]["resolved_path"])
                and sys.byteorder == "little", "original Python profile")
        result["cgroup_before"] = io.cgroup_observation()
        result["identities_before"] = sio.inventory(b_inputs["read_only_inputs"])
        b_original = sio.read_pinned(protocol["stage_B_result"])[0]
        b_protocol_original = sio.read_pinned(protocol["stage_B_protocol"])[0]
        b_result = json.loads(b_original)
        require(b_result["status"] == "COMPLETED_ALL_FOUR_GLOBAL_GAPS" and b_result["all_four_resolved"] is True
                and b_result["all_before_after_identities_pass"] is True and b_result["execution_completed"] is True,
                "complete original B result")
        require(b_result["inputs_sha256"] == protocol["stage_B_inputs_copy"]["sha256"], "B inputs binding")
        require(b_result["protocol_sha256"] == protocol["stage_B_protocol"]["sha256"], "B protocol binding")
        a_result = loaded["scalar_input"].validate_stage_a(b_inputs)
        require(protocol["stage_A_inputs_copy"]["sha256"] == b_inputs["stage_A_inputs"]["sha256"], "A input copy identity")
        import torch
        require(str(torch.__version__) == a_inputs["interpreter"]["expected_torch"] and torch.version.cuda is None,
                "original CPU Torch")
        torch.set_num_threads(1); torch.set_num_interop_threads(1); torch.set_grad_enabled(False)
        result["runtime"] = {"python": platform.python_version(), "torch": str(torch.__version__), "threads": 1, "interop_threads": 1}
        modules, result["original_module_identities"] = loaded["capture_sources"].import_originals(a_inputs)
        data = loaded["capture_models"].prepared_train(torch, a_inputs)
        matrix(torch, io, smath, loaded["capture_models"], loaded["scalar_input"], sio, loaded["edit_model"],
               a_inputs, b_inputs, a_result, b_result, modules, data, result, output)
        require(counters == {"checkpoint_load_attempts": 4, "checkpoint_loads_completed": 4, "speech_model_constructions": 4,
            "predictor_attempts": 224, "predictor_completed": 224, "proxy_tanh": 2064,
            "scalar_autograd_attempts": 2048, "scalar_autograd_completed": 2048,
            "parameter_edit_attempts": 12, "parameter_edits_completed": 12, "restore_attempts": 12,
            "restores_completed": 12, "restore_replay_batches": 96}, "complete fixed C matrix counts")
        result["matrix_completed"] = True
    except BaseException as error:
        result["error"] = {"type": type(error).__name__, "message": str(error)[:1024]}
    finally:
        signal.alarm(0)
        try:
            result["identities_after"] = sio.inventory(b_inputs["read_only_inputs"])
            require(result.get("identities_before") == result["identities_after"], "all 66 original identities unchanged")
            require(sio.read_pinned(protocol["stage_B_result"])[0] == b_original, "B result unchanged")
            require(sio.read_pinned(protocol["stage_B_protocol"])[0] == b_protocol_original, "B protocol unchanged")
            require(Path(args.protocol).read_bytes() == raw_protocol, "protocol unchanged")
            for name, pin in pins.items():
                checked(here / name, pin)
            checked(here / "STAGE_A_INPUTS.json", protocol["stage_A_inputs_copy"])
            checked(here / "STAGE_B_INPUTS.json", protocol["stage_B_inputs_copy"])
            result["cgroup_terminal"] = io.cgroup_observation()
            result["all_before_after_identities_pass"] = True
        except BaseException as error:
            result["postcheck_error"] = {"type": type(error).__name__, "message": str(error)[:1024]}
        result["execution_completed"] = bool(result.get("matrix_completed") and result.get("all_before_after_identities_pass")
                                               and "error" not in result and "postcheck_error" not in result)
        if result["execution_completed"]:
            result["status"] = "COMPLETED_FOUR_CHECKPOINT_PARAMETER_COMPARISONS"
        result.update(wall_seconds=time.monotonic() - started, CPU_seconds=time.process_time() - cpu,
                      private_output_bytes=output.private_bytes, public_progress_records=output.events)
        output.close()
        receipt = output.new_bytes("RESULT.public.json", io.encode(serial(result)), False)
        print(json.dumps({"status": result["status"], "execution_completed": result["execution_completed"], "result": receipt}))
    return 0 if result["execution_completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
