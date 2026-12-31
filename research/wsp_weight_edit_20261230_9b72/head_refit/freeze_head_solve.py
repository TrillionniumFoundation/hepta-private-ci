"""Prepare a reviewable TRAIN-only fit protocol and exact future request."""
import ast
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKSPACE = Path("/workspace/scratch/9b72e7570ca3")
REMOTE = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/9b72-head-refit-solve-20261230-v1")


def pin(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def publish(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
    assert path.read_bytes() == raw
    return {"file": path.name, **pin(path)}


def main():
    source_names = ["capture_io.py", "capture_models.py", "scalar_arithmetic.py", "scalar_io.py", "scalar_input.py", "ridge_math.py", "run_head_solve.py"]
    for name in source_names:
        ast.parse((HERE / name).read_bytes(), filename=name)
    sources = {name: pin(HERE / name) for name in source_names}
    qualification = json.loads((HERE / "QUALIFICATION_V2.original.json").read_bytes())
    assert qualification["status"] == "PASS" and qualification["tests_run"] == 9
    assert qualification["source"] == {"file": "ridge_math.py", **sources["ridge_math.py"]}
    a = json.loads((HERE / "STAGE_A_INPUTS.json").read_bytes())
    c_root = REMOTE.parent / "9b72-speech-parameter-stage-c-20261230-v1"
    e_root = Path("/tmp/hepta-wsp-9b72/neuron_audit_e")
    e_result = json.loads((e_root / "PREPARATION_RESULT.public.json").read_bytes())
    assert e_result["status"] == "COMPLETED_FROZEN_64_INPUTS_NO_MODEL_EVALUATION" and e_result["model_calls"] == 0
    protocol = {"schema": "hepta.head-refit.solve-protocol.v1", "state_at_freeze": "NO_REAL_CHECKPOINT_HEAD_FIT_OR_NEW_QUALITY_EVALUATION",
        "expected_task_directory": str(REMOTE), "expected_output_directory": str(REMOTE / "output"),
        "sources": sources, "stage_A_inputs_copy": pin(HERE / "STAGE_A_INPUTS.json"),
        "stage_B_inputs_copy": pin(HERE / "STAGE_B_INPUTS.json"), "qualification_copy": pin(HERE / "QUALIFICATION_V2.original.json"),
        "stage_C_result": {"path": str(c_root / "output/RESULT.public.json"), **pin(WORKSPACE / "speech_stage_c/RESULT.original.json")},
        "stage_C_protocol": {"path": str(c_root / "PROTOCOL.declared.public.json"), **pin(WORKSPACE / "speech_stage_c/PROTOCOL.declared.public.json")},
        "arm_order": [arm["arm"] for arm in a["arms"]],
        "fit_data": "Only already frozen Stage A TRAIN h/target/lengths and the final affine theta0 from the four original CURRENTs",
        "surrogate": {
            "X": "frozen binary64 augmented hidden with an exact one bias coordinate",
            "D_r": "exact rational reference 1/(64*L_i), invalid coordinates zero; recorded separately",
            "D_f": "nearest binary64 D_r words frozen as exact dyadic objective data",
            "clip": "target clipped to [-1+2^-15,1-2^-15]; all and valid clip counts reported",
            "t": "actual CPU Torch float64 atanh of clipped target, complete words hashed",
            "p0": "FP64(X@theta0) words frozen separately",
            "r": "FP64(t-p0) words, exact data of the increment surrogate",
            "J": "sum_j [(X delta_j-r_j)^T D_f,j (X delta_j-r_j)+lambda_g ||delta_j||^2]; no factor 1/2",
            "regularizer": "all 65 parameter increments including bias, centered on original theta0",
            "tau": "exact rational trace from frozen dyadic X and D_f, not D_r or rounded Gram",
            "lambda": "ceil_binary64(gamma*tau)",
            "condition_bound": "kappa(exact objective Hessian)<=1+1/gamma, not a machine proof for rounded Gram",
            "linear_algebra": "symmetrized float64 Gram, Cholesky, multi-RHS solve; no explicit inverse or pseudoinverse",
            "no_active_training_row": "retain all exact prior words for direct/GD/permuted/constant; zero control deliberately zeros all coordinates",
            "actual_head": "rounded FP64(theta0+delta) full W/b payload, separately frozen and later evaluated through complete Predictor"},
        "selection": {
            "gamma_grid": ["2^-20", "2^-16", "2^-12", "2^-8", "2^-4", "1"],
            "LOO": "linear hat formula for fixed X, p0, rounded r, dyadic D and lambda; no row-weight renormalization",
            "score": "mean across 64 original valid-prefix PCM MSE values of tanh(p0+deleted_increment)",
            "tie": "largest gamma with score<=minimum+2^-44",
            "scope": "conditional head-only LOO; theta0 and backbone previously trained on all TRAIN; full-X lambda fixed; grid-minimum optimism acknowledged; not independent CV",
            "validation_test_lineage_external_used": False,
            "failure": "Any nonfinite target/solution/score, Cholesky failure, scaled backward error>2^-36, LOO denominator<=2^-22 or denominator+2^-30<gamma/(1+gamma) aborts entire phase; no gamma deletion/fallback"},
        "GD": {"algorithm": "block-preconditioned full-batch autograd gradient descent", "steps_per_arm": 512,
            "snapshots": [128, 512], "initial_delta": "positive zeros", "momentum": 0, "batch_rows": 64,
            "step_per_mask_group": "floor_binary64(1/[2*(ceil_binary64(tau_g)+lambda_g)])",
            "same_objective_same_X_D_f_r_f_prior_and_gamma_as_direct": True,
            "early_stop_or_iteration_reselection": False,
            "failure": "Any nonfinite gradient/iterate or J increase greater than 2^-40*max(1,previous J) aborts phase",
            "nonconvergence": "report numeric objective and parameter gap to direct; no claim GD cannot reach it"},
        "controls": {
            "methods": ["unchanged", "zero", "constant", "direct", "GD128", "GD512", "permuted"],
            "constant": "active coordinate W=0,b=atanh(clipped FP64 D_f-weighted PCM mean); inactive full theta0 retained",
            "permutation": "sort row indices by SHA256('hepta-head-ridge-permutation-v1:20261230:row:'+str(index)), then index; targets and lengths keep order",
            "permuted_lambda": "rebuild X-prime/D_f Gram and exact tau-prime; same selected gamma but recompute lambda-prime; no new selection"},
        "budgets": {"CURRENT_loads": 4, "original_capture_loads": 4, "full_batch_autograd_steps": 2048,
            "original_parameter_writes": 0, "Predictor_calls": 0, "backbone_backwards": 0,
            "max_direct_grid_factorizations": 1536, "max_permuted_factorizations": 256, "max_total_factorizations": 1792,
            "max_Gram_formations": 512, "max_linear_solve_calls": 3328, "surrogate_J_forward_calls": 2092,
            "target_atanh_elements": 2097152, "max_constant_atanh_elements": 16384,
            "hat_LOO_scored_valid_coordinates": 5273352, "max_hat_LOO_tanh_elements": 6291456,
            "candidate_files": 24, "candidate_bytes_per_file": 2129920, "total_candidate_bytes": 51118080,
            "max_private_bytes_including_diagnostics": 67108864, "max_public_bytes": 4194304,
            "major_GD_dense_FLOP_estimate": 139586437120, "FLOP_number_is_not_total_operation_count": True},
        "cost_allocation": "Charge all six-gamma direct/LOO search to direct; GD shares the selected gamma and report its additional 512-step cost plus full shared-search cost. Not equal total budget, minibatch SGD, or full-backbone BP.",
        "future_evaluation_contract": {
            "split_order": ["train", "validation", "test", "lineage_unseen", "external"], "rows_each": 64,
            "methods": ["unchanged", "zero", "constant", "direct", "GD128", "GD512", "permuted"],
            "complete_Predictor_batches": 2080, "edits_and_restores": 24, "restore_batches": 960,
            "all_payload_hashes_frozen_before_any_new_full_model_quality_evaluation": True,
            "score_source": "immutable original terminal function of actual target-based masked MSE, not editable model NduValue output",
            "NDU": "exact binary64 Y words and Q128 F intervals with fixed image marginal; surrogate optimum is not NDU global optimum",
            "image_anchors": "train/validation/test respective original; lineage and external use original TEST marginal, no new image forwards",
            "guards": "full original object/alias/unselected identity, exact selected payload words, upstream h unchanged and full h/z/reconstruction/Y/MSE after every restoration",
            "comparators": "zero, TRAIN constant, same-family GD, fixed feature permutation and analytic source-copy identity bound",
            "exposure": "train/old val/test exposed; FSDD lineage new only to four CURRENTs but project-exposed; external single speaker cross-source with incomplete project history",
            "E_preparation_result": pin(e_root / "PREPARATION_RESULT.public.json"),
            "E_input_manifest": pin(e_root / "prepared_private/INPUT_MANIFEST.private.json"),
            "E_64_members": pin(e_root / "prepared_private/MEMBERS.frozen.private.json"),
            "E_PCM": pin(e_root / "prepared_private/speech.external.s16le"),
            "E_lengths": pin(e_root / "prepared_private/speech.external.valid.u32le"),
            "evaluation_protocol_requires_candidate_result_binding_after_fit": True,
            "E_original_224_batch_scalar_protocol_not_amended_or_counted_as_this_matrix": True},
        "resources": {"memory_max_bytes": 2147483648, "cpu_quota_percent": 100, "cpu_affinity": [0], "nice": 15,
            "internal_deadline_seconds": 240, "external_timeout_seconds": 270,
            "execution_binding": "original ROG CPU Python3.12.3/Torch2.9.1+cpu lineage; actual science dispatch remains gated on root review/admission"},
        "production_eligible": False, "native_solver_or_native_payload_generation_claimed": False,
        "failure_policy": "Preserve partial result and original files; never silently rerun same science, overwrite candidates, reselect after exposed evaluations or deploy"}
    protocol_pin = publish(HERE / "SOLVE_PROTOCOL.declared.public.json", protocol)
    request = {"host": "rog", "executable": "/usr/bin/taskset", "args": ["-c", "0", a["interpreter"]["venv_executable"],
        "-I", "-B", str(REMOTE / "run_head_solve.py"), "--protocol", str(REMOTE / protocol_pin["file"]),
        "--protocol-sha256", protocol_pin["sha256"], "--output", str(REMOTE / "output")],
        "cwd": str(REMOTE), "env": {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1", "CUDA_VISIBLE_DEVICES": ""},
        "idempotency_key": REMOTE.name, "memory_max_bytes": 2147483648, "cpu_quota_percent": 100, "nice": 15, "timeout_seconds": 270}
    names = [*source_names, "STAGE_A_INPUTS.json", "STAGE_B_INPUTS.json", "QUALIFICATION_V2.original.json", protocol_pin["file"]]
    declaration = {"schema": "hepta.head-refit.prepared-dispatch.v1", "state": "PREPARED_NOT_EXECUTED", "protocol": protocol_pin,
        "planned_single_request": request, "staging_files": [{"local_path": str(HERE / name), "remote_path": str(REMOTE / name), "file": name, **pin(HERE / name)} for name in names],
        "root_review_and_resource_admission_required_before_science": True}
    request_pin = publish(HERE / "SOLVE_REQUEST.declared.private.json", declaration)
    print(json.dumps({"protocol": protocol_pin, "request": request_pin, "staging_files": len(names)}))


if __name__ == "__main__":
    main()
