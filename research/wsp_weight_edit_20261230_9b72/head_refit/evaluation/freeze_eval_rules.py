"""Freeze replay sources, immutable input identities and budgets before quality."""
import ast
import json
from pathlib import Path
from bind_head_eval import pin, publish

HERE = Path(__file__).resolve().parent
WORKSPACE = Path("/workspace/scratch/9b72e7570ca3")
REMOTE = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/9b72-head-refit-evaluation-20261230-v1")


def main():
    names = ["capture_io.py", "capture_models.py", "capture_sources.py", "scalar_arithmetic.py", "edit_scalar_math.py",
             "g_data.py", "g_model.py", "run_head_eval.py", "test_head_eval.py", "bind_head_eval.py", "freeze_eval_rules.py"]
    for name in names:
        ast.parse((HERE / name).read_bytes(), filename=name)
    sources = {name: pin(HERE / name) for name in names}
    qualification = json.loads((HERE / "QUALIFICATION.original.json").read_bytes())
    assert qualification["status"] == "PASS" and qualification["tests_run"] == 5
    for row in qualification["sources"]:
        assert sources[row["file"]] == {key: row[key] for key in ("bytes", "sha256")}
    fit_root = HERE.parent
    solve_protocol = json.loads((fit_root / "SOLVE_PROTOCOL.declared.public.json").read_bytes())
    solve_remote = Path(solve_protocol["expected_task_directory"])
    a = json.loads((HERE / "STAGE_A_INPUTS.json").read_bytes())
    d = json.loads((WORKSPACE / "speech_stage_d/PROTOCOL.declared.public.json").read_bytes())
    old_manifest = json.loads((WORKSPACE / "speech_stage_d/DEVELOPMENT_INPUT_MANIFEST.private.json").read_bytes())
    e_root = Path("/tmp/hepta-wsp-9b72/neuron_audit_e")
    e_manifest_path = e_root / "prepared_private/INPUT_MANIFEST.private.json"
    e_manifest = json.loads(e_manifest_path.read_bytes())
    assert e_manifest["model_calls_before_input_freeze"] == 0 and e_manifest["selected_count"] == 64
    assert pin(e_manifest_path) == solve_protocol["future_evaluation_contract"]["E_input_manifest"]
    for key, local in (("E_PCM", "speech.external.s16le"), ("E_lengths", "speech.external.valid.u32le")):
        assert pin(e_root / "prepared_private" / local) == solve_protocol["future_evaluation_contract"][key]
    def row(local, remote, label):
        return {"path": str(remote), "label": label, **pin(local)}
    rules = {"schema": "hepta.head-refit.evaluation-rules.v1", "state_at_freeze": "NO_NEW_FULL_PREDICTOR_QUALITY_EVALUATION",
        "expected_task_directory": str(REMOTE), "expected_output_directory": str(REMOTE / "output"), "sources": sources,
        "stage_A_inputs_copy": pin(HERE / "STAGE_A_INPUTS.json"), "qualification_copy": pin(HERE / "QUALIFICATION.original.json"),
        "solve_protocol": row(fit_root / "SOLVE_PROTOCOL.declared.public.json", solve_remote / "SOLVE_PROTOCOL.declared.public.json", "solve_protocol"),
        "arm_order": [arm["arm"] for arm in a["arms"]], "lineage_manifest": d["lineage_manifest"],
        "external_manifest": row(e_manifest_path, REMOTE / "private_inputs/INPUT_MANIFEST.private.json", "external_manifest"),
        "datasets": {}, "read_only_inputs": [], "matrix": {
            "splits": ["train", "validation", "test", "lineage_unseen", "external"], "rows_each": 64,
            "methods": ["unchanged", "zero", "constant", "direct", "GD128", "GD512", "permuted"],
            "complete_Predictor_batches": 2080, "restore_batches": 960, "edits_and_restores": 24,
            "CURRENT_loads": 4, "gradient_calls": 0, "image_forward_calls": 0, "new_candidate_selection": False},
        "scientific_scope": {
            "training": "TRAIN-only cached features; actual head candidates all fixed and hashed before this phase",
            "prior_data": "original train/validation/test exposed; FSDD lineage new only to current four checkpoint lineage but all project-exposed",
            "external": e_manifest["exposure"], "global_independent_holdout_claimed": False,
            "external_single_speaker": 1272, "ASR_semantic_or_trading_profit_claimed": False,
            "source_identity": "source equals target; copy-input MSE=0 is an analytic comparator, not an edited-model ability",
            "NDU_score": "original pinned terminal computes Y=-.25-.5*masked MSE from actual target; no editable NduValue head output",
            "F": "exact actual binary64 Y law and Q128 enclosure; original fixed image marginal plus64 speech values",
            "image_anchor": "corresponding old train/validation/test image values; lineage/external use old TEST image marginal, not paired new multimodal cases",
            "all_selected_and_unselected_identity_checks": True, "no_storage_aliases_for_selected_tensors": True,
            "candidate_generation": "solver artifact generation is source CURRENT identity; runtime uses new SHA(parent, method, payload SHA, full parameter IDs)",
            "all_restored_h_z_Y_MSE_reconstruction_bits_required": True,
            "zero_and_constant_and_permuted_negative_controls_required": True,
            "native_generation_claimed": False, "production_eligible": False},
        "resources": {"cpu_quota_percent": 100, "cpu_affinity": [0], "memory_max_bytes": 2147483648,
            "nice": 15, "internal_deadline_seconds": 360, "external_timeout_seconds": 390},
        "failure_policy": "Stop and preserve all partial/negative evidence. Finally restore original in-memory selected tensors and full replay; never overwrite original CURRENTs or change candidates after evaluation."}
    staging = [{"file": name, "local_path": str(HERE / name), "remote_path": str(REMOTE / name), **sources[name]} for name in names]
    for name in ("STAGE_A_INPUTS.json", "QUALIFICATION.original.json"):
        staging.append({"file": name, "local_path": str(HERE / name), "remote_path": str(REMOTE / name), **pin(HERE / name)})
    rules["read_only_inputs"].append(row(HERE / "QUALIFICATION.original.json", REMOTE / "QUALIFICATION.original.json", "replay_qualification"))
    for split in ("train", "validation", "test", "lineage_unseen", "external"):
        if split in ("validation", "test", "lineage_unseen"):
            dataset = d["datasets"][split]
        else:
            source = e_manifest if split == "external" else old_manifest
            root = REMOTE / "private_inputs" if split == "external" else Path(a["original_root"]) / "private_inputs"
            dataset = {"exposure": e_manifest["exposure"] if split == "external" else "original_exposed_TRAIN_used_for_head_selection"}
            for key, suffix in (("pcm", "s16le"), ("lengths", "valid.u32le")):
                name = "speech." + split + "." + suffix
                dataset[key] = {"path": str(root / name), "label": split + "/" + key, **source["files"][name]}
                if split == "external":
                    local = e_root / "prepared_private" / name
                    staging.append({"file": name, "local_path": str(local), "remote_path": str(root / name), **pin(local)})
        rules["datasets"][split] = dataset
        rules["read_only_inputs"].extend(dataset[key] for key in ("pcm", "lengths"))
    for key in ("solve_protocol", "lineage_manifest", "external_manifest"):
        rules["read_only_inputs"].append(rules[key])
    for key in ("stage_C_result", "stage_C_protocol"):
        rules["read_only_inputs"].append(d[key])
    d_remote = Path(d["expected_task_directory"])
    rules["read_only_inputs"].extend([
        row(WORKSPACE / "speech_stage_d/RESULT.original.json", d_remote / "output/RESULT.public.json", "D_result"),
        row(WORKSPACE / "speech_stage_d/PROTOCOL.declared.public.json", d_remote / "PROTOCOL.declared.public.json", "D_protocol")])
    for local_name, remote_name, label in (
        ("prepared_private/INPUT_MANIFEST.private.json", "private_inputs/INPUT_MANIFEST.private.json", "external_manifest"),
        ("prepared_private/MEMBERS.frozen.private.json", "private_inputs/E_MEMBERS.frozen.private.json", "E_frozen_members"),
        ("PREPARATION_RESULT.public.json", "E_PREPARATION_RESULT.public.json", "E_preparation_result"),
        ("PREPARATION_PROTOCOL.declared.public.json", "E_PREPARATION_PROTOCOL.declared.public.json", "E_preparation_protocol"),
        ("SCIENTIFIC_PLAN.declared.public.json", "E_SCIENTIFIC_PLAN.declared.public.json", "E_scientific_plan"),
        ("PREPROCESS_QUALIFICATION.public.json", "E_PREPROCESS_QUALIFICATION.public.json", "E_preprocess_qualification"),
        ("POSTCHECK.public.json", "E_POSTCHECK.public.json", "E_postcheck")):
        local, remote = e_root / local_name, REMOTE / remote_name
        staging.append({"file": remote.name, "local_path": str(local), "remote_path": str(remote), **pin(local)})
        if label != "external_manifest":
            rules["read_only_inputs"].append(row(local, remote, label))
    assert len({x["label"] for x in rules["read_only_inputs"]}) == len(rules["read_only_inputs"])
    assert rules["matrix"]["splits"] == solve_protocol["future_evaluation_contract"]["split_order"]
    assert rules["matrix"]["methods"] == solve_protocol["future_evaluation_contract"]["methods"]
    rules["request_template"] = {"host": "rog", "executable": "/usr/bin/taskset", "args": ["-c", "0", a["interpreter"]["venv_executable"],
        "-I", "-B", str(REMOTE / "run_head_eval.py"), "--protocol", str(REMOTE / "EVAL_PROTOCOL.declared.public.json"),
        "--protocol-sha256", "__EVAL_PROTOCOL_SHA256__", "--output", str(REMOTE / "output")],
        "cwd": str(REMOTE), "env": {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1", "CUDA_VISIBLE_DEVICES": ""},
        "idempotency_key": REMOTE.name, "memory_max_bytes": 2147483648, "cpu_quota_percent": 100, "nice": 15, "timeout_seconds": 390}
    rules["staging_files"] = staging
    result = publish(HERE / "EVAL_RULES.declared.public.json", rules)
    print(json.dumps({"rules": result, "static_read_only_inputs": len(rules["read_only_inputs"]), "staging_files_before_binding": len(staging)}))


if __name__ == "__main__":
    main()
