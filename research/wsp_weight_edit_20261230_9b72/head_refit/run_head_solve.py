"""TRAIN-only host fit: four read-only CURRENTs and 24 frozen full payloads.

No Predictor construction or call and no editable value-head self-score.
A separate replay consumes only the subsequently frozen candidate manifest.
"""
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

ORDER = ("capture_io", "capture_models", "scalar_arithmetic", "scalar_io", "scalar_input", "ridge_math")
METHODS = ("zero", "constant", "direct", "GD128", "GD512", "permuted")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def checked(path, pin):
    require(path.is_absolute() and path.resolve() == path and path.is_file()
            and path.stat().st_size == pin["bytes"] <= 4 * 1024 ** 2, "bounded reviewed source")
    raw = path.read_bytes()
    require(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"], "fixed reviewed source identity")
    return raw


def load(here, pins):
    result = {}
    for name in ORDER:
        require(name not in sys.modules, "fresh helper namespace")
        raw = checked(here / (name + ".py"), pins[name + ".py"])
        module = types.ModuleType(name); module.__file__ = str(here / (name + ".py"))
        sys.modules[name] = module
        exec(compile(raw, module.__file__, "exec"), module.__dict__)
        result[name] = module
    return result


def matrix(torch, modules, a_inputs, b_inputs, a_result, c_result, output, result):
    io, source, numeric = modules["capture_io"], modules["scalar_input"], modules["ridge_math"]
    counts = result["counts"]
    require([r["arm"] for r in a_inputs["arms"]] == list(source.ARMS) == [r["arm"] for r in c_result["arms"]], "same four CURRENTs")
    for index, row in enumerate(a_inputs["arms"]):
        output.guard()
        arm_started, arm_cpu = time.monotonic(), time.process_time()
        raw_current, checkpoint_identity = io.read_original(a_inputs, row["checkpoint"])
        counts["checkpoint_loads"] += 1
        current = torch.load(bytes_io.BytesIO(raw_current), weights_only=True, map_location="cpu")
        refs = modules["capture_models"].flat_state(torch, current, row["architecture"])
        identities = {name: io.tensor_identity(torch, value) for name, value in refs.items()}
        versions = {name: (id(value), value._version) for name, value in refs.items()}
        require(identities == row["all_parameter_identities"] and current["generation"] == row["generation"], "actual complete CURRENT identity")
        c_arm = c_result["arms"][index]
        require(c_arm["original_generation"] == current["generation"]
                and {key: c_arm["checkpoint"][key] for key in ("bytes", "sha256")} == io.pin(raw_current), "same C original")
        declared, record = b_inputs["arms"][index], a_result["records"][index]
        validated = source.load_arm(declared, record, a_result)
        del validated
        raw_cache = modules["scalar_io"].read_pinned({**declared["binary"], "label": row["arm"] + "/A_train_cache"})[0]
        counts["capture_loads"] += 1
        h = torch.frombuffer(bytearray(raw_cache[:32768]), dtype=torch.float64).reshape(64, 64)
        z = torch.frombuffer(bytearray(raw_cache[32768:2129920]), dtype=torch.float64).reshape(64, 4096)
        target = torch.frombuffer(bytearray(raw_cache[2129920:2654208]), dtype=torch.int16).reshape(64, 4096).double().div(32768.)
        lengths = torch.tensor(struct.unpack("<64H", raw_cache[2654208:2654336]), dtype=torch.int64)
        baseline = next(m for m in c_arm["methods"] if m["method"] == "unchanged")
        require(io.tensor_identity(torch, h) == baseline["h"] == record["h"]
                and io.tensor_identity(torch, z) == baseline["z"] == record["z"], "actual full Predictor feature and affine cache identity")
        require(io.tensor_identity(torch, target) == a_result["normalized_TRAIN_identities"]["speech.target"]
                == a_result["normalized_TRAIN_identities"]["speech.source"]
                and io.tensor_identity(torch, lengths) == a_result["normalized_TRAIN_identities"]["speech.lengths"], "original masked TRAIN targets only")
        weight, bias = refs["speech.decoder.2.weight"], refs["speech.decoder.2.bias"]
        require(weight.shape == (4096, 64) and bias.shape == (4096,), "declared final affine parameters")
        theta0 = torch.cat((weight.T.detach().clone(), bias[None, :].detach().clone()), dim=0)
        frozen_data = {key: numeric.identity(torch, value) for key, value in (("h", h), ("target", target), ("lengths", lengths), ("theta0", theta0))}
        before_counts = counts["math"].copy()
        candidates, diagnostics = numeric.fit(torch, h, target, lengths, theta0, counts["math"])
        output.guard()
        diagnostics["cached_full_Predictor_z_vs_augmented_matmul_max_abs"] = float((torch.cat((h, torch.ones((64, 1), dtype=torch.float64)), dim=1) @ theta0 - z).abs().max())
        diagnostics["cost_allocation"] = {
            "direct_selection_cost": "All six gamma solves and conditional head-LOO evaluations are charged to direct selection, including the retained selected solution",
            "GD_shared_hyperparameter_cost": "GD consumes gamma from the same complete direct grid; its conditional 512-step cost and the full shared selection cost are both reported",
            "conditional_selected_direct_solve_time_separately_measured": False,
            "permuted_extra_cost": "New mask-weighted Gram/factorizations at selected gamma, no reselection",
            "equal_total_budget_or_full_backbone_BP_comparison_claimed": False}
        require({key: numeric.identity(torch, value) for key, value in (("h", h), ("target", target), ("lengths", lengths), ("theta0", theta0))} == frozen_data,
                "all fit inputs exactly unchanged")
        diagnostic_raw = io.encode(diagnostics)
        require(len(diagnostic_raw) <= 2 * 1024 ** 2, "two MiB per-arm diagnostic budget")
        diagnostic_file = output.new_bytes("DIAGNOSTICS." + row["arm"] + ".json", diagnostic_raw, True)
        arm = {"arm": row["arm"], "original_generation": row["generation"], "checkpoint": checkpoint_identity,
            "capture": declared["binary"], "diagnostics": diagnostic_file, "methods": [],
            "selected_gamma": diagnostics["grid"]["selected_gamma"],
            "grid_scores": [{k: item[k] for k in ("gamma_hex", "LOO_masked_PCM_MSE", "surrogate_J", "delta_Frobenius", "delta_max_abs")}
                            for item in diagnostics["grid"]["grid"]],
            "GD": diagnostics["GD"], "preparation": diagnostics["preparation"], "cost_allocation": diagnostics["cost_allocation"]}
        for key in ("direct_grid_and_preparation_wall_seconds", "direct_grid_and_preparation_CPU_seconds", "GD_wall_seconds",
                    "GD_CPU_seconds", "total_fit_wall_seconds", "total_fit_CPU_seconds"):
            arm[key] = diagnostics[key]
        for method in METHODS:
            theta = candidates[method]
            new_weight, new_bias = theta[:-1].T.contiguous(), theta[-1].contiguous()
            raw = io.tensor_bytes(torch, new_weight) + io.tensor_bytes(torch, new_bias)
            require(len(raw) == 2129920, "complete 266240-word final affine payload")
            artifact = output.new_bytes(row["arm"] + "." + method + ".f64le", raw, True)
            counts["candidate_payloads_frozen"] += 1
            arm["methods"].append({"method": method, "private_weights": artifact,
                "weight": io.tensor_identity(torch, new_weight), "bias": io.tensor_identity(torch, new_bias),
                "theta": numeric.identity(torch, theta), "tensor_layout": [
                    {"name": "speech.decoder.2.weight", "offset": 0, "bytes": 2097152, "shape": [4096, 64], "dtype": "f64le"},
                    {"name": "speech.decoder.2.bias", "offset": 2097152, "bytes": 32768, "shape": [4096], "dtype": "f64le"}],
                "generation": row["generation"], "host_generated": True, "native_generation_claimed": False})
        require({name: io.tensor_identity(torch, value) for name, value in refs.items()} == identities
                and {name: (id(value), value._version) for name, value in refs.items()} == versions,
                "all CURRENT tensor objects versions and bytes unchanged")
        require(io.read_original(a_inputs, row["checkpoint"])[0] == raw_current
                and modules["scalar_io"].read_pinned({**declared["binary"], "label": row["arm"] + "/A_cache_after"})[0] == raw_cache,
                "original CURRENT and capture files unchanged")
        arm.update(all_originals_unchanged=True, wall_seconds=time.monotonic() - arm_started,
                   CPU_seconds=time.process_time() - arm_cpu, math_counts={key: counts["math"][key] - before_counts[key] for key in before_counts})
        result["arms"].append(arm)
        output.event("arm_candidates_frozen", {"arm": row["arm"], "selected_gamma": arm["selected_gamma"], "payloads": 6,
                                               "math_counts": arm["math_counts"]})
        del current, refs, raw_current, raw_cache, h, z, target, theta0, candidates, diagnostics, theta, new_weight, new_bias
        gc.collect()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True); parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    require(Path(args.protocol) == here / "SOLVE_PROTOCOL.declared.public.json", "fixed solve protocol location")
    raw_protocol = Path(args.protocol).read_bytes()
    require(len(raw_protocol) < 131072 and hashlib.sha256(raw_protocol).hexdigest() == args.protocol_sha256, "reviewed frozen protocol bytes")
    protocol = json.loads(raw_protocol)
    require(protocol["schema"] == "hepta.head-refit.solve-protocol.v1" and protocol["expected_task_directory"] == str(here)
            and args.output == protocol["expected_output_directory"] == str(here / "output"), "fixed solve task paths")
    require(set(protocol["sources"]) == {name + ".py" for name in ORDER} | {"run_head_solve.py"}, "complete helper set")
    for name, pin in protocol["sources"].items():
        checked(here / name, pin)
    modules = load(here, protocol["sources"])
    io, sio, numeric = modules["capture_io"], modules["scalar_io"], modules["ridge_math"]
    a_raw = checked(here / "STAGE_A_INPUTS.json", protocol["stage_A_inputs_copy"])
    b_raw = checked(here / "STAGE_B_INPUTS.json", protocol["stage_B_inputs_copy"])
    a_inputs, b_inputs = json.loads(a_raw), json.loads(b_raw)
    qualification_raw = checked(here / "QUALIFICATION_V2.original.json", protocol["qualification_copy"])
    qualification = json.loads(qualification_raw)
    require(qualification["status"] == "PASS" and qualification["tests_run"] == 9
            and qualification["source"] == {"file": "ridge_math.py", **protocol["sources"]["ridge_math.py"]}
            and qualification["checkpoint_loads"] == qualification["real_model_calls"] == 0, "same qualified numerical source")
    c_raw = sio.read_pinned({**protocol["stage_C_result"], "label": "C_result"})[0]
    c_protocol_raw = sio.read_pinned({**protocol["stage_C_protocol"], "label": "C_protocol"})[0]
    c_result, c_protocol = json.loads(c_raw), json.loads(c_protocol_raw)
    require(c_result["status"] == "COMPLETED_FOUR_CHECKPOINT_PARAMETER_COMPARISONS" and c_result["execution_completed"] is True
            and c_result["all_before_after_identities_pass"] is True and c_result["protocol_sha256"] == io.pin(c_protocol_raw)["sha256"], "complete original C")
    require(all({key: c_protocol[name][key] for key in ("bytes", "sha256")} == io.pin(raw)
                for name, raw in (("stage_A_inputs_copy", a_raw), ("stage_B_inputs_copy", b_raw))), "same A/B/C lineage")
    started, cpu = time.monotonic(), time.process_time()
    class Output(io.Output):
        def guard(self):
            require(time.monotonic() - self.started < 240, "fixed 240-second solve deadline")
    output = Output(args.output, started)
    counts = {"checkpoint_loads": 0, "capture_loads": 0, "candidate_payloads_frozen": 0, "math": numeric.new_counts()}
    result = {"schema": "hepta.head-refit.solve-result.v1", "status": "FAILED_OR_PARTIAL", "execution_completed": False,
        "matrix_completed": False, "all_before_after_identities_pass": False, "protocol_sha256": args.protocol_sha256,
        "source_commit": a_inputs["upstream_commit"], "stage_C_result": io.pin(c_raw), "counts": counts, "arms": [],
        "qualification": io.pin(qualification_raw), "Predictor_calls": 0, "backbone_backwards": 0,
        "original_parameter_writes": 0, "original_checkpoint_files_written": 0, "native_numeric_solver_claimed": False,
        "validation_test_or_external_used_for_selection": False,
        "custody_hash_reads_of_original_exposed_dev_files_are_not_quality_evaluation": True,
        "production_eligible": False, "full_BP_replacement_or_equal_total_budget_claimed": False}
    def expired(_signal, _frame):
        raise TimeoutError("fixed head solve deadline")
    signal.signal(signal.SIGALRM, expired); signal.alarm(240)
    try:
        result["cgroup_before"] = io.cgroup_observation()
        result["identities_before"] = sio.inventory(b_inputs["read_only_inputs"])
        a_result = modules["scalar_input"].validate_stage_a(b_inputs)
        require(platform.python_version() == a_inputs["interpreter"]["expected_python"] == "3.12.3"
                and Path(sys.executable).resolve() == Path(a_inputs["interpreter"]["resolved_path"])
                and sys.byteorder == "little", "fixed original interpreter")
        import torch
        require(torch.__version__ == a_inputs["interpreter"]["expected_torch"] == "2.9.1+cpu"
                and torch.version.cuda is None, "fixed original CPU Torch")
        torch.set_num_threads(1); torch.set_num_interop_threads(1); torch.use_deterministic_algorithms(True)
        torch.set_grad_enabled(True)
        rng_before = torch.get_rng_state().clone()
        result["runtime"] = {"python": platform.python_version(), "torch": str(torch.__version__), "threads": 1, "interop_threads": 1}
        matrix(torch, modules, a_inputs, b_inputs, a_result, c_result, output, result)
        require(torch.equal(torch.get_rng_state(), rng_before), "global Torch RNG unchanged")
        result["global_Torch_RNG_unchanged"] = True
        group_count = sum(arm["preparation"]["mask_groups"] for arm in result["arms"])
        m = counts["math"]
        require(counts["checkpoint_loads"] == counts["capture_loads"] == 4
                and counts["candidate_payloads_frozen"] == 24 and 4 <= group_count <= 256
                and m["Cholesky_factorizations"] == 7 * group_count <= 1792
                and m["Gram_formations"] == 2 * group_count <= 512
                and m["linear_solve_calls"] == 13 * group_count <= 3328
                and m["full_batch_autograd_steps"] == 2048
                and m["surrogate_objective_forward_calls"] == 2092
                and m["target_atanh_elements"] == 2097152
                and m["exact_trace_row_square_terms"] == 33280
                and m["hat_LOO_scored_coordinates"] == 5273352
                and m["hat_LOO_tanh_elements"] <= 6291456
                and m["constant_atanh_elements"] <= 16384, "declared complete fit and actual operation budgets")
        result["matrix_completed"] = True
    except BaseException as error:
        result["error"] = {"type": type(error).__name__, "message": str(error)[:1024]}
    finally:
        signal.alarm(0)
        try:
            result["identities_after"] = sio.inventory(b_inputs["read_only_inputs"])
            require(result.get("identities_before") == result["identities_after"], "all 66 original input identities unchanged")
            require(sio.read_pinned({**protocol["stage_C_result"], "label": "C_after"})[0] == c_raw
                    and sio.read_pinned({**protocol["stage_C_protocol"], "label": "C_protocol_after"})[0] == c_protocol_raw,
                    "original C protocol and result unchanged")
            require(Path(args.protocol).read_bytes() == raw_protocol, "solve protocol unchanged")
            for name, pin in protocol["sources"].items():
                checked(here / name, pin)
            checked(here / "STAGE_A_INPUTS.json", protocol["stage_A_inputs_copy"])
            checked(here / "STAGE_B_INPUTS.json", protocol["stage_B_inputs_copy"])
            checked(here / "QUALIFICATION_V2.original.json", protocol["qualification_copy"])
            result["cgroup_terminal"] = io.cgroup_observation()
            result["all_before_after_identities_pass"] = True
        except BaseException as error:
            result["postcheck_error"] = {"type": type(error).__name__, "message": str(error)[:1024]}
    result["execution_completed"] = bool(result["matrix_completed"] and result["all_before_after_identities_pass"]
        and "error" not in result and "postcheck_error" not in result)
    if result["execution_completed"]:
        frozen = {"schema": "hepta.head-refit.candidates.v1", "status": "FROZEN_ALL_24_COMPLETE_HOST_PARAMETER_PAYLOADS",
            "solve_protocol_sha256": args.protocol_sha256, "qualification": io.pin(qualification_raw),
            "stage_C_result": io.pin(c_raw), "stage_A_inputs": io.pin(a_raw), "stage_B_inputs": io.pin(b_raw),
            "frozen_before_any_new_train_validation_test_lineage_external_full_Predictor_evaluation": True,
            "selection_uses_only_existing_TRAIN_cache": True, "original_checkpoint_files_written": 0,
            "host_generated": True, "native_numeric_solver_claimed": False,
            "arms": [{key: arm[key] for key in ("arm", "original_generation", "checkpoint", "capture", "selected_gamma", "methods")} for arm in result["arms"]]}
        result["frozen_candidates"] = output.new_bytes("CANDIDATES.frozen.public.json", io.encode(frozen), False)
        result["status"] = "COMPLETED_ALL_TRAIN_ONLY_HEAD_CANDIDATES_FROZEN"
    result.update(wall_seconds=time.monotonic() - started, CPU_seconds=time.process_time() - cpu,
                  private_output_bytes=output.private_bytes, public_progress_records=output.events)
    output.close()
    receipt = output.new_bytes("RESULT.public.json", io.encode(result), False)
    print(json.dumps({"status": result["status"], "result": receipt, "counts": counts}, sort_keys=True))
    return 0 if result["execution_completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
