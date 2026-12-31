"""Prepare source/input hashes and one execution request; does not dispatch."""
import argparse
import hashlib
import json
from pathlib import Path


def pin(path):
    raw = path.read_bytes()
    return {"file": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--remote-directory", required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    remote = Path(args.remote_directory)
    if not remote.is_absolute() or ".." in remote.parts:
        raise ValueError("absolute task directory required")
    sources = [pin(here / name) for name in (
        "capture_io.py", "capture_models.py", "capture_sources.py", "scalar_arithmetic.py",
        "scalar_io.py", "scalar_input.py", "edit_scalar_math.py", "edit_model.py", "run_stage_c.py", "test_stage_c.py")]
    b_root = remote.parent / "c072-speech-exact-stage-b-20261230-v1"
    # These complete source bytes were already copied and independently read back in stage B.
    protocol = {
        "schema": "hepta.ndu.speech-stage-c-protocol.v1",
        "expected_task_directory": str(remote), "expected_output_directory": str(remote / "output"),
        "sources": sources, "stage_A_inputs_copy": pin(here / "STAGE_A_INPUTS.json"),
        "stage_B_inputs_copy": pin(here / "STAGE_B_INPUTS.json"),
        "stage_B_result": {"path": str(b_root / "output/RESULT.public.json"), "label": "stage_B_result",
            "bytes": 2027556, "sha256": "25bbdd27de41beb132ce30649b8781344989e53a499634dbc5535893dd9b0424"},
        "stage_B_protocol": {"path": str(b_root / "PROTOCOL.declared.public.json"), "label": "stage_B_protocol",
            "bytes": 5185, "sha256": "fd61d6ed9462fde3ee845d58055e0d7bddb272dfcb8bd7a3d4846b3239343a16"},
        "scope": "Four original HCSN checkpoints, fixed 64 already-seen TRAIN speech samples and same-generation image Y; no generalization or production claim",
        "matrix": {"arms": ["original_mean", "original_ndu", "context_mean", "context_ndu"],
            "methods": ["unchanged", "direct_B", "projected_gradient_512", "zero_endpoint"],
            "scalar_family": "FP64(k * original decoder.2.weight/bias), 0 <= k <= 1",
            "gradient_steps": 512, "gradient_start_k": 1, "gradient_step_rule": "exact TRAIN z M2 -> upward L -> downward reciprocal",
            "direct_choice": "original globally resolved stage B selected_k; no reselection",
            "complete_predictor_batches": 224, "restore_predictor_batches": 96,
            "parameter_edits_and_restores": 12, "proxy_tanh_evaluations": 2064,
            "scalar_autograd_calls": 2048, "CURRENT_loads": 4},
        "quality": {"actual_h_bit_identity_required": True, "baseline_Y_MSE_z_bit_identity_required": True,
            "all_restore_h_z_Y_MSE_reconstruction_bit_identity_required": True,
            "criterion": "Q128 enclosure for F difference on observed terminal binary64 words; unchanged if identical words",
            "actual_z_minus_k_captured_z": "report only, never claimed exact model equality",
            "production_eligible": False, "new_samples": 0},
        "resources": {"memory_max_bytes": 2147483648, "cpu_quota_percent": 100,
            "cpu_affinity": [0], "nice": 15, "internal_deadline_seconds": 150, "external_timeout_seconds": 180,
            "private_output_cap_bytes": 67108864, "public_output_cap_bytes": 4194304},
        "failure_policy": "Record failure and completed counts. Restore in-memory original bytes before leaving candidate. No scientific retry or silent resource/threshold change."
    }
    encode = lambda x: (json.dumps(x, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()
    protocol_path = here / "PROTOCOL.declared.public.json"
    protocol_path.write_bytes(encode(protocol))
    identity = pin(protocol_path)
    a = json.loads((here / "STAGE_A_INPUTS.json").read_text())
    request = {"schema": "hepta.ndu.speech-stage-c-prepared-dispatch.v1", "state": "PREPARED_NOT_EXECUTED",
        "protocol_sha256": identity["sha256"], "planned_single_request": {
            "host": "rog", "executable": "/usr/bin/taskset",
            "args": ["-c", "0", a["interpreter"]["venv_executable"], "-I", "-B", str(remote / "run_stage_c.py"),
                     "--protocol", str(remote / protocol_path.name), "--protocol-sha256", identity["sha256"],
                     "--output", str(remote / "output")],
            "cwd": str(remote), "env": {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1", "CUDA_VISIBLE_DEVICES": ""},
            "idempotency_key": remote.name, "memory_max_bytes": 2147483648,
            "cpu_quota_percent": 100, "nice": 15, "timeout_seconds": 180},
        "staging_files": [{**x, "remote_path": str(remote / x["file"])} for x in sources + [
            protocol["stage_A_inputs_copy"], protocol["stage_B_inputs_copy"], identity]],
        "source_and_result_readback_required": True}
    (here / "EXECUTION_REQUEST.declared.private.json").write_bytes(encode(request))
    print(json.dumps({"protocol": identity, "stage_file_count": len(request["staging_files"]),
                      "total_staging_bytes": sum(x["bytes"] for x in request["staging_files"])}))


if __name__ == "__main__":
    main()
