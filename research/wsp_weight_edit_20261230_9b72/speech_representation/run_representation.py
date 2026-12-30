"""Frozen actual-CURRENT/cache representation audit; no Predictor, training or edits."""
import argparse
from fractions import Fraction
import gc
import hashlib
import io as bytes_io
import json
from pathlib import Path
import platform
import signal
import struct
import sys
import time
import types


ORDER = ["capture_io", "capture_models", "scalar_arithmetic", "scalar_io", "scalar_input", "edit_scalar_math", "representation_math"]


def require(value, message):
    if not value:
        raise ValueError(message)


def checked(path, expected):
    require(path.resolve() == path and path.is_file() and path.stat().st_size <= 4 * 1024 ** 2, "bounded fixed source")
    raw = path.read_bytes()
    require(len(raw) == expected["bytes"] and hashlib.sha256(raw).hexdigest() == expected["sha256"], "fixed own source identity")
    return raw


def load(here, declarations):
    modules = {}
    for name in ORDER:
        require(name not in sys.modules, "fresh fixed helper")
        raw = checked(here / (name + ".py"), declarations[name + ".py"])
        module = types.ModuleType(name)
        module.__file__ = str(here / (name + ".py"))
        sys.modules[name] = module
        exec(compile(raw, module.__file__, "exec"), module.__dict__)
        modules[name] = module
    return modules


def serial(value):
    if isinstance(value, Fraction):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {str(key): serial(v) for key, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(v) for v in value]
    return value


