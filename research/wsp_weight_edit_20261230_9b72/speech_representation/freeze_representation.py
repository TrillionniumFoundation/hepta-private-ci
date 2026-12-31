"""Prepare a create-only fixed protocol and two separate dispatch declarations."""
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
BASE = HERE.parent
TASK = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/9b72-speech-representation-controls-20261230-v1")
C_TASK = TASK.parent / "9b72-speech-parameter-stage-c-20261230-v1"
SOURCES = ["capture_io.py", "capture_models.py", "scalar_arithmetic.py", "scalar_io.py", "scalar_input.py",
           "edit_scalar_math.py", "representation_math.py", "run_representation.py"]


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def create(path, raw):
    with path.open("xb") as stream:
        assert stream.write(raw) == len(raw)
    assert path.read_bytes() == raw


def main():
    a_raw = (HERE / "STAGE_A_INPUTS.json").read_bytes()
    b_raw = (HERE / "STAGE_B_INPUTS.json").read_bytes()
    a = json.loads(a_raw)
    c_raw = (BASE / "speech_stage_c/RESULT.original.json").read_bytes()
    c_protocol_raw = (BASE / "speech_stage_c/PROTOCOL.declared.public.json").read_bytes()
    c = json.loads(c_raw)
    assert c["status"] == "COMPLETED_FOUR_CHECKPOINT_PARAMETER_COMPARISONS" and c["execution_completed"]
    assert pin(c_raw)["sha256"] == "99228ee260d9053a4627190ff0458946155fe0b302feec7f9469aa8d5fd817bf"
    assert c["protocol_sha256"] == pin(c_protocol_raw)["sha256"]
    sources = {name: pin((HERE / name).read_bytes()) for name in SOURCES}
    unit_pin = pin((HERE / "test_representation.py").read_bytes())
    protocol = {
        "schema": "hepta.speech-representation-audit.protocol.v1", "expected_task_directory": str(TASK),
        "expected_output_directory": str(TASK / "output"), "sources": sources, "unit_test": unit_pin,
        "stage_A_inputs_copy": pin(a_raw), "stage_B_inputs_copy": pin(b_raw),
        "stage_C_result": {"path": str(C_TASK / "output/RESULT.public.json"), **pin(c_raw)},
        "stage_C_protocol": {"path": str(C_TASK / "PROTOCOL.declared.public.json"), **pin(c_protocol_raw)},
        "matrix": {"arms": [r["arm"] for r in a["arms"]],
                   "methods": ["original_cached", "zero_output", "original_kernel_interface", "zero_kernel_interface", "identity_source"],
                   "checkpoint_loads": 4, "original_capture_loads": 4, "cached_Tanh_batches": 32,
                   "frame_projection_SVDs_max": 256, "hidden_diagnostic_SVDs": 4, "context_diagnostic_SVDs": 2,
                   "exact_kernel_certificates": 4, "floating_pair_projection_calls": 4,
                   "terminal_evaluations": 20, "terminal_batches": 160, "fixed_TRAIN_rows": 64,
                   "new_Predictor_calls": 0, "gradient_calls": 0, "parameter_writes": 0, "new_samples": 0},
        "numerical_contract": {"projector_rank_threshold": "max(m,n)*eps64*sigma_max",
                               "ambiguous_singular_interval": "[tau/16,16*tau] rejected for interface projectors",
                               "projection_residual_bound": "2^-40", "per_sample_MSE_tolerance": "2^-40",
                               "terminal_NDU_enclosure_bits": 128,
                               "partial_frame_projection": "W[:, :valid_samples_in_that_frame]",
                               "repair_formula": "P r + (I-P) source; clip[-1,1]",
                               "exact_elimination_max_updates_per_arm": 100000, "rational_bit_cap": 16384},
        "resources": {"cpu_affinity": [0], "cpu_quota_percent": 100, "nice": 15, "memory_max_bytes": 2147483648,
                      "internal_deadline_seconds": 180, "external_timeout_seconds": 210,
                      "private_output_cap_bytes": 4194304, "public_output_cap_bytes": 4194304},
        "scope": "same exposed TRAIN self-reconstruction, source=target; all five controls retained; no weight learning or new semantic ability claim",
        "gate_before_dispatch": "six public unit controls passed; Stage D terminal and postcheck confirmed before using same ROG CPU",
        "failure_policy": "retain failed/partial result; no adaptive rank threshold, candidate reselection, or automatic scientific retry",
        "claim_boundaries": {"production_eligible": False, "weight_learning": False,
                             "synthetic_rational_collision_is_natural_PCM_pair": False,
                             "floating_near_collision_is_exact_collision": False},
    }
    raw = encode(protocol)
    create(HERE / "PROTOCOL.declared.public.json", raw)
    sha = pin(raw)["sha256"]
    shared = {"host": "rog", "executable": "/usr/bin/taskset", "cwd": str(TASK),
              "env": {"CUDA_VISIBLE_DEVICES": "", "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
                      "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"},
              "cpu_quota_percent": 100, "memory_max_bytes": 2147483648, "nice": 15}
    prefix = ["-c", "0", a["interpreter"]["venv_executable"], "-I", "-B"]
    unit = {**shared, "args": prefix + [str(TASK / "test_representation.py")], "timeout_seconds": 60,
            "idempotency_key": "9b72-speech-representation-public-controls-20261230-v1"}
    scientific = {**shared, "args": prefix + [str(TASK / "run_representation.py"), "--protocol", str(TASK / "PROTOCOL.declared.public.json"),
                  "--protocol-sha256", sha, "--output", str(TASK / "output")], "timeout_seconds": 210,
                  "idempotency_key": "9b72-speech-representation-controls-20261230-v1"}
    files = {**sources, "test_representation.py": unit_pin, "STAGE_A_INPUTS.json": pin(a_raw),
             "STAGE_B_INPUTS.json": pin(b_raw), "PROTOCOL.declared.public.json": pin(raw)}
    declaration = {"schema": "hepta.speech-representation.prepared-dispatch.v1", "state": "PREPARED_NOT_EXECUTED",
                   "protocol_sha256": sha, "unit_request": unit, "planned_single_scientific_request": scientific,
                   "staging_files": [{"file": name, "remote_path": str(TASK / name), **identity} for name, identity in files.items()]}
    create(HERE / "EXECUTION_REQUEST.declared.private.json", encode(declaration))
    print(json.dumps({"state": "PREPARED_NOT_EXECUTED", "protocol_sha256": sha, "staging_files": len(files)}))


if __name__ == "__main__":
    main()
