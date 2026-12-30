"""Stage A only: fixed TRAIN capture; no search, gradients or parameter edit."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import signal
import sys
import time
import types


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checked_bytes(path, sha, size=None):
    path = Path(path)
    require(path.resolve() == path and path.is_file() and path.stat().st_size <= 1024 ** 2,
            "bounded regular own source/protocol path")
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == sha and (size is None or len(raw) == size),
            "own source/protocol byte identity")
    return raw


def load_helper(name, here, pin):
    require(name not in sys.modules, "fresh own helper namespace")
    path = here / pin["file"]
    raw = checked_bytes(path, pin["sha256"], pin["bytes"])
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def timeout_handler(signum, frame):
    raise TimeoutError("stage A fixed 150-second deadline")


def save_capture(torch, io_tools, output, arm, generation, checkpoint, data, captures,
                 image_y, baseline, domain, protocol_sha):
    payloads = (
        ("h", "f64le", [64, 64], io_tools.tensor_bytes(torch, captures["h"])),
        ("z", "f64le", [64, 4096], io_tools.tensor_bytes(torch, captures["z"])),
        ("targets", "i16le", [64, 4096], data["pcm_bytes"]),
        ("lengths", "u16le", [64], data["u16_lengths"]),
        ("image_y", "f64le", [64], io_tools.tensor_bytes(torch, image_y)),
        ("speech_y", "f64le", [64], io_tools.tensor_bytes(torch, captures["speech_y"])),
    )
    fields, offset = [], 0
    for name, dtype, shape, raw in payloads:
        fields.append({"name": name, "dtype": dtype, "shape": shape, "offset": offset,
                       "order": "C", **io_tools.pin(raw)})
        offset += len(raw)
    require(offset == 2655360 and [f["offset"] for f in fields]
            == [0, 32768, 2129920, 2654208, 2654336, 2654848], "fixed six-field little-endian layout")
    binary = output.new_bytes("CAPTURE." + arm + ".bin", b"".join(x[3] for x in payloads), True)
    manifest = {"schema": "hepta.ndu.speech-train-stage-a-private-capture.v1",
                "arm": arm, "original_generation": generation,
                "protocol_sha256": protocol_sha, "binary": binary, "fields": fields,
                "checkpoint": checkpoint, "source_rows": list(data["rows"]),
                "normalized_input_identities": data["identities"],
                "target_meaning": "original signed int16 PCM / 32768; original F32 then F64 normalization verified",
                "length_meaning": "valid prefix counts from fixed original u32 input, exactly recoded u16",
                "image_y_meaning": "original same-checkpoint TRAIN image values, no new image forward",
                "speech_y_meaning": "actual unchanged predictor TRAIN output through original terminal function",
                "baseline_pass": baseline["passed"], "exact_A64_domain_pass": domain["all_valid_pass"],
                "global_completion_requires_bound_public_RESULT": True,
                "full_run_post_identity_pending_at_cache_write": True,
                "no_weight_tensor_or_candidate_in_capture": True}
    metadata = output.new_bytes("CAPTURE." + arm + ".manifest.json", io_tools.encode(manifest), True)
    return {"binary": binary, "private_manifest": metadata, "field_count": 6,
            "complete_binary_bytes": offset, "all_raw_fields_remain_private": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    raw_protocol = checked_bytes(args.protocol, args.protocol_sha256)
    protocol = json.loads(raw_protocol)
    require(protocol["schema"] == "hepta.ndu.speech-train-capture-stage-a-protocol.v1"
            and str(here) == protocol["expected_task_directory"]
            and args.output == protocol["expected_output_directory"], "fixed stage A location and protocol")
    pins = {r["file"]: r for r in protocol["sources"]}
    require(set(pins) == {"capture_train.py", "capture_io.py", "capture_math.py",
                          "capture_sources.py", "capture_models.py"}, "five own source modules")
    before = {name: {"bytes": p["bytes"], "sha256": p["sha256"]} for name, p in pins.items()}
    for name, p in pins.items():
        checked_bytes(here / name, p["sha256"], p["bytes"])
    io_tools = load_helper("capture_io", here, pins["capture_io.py"])
    math_tools = load_helper("capture_math", here, pins["capture_math.py"])
    source_tools = load_helper("capture_sources", here, pins["capture_sources.py"])
    model_tools = load_helper("capture_models", here, pins["capture_models.py"])
    inputs_pin = protocol["inputs_declaration"]
    raw_inputs = checked_bytes(here / inputs_pin["file"], inputs_pin["sha256"], inputs_pin["bytes"])
    inputs = json.loads(raw_inputs)
    method_pin = protocol["method_and_scope"]
    raw_method = checked_bytes(here / method_pin["file"], method_pin["sha256"], method_pin["bytes"])
    require(inputs["schema"] == "hepta.ndu.speech-train-stage-a-inputs.v1"
            and [r["arm"] for r in inputs["arms"]]
            == ["original_mean", "original_ndu", "context_mean", "context_ndu"], "four fixed arm order")
    started, cpu_started = time.monotonic(), time.process_time()
    output = io_tools.Output(args.output, started)
    result = {"schema": "hepta.ndu.speech-train-stage-a-result.v1", "status": "FAILED_OR_PARTIAL",
              "execution_completed": False, "protocol_sha256": args.protocol_sha256,
              "inputs_declaration_sha256": inputs_pin["sha256"], "source_identities_before": before,
              "checkpoint_load_attempts": 0, "checkpoint_loads_completed": 0,
              "speech_model_constructions": 0, "predictor_attempts": 0, "predictor_completed": 0,
              "image_model_constructions": 0, "image_forwards": 0, "extra_Tanh_evaluations": 0,
              "model_backwards": 0, "solver_or_root_calls": 0, "optimizer_steps": 0,
              "edited_parameters": 0, "candidate_files": 0, "weights_saved": 0,
              "new_samples": 0, "validation_or_test_used": False, "records": [],
              "scope": "same four original checkpoints on already-seen TRAIN; captured-z eligibility only"}
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(150)
    try:
        require(sys.byteorder == "little" and platform.python_version() == inputs["interpreter"]["expected_python"]
                and Path(sys.executable).resolve() == Path(inputs["interpreter"]["resolved_path"]),
                "fixed original little-endian Python")
        result["cgroup_before"] = io_tools.cgroup_observation()
        result["original_identities_before"] = io_tools.inventory(inputs)
        source_freeze = io_tools.load_json(inputs, inputs["source_freeze"])
        require(source_freeze["files"] == inputs["source_files"] and len(inputs["source_files"]) == 33,
                "complete original source-freeze chain")
        artifact = io_tools.load_json(inputs, inputs["artifact_manifest"])
        require(artifact["passed"] is True and artifact["private_pending_names"] == []
                and artifact["private_unlisted_names"] == [], "original completed artifact manifest")
        for row in inputs["arms"]:
            for key, volume in (("checkpoint", "private"), ("arm_record", "public")):
                p = row[key]
                require(artifact["archives"][volume]["members"][p["relative_path"]]
                        == {k: p[k] for k in ("bytes", "sha256")}, "actual checkpoint/ARM archive binding")
        import torch
        require(str(torch.__version__) == inputs["interpreter"]["expected_torch"]
                and torch.version.cuda is None, "fixed original CPU Torch")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.set_grad_enabled(False)
        result["runtime"] = {"python": platform.python_version(), "torch": str(torch.__version__),
                             "threads": torch.get_num_threads(), "interop_threads": torch.get_num_interop_threads(),
                             "cuda_build": torch.version.cuda, "grad_enabled": torch.is_grad_enabled(),
                             "inference_mode": torch.is_inference_mode_enabled()}
        modules, result["original_source_imports"] = source_tools.import_originals(inputs)
        data = model_tools.prepared_train(torch, inputs)
        result["normalized_TRAIN_identities"] = data["identities"]
        for row in inputs["arms"]:
            output.guard()
            predictor, refs, current, checkpoint_id, image_y, old_y, old_loss, arm = model_tools.prepare_arm(
                torch, inputs, row, modules, result)
            require(data["config"] == arm["original_metadata"]["speech"]["original_config"],
                    "actual speech config equals original accepted-model metadata")
            captures = model_tools.capture(torch, predictor, refs, data, row["generation"], modules, result, output)
            y_error = float((captures["speech_y"] - old_y).abs().max())
            loss_error = float((captures["speech_mse"] - old_loss).abs().max())
            baseline = {"absolute_tolerance": 2e-12, "Y_max_absolute_error": y_error,
                        "MSE_max_absolute_error": loss_error,
                        "Y_bits_identical": io_tools.tensor_bytes(torch, captures["speech_y"]) == io_tools.tensor_bytes(torch, old_y),
                        "MSE_bits_identical": io_tools.tensor_bytes(torch, captures["speech_mse"]) == io_tools.tensor_bytes(torch, old_loss),
                        "passed": y_error <= 2e-12 and loss_error <= 2e-12}
            domain = math_tools.check_domain(captures["z"], data["lengths"], output.guard)
            require({k: io_tools.tensor_identity(torch, v) for k, v in model_tools.flat_state(
                torch, current, row["architecture"]).items()} == row["all_parameter_identities"],
                "all stored image and speech checkpoint tensors unchanged")
            retained = save_capture(torch, io_tools, output, row["arm"], row["generation"], checkpoint_id,
                                    data, captures, image_y, baseline, domain, args.protocol_sha256)
            record = {"arm": row["arm"], "generation": row["generation"], "architecture": row["architecture"],
                      "checkpoint": checkpoint_id, "all_parameter_tensor_identities_verified": len(row["all_parameter_identities"]),
                      "baseline": baseline, "exact_domain": domain, "capture": retained,
                      "batches": captures["batches"], "h": io_tools.tensor_identity(torch, captures["h"]),
                      "z": io_tools.tensor_identity(torch, captures["z"]),
                      "image_y": io_tools.tensor_identity(torch, image_y),
                      "actual_speech_y": io_tools.tensor_identity(torch, captures["speech_y"]),
                      "actual_speech_MSE": io_tools.tensor_identity(torch, captures["speech_mse"])}
            result["records"].append(record)
            output.event("arm_capture_complete", {"arm": row["arm"], "baseline_pass": baseline["passed"],
                                                   "exact_A64_domain_pass": domain["all_valid_pass"], "capture": retained})
            require(baseline["passed"], "original TRAIN baseline exceeds unchanged 2e-12 gate")
            del predictor, refs, current, captures, image_y, old_y, old_loss, arm
            model_tools.gc.collect()
        require(result["checkpoint_load_attempts"] == result["checkpoint_loads_completed"] == 4
                and result["predictor_attempts"] == result["predictor_completed"] == 32
                and len(result["records"]) == 4, "complete four-checkpoint/32-batch matrix")
        result["all_arms_exact_A64_domain_pass"] = all(r["exact_domain"]["all_valid_pass"] for r in result["records"])
        result["valid_coordinates_checked"] = sum(r["exact_domain"]["valid_coordinates"] for r in result["records"])
        require(result["valid_coordinates_checked"] <= 1048576, "fixed exact scalar-domain budget")
        result["capture_matrix_completed"] = True
    except BaseException as error:
        result["error_type"], result["error"] = type(error).__name__, str(error)[:768]
    finally:
        signal.alarm(0)
        try:
            result["original_identities_after"] = io_tools.inventory(inputs)
            require(result.get("original_identities_before") == result["original_identities_after"],
                    "all original input identities unchanged")
            require(checked_bytes(args.protocol, args.protocol_sha256) == raw_protocol
                    and checked_bytes(here / inputs_pin["file"], inputs_pin["sha256"], inputs_pin["bytes"]) == raw_inputs,
                    "protocol/input declaration unchanged")
            require(checked_bytes(here / method_pin["file"], method_pin["sha256"], method_pin["bytes"]) == raw_method,
                    "predeclared method and scope unchanged")
            for name, p in pins.items():
                checked_bytes(here / name, p["sha256"], p["bytes"])
            result["source_identities_after"] = before
            result["cgroup_terminal"] = io_tools.cgroup_observation()
            result["all_before_after_identities_pass"] = True
        except BaseException as error:
            result["postcheck_error_type"], result["postcheck_error"] = type(error).__name__, str(error)[:768]
        result["execution_completed"] = bool(result.get("capture_matrix_completed")
            and result.get("all_before_after_identities_pass") and "error_type" not in result)
        if result["execution_completed"]:
            result["status"] = ("COMPLETED_CAPTURE_ALL_A64_DOMAINS_PASS" if result["all_arms_exact_A64_domain_pass"]
                                else "COMPLETED_CAPTURE_WITH_DOMAIN_REJECTION")
        result.update(wall_seconds=time.monotonic() - started, CPU_seconds=time.process_time() - cpu_started,
                      public_progress_records=output.events, private_output_bytes=output.private_bytes,
                      original_files_modified=False, raw_captures_or_targets_published=False)
        output.close()
        identity = output.new_bytes("RESULT.public.json", io_tools.encode(result), False)
        print(json.dumps({"status": result["status"], "execution_completed": result["execution_completed"],
                          "completed_predictors": result["predictor_completed"], "result": identity}, sort_keys=True))
    return 0 if result["execution_completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