def matrix(torch, modules, a_inputs, b_inputs, a_result, c_result, output, result):
    io, source, scalar, numeric = (modules[name] for name in ("capture_io", "scalar_input", "edit_scalar_math", "representation_math"))
    counts = result["counts"]
    require([a["arm"] for a in a_inputs["arms"]] == [a["arm"] for a in c_result["arms"]]
            == list(source.ARMS), "fixed four original arms")
    for index, row in enumerate(a_inputs["arms"]):
        output.guard()
        raw_current, identity = io.read_original(a_inputs, row["checkpoint"])
        counts["checkpoint_loads"] += 1
        current = torch.load(bytes_io.BytesIO(raw_current), weights_only=True, map_location="cpu")
        refs = modules["capture_models"].flat_state(torch, current, row["architecture"])
        ids = {name: io.tensor_identity(torch, value) for name, value in refs.items()}
        versions = {name: (id(value), value._version) for name, value in refs.items()}
        require(ids == row["all_parameter_identities"] and current["generation"] == row["generation"], "actual CURRENT complete identity")
        c_arm = c_result["arms"][index]
        require(c_arm["original_generation"] == current["generation"]
                and {key: c_arm["checkpoint"][key] for key in ("bytes", "sha256")} == io.pin(raw_current), "same C CURRENT")
        declared, a_record = b_inputs["arms"][index], a_result["records"][index]
        validated = source.load_arm(declared, a_record, a_result)
        del validated
        raw_cache = modules["scalar_io"].read_pinned({**declared["binary"], "label": row["arm"] + "/cached_A"})[0]
        counts["capture_loads"] += 1
        h = torch.frombuffer(bytearray(raw_cache[:32768]), dtype=torch.float64).reshape(64, 64)
        z = torch.frombuffer(bytearray(raw_cache[32768:2129920]), dtype=torch.float64).reshape(64, 4096)
        original_source = torch.frombuffer(bytearray(raw_cache[2129920:2654208]), dtype=torch.int16).reshape(64, 4096).double().div(32768.)
        target = original_source.clone()
        lengths = torch.tensor(struct.unpack("<64H", raw_cache[2654208:2654336]), dtype=torch.int64)
        image_y = torch.frombuffer(bytearray(raw_cache[2654336:2654848]), dtype=torch.float64)
        frozen_data = {"source": io.tensor_identity(torch, original_source), "target": io.tensor_identity(torch, target),
                       "lengths": io.tensor_identity(torch, lengths)}
        require({"speech." + key: value for key, value in frozen_data.items()} == a_result["normalized_TRAIN_identities"],
                "same original source equals target and valid lengths")
        c_methods = {m["method"]: m for m in c_arm["methods"]}
        baseline = c_methods["unchanged"]
        require(io.tensor_identity(torch, h) == baseline["h"] == a_record["h"]
                and io.tensor_identity(torch, z) == baseline["z"] == a_record["z"], "actual A/C h and z bits")
        reconstructed = []
        for start in range(0, 64, 8):
            counts["cached_Tanh_batches"] += 1
            reconstructed.append(torch.tanh(z[start:start + 8]))
        original = torch.cat(reconstructed)
        require(io.tensor_identity(torch, original) == baseline["reconstruction"], "cached Tanh exactly reproduces C full-model output")
        weight, bias = refs["speech.stem.input_projection.weight"], refs["speech.stem.input_projection.bias"]
        head = refs.get("speech.context_head.linear.weight")
        arm = {"arm": row["arm"], "original_generation": row["generation"], "checkpoint": identity,
               "capture": declared["binary"], "baseline_full_model_bits_verified": True, "methods": []}
        result["arms"].append(arm)
        arm["representation"] = numeric.representation_statistics(torch, h, head, weight, counts)
        certificate, arm["exact_kernel_witness"] = numeric.exact_kernel_certificate(torch, weight, bias, counts, output.guard)
        witness_raw = io.encode(serial(certificate))
        require(output.private_bytes + len(witness_raw) <= 4 * 1024 ** 2, "four MiB private certificate cap")
        arm["exact_kernel_witness_file"] = output.new_bytes("KERNEL." + row["arm"] + ".json", witness_raw, True)
        candidates, arm["interface"] = numeric.interface_outputs(torch, weight, original_source, original, lengths, counts, output.guard)
        terminal = {}
        for method in numeric.METHODS:
            output.guard()
            value = candidates[method]
            ys, losses = numeric.terminal(torch, value, target, lengths, counts)
            counts["quality_evaluations"] += 1
            objective = scalar.rounded_y_value(struct.unpack("<64Q", io.tensor_bytes(torch, image_y)),
                                               struct.unpack("<64Q", io.tensor_bytes(torch, ys)))
            record = {"method": method, "reconstruction": io.tensor_identity(torch, value),
                      "MSE_identity": io.tensor_identity(torch, losses), "Y_identity": io.tensor_identity(torch, ys),
                      "MSE": losses.tolist(), "Y": ys.tolist(), "mean_MSE": float(losses.mean()), "mean_Y": float(ys.mean()),
                      "rounded_terminal_objective": objective, "quality_vs_original": scalar.quality_difference(objective, terminal["original_cached"][2]) if terminal else None,
                      "scope": "fixed exposed TRAIN self-reconstruction; source-information reuse, not weight learning"}
            arm["methods"].append(record)
            terminal[method] = (ys, losses, objective)
            if method in ("original_cached", "zero_output"):
                reference = baseline if method == "original_cached" else c_methods["zero_endpoint"]
                require(record["MSE_identity"] == reference["MSE_identity"] and record["Y_identity"] == reference["Y_identity"],
                        "original/zero exact C observed terminal bits")
        arm["energy_decomposition"] = numeric.energy_decomposition(torch, original_source, original, lengths, terminal["original_cached"][1])
        controls = []
        for candidate, parent in (("original_kernel_interface", "original_cached"), ("zero_kernel_interface", "zero_output")):
            diff = terminal[candidate][1] - terminal[parent][1]
            controls.append({"candidate": candidate, "parent": parent, "max_MSE_increase": float(diff.max()),
                             "all_rows_MSE_nondegrading_within_fixed_tolerance": bool((diff <= numeric.TOL).all()),
                             "rounded_NDU_difference": scalar.quality_difference(terminal[candidate][2], terminal[parent][2])})
        arm["numerical_interface_controls"] = controls
        require(bool((terminal["identity_source"][1] == 0).all()), "mandatory identity-source zero MSE")
        arm["identity_source_MSE_exact_zero"] = True
        arm["all_projection_controls_pass"] = all(c["all_rows_MSE_nondegrading_within_fixed_tolerance"] for c in controls)
        require({name: io.tensor_identity(torch, value) for name, value in refs.items()} == ids
                and {name: (id(value), value._version) for name, value in refs.items()} == versions,
                "all actual parameter objects/versions/bytes unchanged")
        require({"source": io.tensor_identity(torch, original_source), "target": io.tensor_identity(torch, target),
                 "lengths": io.tensor_identity(torch, lengths)} == frozen_data, "original data bytes unchanged")
        require(io.read_original(a_inputs, row["checkpoint"])[0] == raw_current
                and modules["scalar_io"].read_pinned({**declared["binary"], "label": row["arm"] + "/cached_A_after"})[0] == raw_cache,
                "original checkpoint/capture files unchanged")
        arm["all_originals_unchanged"] = True
        output.event("arm_complete", {"arm": row["arm"], "counts": counts.copy(), "all_projection_controls_pass": arm["all_projection_controls_pass"]})
        del current, refs, raw_current, raw_cache, h, z, candidates, original, reconstructed, target, original_source
        gc.collect()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    require(Path(args.protocol) == here / "PROTOCOL.declared.public.json", "fixed local protocol location")
    raw_protocol = Path(args.protocol).read_bytes()
    require(hashlib.sha256(raw_protocol).hexdigest() == args.protocol_sha256 and len(raw_protocol) < 65536, "frozen protocol")
    protocol = json.loads(raw_protocol)
    require(protocol["schema"] == "hepta.speech-representation-audit.protocol.v1"
            and protocol["expected_task_directory"] == str(here)
            and protocol["expected_output_directory"] == args.output == str(here / "output"), "fixed isolated task")
    require(set(protocol["sources"]) == {name + ".py" for name in ORDER} | {"run_representation.py"}, "complete helper set")
    for name, pin in protocol["sources"].items():
        checked(here / name, pin)
    modules = load(here, protocol["sources"])
    io, sio = modules["capture_io"], modules["scalar_io"]
    a_raw = checked(here / "STAGE_A_INPUTS.json", protocol["stage_A_inputs_copy"])
    b_raw = checked(here / "STAGE_B_INPUTS.json", protocol["stage_B_inputs_copy"])
    a_inputs, b_inputs = json.loads(a_raw), json.loads(b_raw)
    c_raw = sio.read_pinned({**protocol["stage_C_result"], "label": "original_C_result"})[0]
    c_protocol_raw = sio.read_pinned({**protocol["stage_C_protocol"], "label": "original_C_protocol"})[0]
    c_result, c_protocol = json.loads(c_raw), json.loads(c_protocol_raw)
    require(c_result["status"] == "COMPLETED_FOUR_CHECKPOINT_PARAMETER_COMPARISONS" and c_result["execution_completed"] is True
            and c_result["all_before_after_identities_pass"] is True and c_result["protocol_sha256"] == io.pin(c_protocol_raw)["sha256"],
            "complete original C")
    require(all({key: c_protocol[name][key] for key in ("bytes", "sha256")} == io.pin(raw)
                for name, raw in (("stage_A_inputs_copy", a_raw), ("stage_B_inputs_copy", b_raw))), "same A/B declarations as C")
    started, cpu = time.monotonic(), time.process_time()
    class Output(io.Output):
        def guard(self):
            require(time.monotonic() - self.started < 180, "fixed 180-second deadline")
    output = Output(args.output, started)
    counts = {name: 0 for name in ("checkpoint_loads", "capture_loads", "cached_Tanh_batches", "frame_projection_SVDs",
                                   "hidden_SVDs", "context_SVDs", "exact_kernel_certificates", "floating_pair_projection_calls",
                                   "terminal_batches", "quality_evaluations")}
    result = {"schema": "hepta.speech-representation-audit.result.v1", "status": "FAILED_OR_PARTIAL", "execution_completed": False,
              "matrix_completed": False, "all_before_after_identities_pass": False, "protocol_sha256": args.protocol_sha256,
              "source_commit": a_inputs["upstream_commit"], "stage_C_result": io.pin(c_raw), "counts": counts, "arms": [],
              "new_Predictor_calls": 0, "gradient_calls": 0, "parameter_writes": 0, "original_checkpoint_files_written": 0,
              "new_samples": 0, "validation_or_test_used": False, "production_eligible": False, "weight_learning_claimed": False,
              "self_reconstruction_source_equals_target": True}
    def expired(_signal, _frame):
        raise TimeoutError("fixed representation analysis deadline")
    signal.signal(signal.SIGALRM, expired)
    signal.alarm(180)
    try:
        result["cgroup_before"] = io.cgroup_observation()
        result["identities_before"] = sio.inventory(b_inputs["read_only_inputs"])
        a_result = modules["scalar_input"].validate_stage_a(b_inputs)
        require(platform.python_version() == a_inputs["interpreter"]["expected_python"]
                and Path(sys.executable).resolve() == Path(a_inputs["interpreter"]["resolved_path"])
                and sys.byteorder == "little", "original runtime")
        import torch
        require(torch.__version__ == a_inputs["interpreter"]["expected_torch"] == "2.9.1+cpu" and torch.version.cuda is None,
                "original CPU Torch")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.set_grad_enabled(False)
        rng_before = torch.get_rng_state().clone()
        result["runtime"] = {"python": platform.python_version(), "torch": str(torch.__version__), "threads": 1, "interop_threads": 1}
        matrix(torch, modules, a_inputs, b_inputs, a_result, c_result, output, result)
        require(torch.equal(torch.get_rng_state(), rng_before), "global Torch RNG unchanged")
        result["global_Torch_RNG_unchanged"] = True
        require({key: value for key, value in counts.items() if key != "frame_projection_SVDs"} == {
            "checkpoint_loads": 4, "capture_loads": 4, "cached_Tanh_batches": 32, "hidden_SVDs": 4, "context_SVDs": 2,
            "exact_kernel_certificates": 4, "floating_pair_projection_calls": 4, "terminal_batches": 160, "quality_evaluations": 20}
            and 4 <= counts["frame_projection_SVDs"] <= 256, "fixed completed matrix and SVD cap")
        result["all_projection_controls_pass"] = all(arm["all_projection_controls_pass"] for arm in result["arms"])
        result["matrix_completed"] = True
    except BaseException as error:
        result["error"] = {"type": type(error).__name__, "message": str(error)[:1024]}
    finally:
        signal.alarm(0)
        try:
            result["identities_after"] = sio.inventory(b_inputs["read_only_inputs"])
            require(result.get("identities_before") == result["identities_after"], "all original 66 identities unchanged")
            require(sio.read_pinned({**protocol["stage_C_result"], "label": "C_after"})[0] == c_raw
                    and sio.read_pinned({**protocol["stage_C_protocol"], "label": "C_protocol_after"})[0] == c_protocol_raw,
                    "original C result/protocol unchanged")
            require(Path(args.protocol).read_bytes() == raw_protocol, "protocol unchanged")
            for name, pin in protocol["sources"].items():
                checked(here / name, pin)
            checked(here / "STAGE_A_INPUTS.json", protocol["stage_A_inputs_copy"])
            checked(here / "STAGE_B_INPUTS.json", protocol["stage_B_inputs_copy"])
            result["cgroup_terminal"] = io.cgroup_observation()
            result["all_before_after_identities_pass"] = True
        except BaseException as error:
            result["postcheck_error"] = {"type": type(error).__name__, "message": str(error)[:1024]}
    result["execution_completed"] = bool(result["matrix_completed"] and result["all_before_after_identities_pass"]
                                         and "error" not in result and "postcheck_error" not in result)
    if result["execution_completed"]:
        result["status"] = "COMPLETED_FIXED_FIVE_REPRESENTATION_CONTROLS"
    result.update(wall_seconds=time.monotonic() - started, CPU_seconds=time.process_time() - cpu,
                  private_output_bytes=output.private_bytes, public_progress_records=output.events)
    output.close()
    receipt = output.new_bytes("RESULT.public.json", io.encode(serial(result)), False)
    print(json.dumps({"status": result["status"], "result": receipt, "counts": counts}, sort_keys=True))
    return 0 if result["execution_completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
