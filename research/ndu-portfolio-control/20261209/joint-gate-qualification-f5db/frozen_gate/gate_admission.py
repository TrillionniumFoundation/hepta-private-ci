"""Require the complete predecessor study and restore its FIT-only proposal."""

from pathlib import Path
import sys

from gate_io import read, require, sha, write


def paths(args):
    root = Path(__file__).resolve().parent
    for location in (args.cv_source, args.source, args.rr_source / "numeric",
                     args.rr_source / "rr", args.rr_source, args.study_source, args.gate_math_source, root):
        sys.path.insert(0, str(location))


def admit(args, root, protocol):
    from admission import verify_source
    from study_admission import admit as admit_study
    from study_plan import jobs, protocol as study_protocol
    from plan import identity
    for directory, manifest, expected in (
        (root, "SOURCE_MANIFEST.json", None),
        (args.study_source, "SOURCE_MANIFEST.json", protocol["study_source_manifest_sha256"]),
        (args.gate_math_source, "MANIFEST.json", protocol["gate_math_manifest_sha256"]),
    ):
        verify_source(directory, manifest, expected)
    require(read(root / "PROTOCOL.json") == protocol, "Own frozen scientific protocol changed")
    original = study_protocol()
    original_pins = admit_study(args, args.study_source, original, identity(jobs(original)))
    require(sha(args.rr_source / "rr/positive_rr.py") == sha(args.gate_math_source / "positive_rr.py"),
            "The live value recursion and the certified RR profile have different sources")
    pins = {"source_manifest_sha256": sha(root / "SOURCE_MANIFEST.json"),
            "protocol_sha256": sha(root / "PROTOCOL.json"),
            "gate_math_manifest_sha256": sha(args.gate_math_source / "MANIFEST.json"),
            "study_source_pins": original_pins}
    return original, pins


def completed_study(args, protocol, pins):
    from study_plan import jobs, runs
    wanted = jobs(protocol)
    mapping = read(args.study_root / "ALL_BLOCKS.json")
    frozen = read(args.study_root / "freeze/FROZEN.json")
    selection = read(args.study_root / "selection/SELECTION.json")
    analyzed = read(args.study_root / "analysis/RESULTS.json")
    require(set(mapping) == {job["job_id"] for job in wanted}, "The whole original study is required")
    require(frozen["status"] == "all_nine_original_endpoints_frozen_before_FIT"
            and frozen["source_pins"] == pins["study_source_pins"]
            and set(frozen["endpoints"]) == {"ancestor", *[run["run_id"] for run in runs(protocol)]}
            and len(frozen["all_training_blocks"]) == 64 and frozen["training_updates"] == 960,
            "Incomplete original endpoint freeze")
    freeze_sha = sha(args.study_root / "freeze/FROZEN.json")
    selection_sha = sha(args.study_root / "selection/SELECTION.json")
    require(selection["status"] == "complete_registered_FIT_selection_before_confirmation"
            and selection["source_pins"] == pins["study_source_pins"] and selection["freeze_sha256"] == freeze_sha
            and selection["all_nine_endpoints_retained"] is True and selection["confirmation_results_read"] is False
            and selection["candidate_accepted_or_deployed"] is False and len(selection["FIT_blocks"]) == 18,
            "Only the original full-FIT selection may propose this candidate")
    require(analyzed["status"] == "complete_registered_actual_RR_NDU_training_study"
            and analyzed["source_pins"] == pins["study_source_pins"] and analyzed["freeze_sha256"] == freeze_sha
            and analyzed["selection_sha256"] == selection_sha and len(analyzed["all64_nominal_paired_comparisons"]) == 64
            and len(analyzed["all_nine_confirmation_means"]) == 9
            and analyzed["FIT_chosen_candidate"] == selection["chosen_candidate"]
            and analyzed["joint_NDU_risk_gate_executed_or_candidate_accepted"] is False,
            "The complete original analysis must finish before this independent gate")
    rows = {row["job_id"]: row for row in analyzed["all101_jobs"]}
    require(len(rows) == len(analyzed["all101_jobs"]) == 101 and set(rows) == set(mapping),
            "The original analysis omitted or duplicated a job")
    for key, location in mapping.items():
        directory = Path(location).resolve()
        require(directory.is_relative_to(args.study_root / "blocks")
                and not (directory / "FAILED.json").exists() and not (directory / "BOOTSTRAP_FAILURE.json").exists()
                and sha(directory / "RESULTS.json") == rows[key]["result_sha256"],
                "An original completed job changed or failed")
        if "inventory_sha256" in rows[key]:
            require(sha(directory / "ALL_FILES.json") == rows[key]["inventory_sha256"],
                    "An original full-raw inventory differs from the completed analysis")
    require(sha(args.study_root / "analysis/ALL_ENDPOINTS_AND_BOOTSTRAP.npz") == analyzed["array_file_sha256"],
            "An original complete endpoint comparison array changed")
    chosen = selection["chosen_candidate"]
    require(chosen in frozen["endpoints"] and chosen != "ancestor"
            and selection["chosen_model_sha256"] == frozen["endpoints"][chosen]["model_sha256"],
            "Wrong original FIT-only candidate")
    history = {"original_freeze_sha256": freeze_sha, "original_selection_sha256": selection_sha,
               "original_analysis_sha256": sha(args.study_root / "analysis/RESULTS.json"),
               "all_original_job_results_rechecked": 101, "all_original_raw_inventories_previously_read_by_analysis": True,
               "raw_neural_evidence_not_reexecuted_here": True, "candidate_chosen_before_confirmation": chosen,
               "confirmation_used_to_choose_or_alter_gate": False}
    return frozen, chosen, history


def restore_pair(args, original, pins, frozen, chosen, output):
    from study_admission import load_experiment
    from train_state import restore
    experiment = load_experiment(args, original)
    paths(args)
    rng_before = experiment.random_identity()
    incumbent, imported = experiment.fresh()
    endpoint = frozen["endpoints"][chosen]
    directory = Path(endpoint["predecessor_directory"]).resolve()
    require(directory.is_relative_to(args.study_root / "blocks"), "Candidate checkpoint left its original study")
    candidate, optimizer, cases, dual = restore(experiment, directory / "FINAL.pt", endpoint["checkpoint_sha256"],
                                               endpoint["run"], 120, pins["study_source_pins"], original)
    require(experiment.digest(incumbent.state_dict()) == frozen["endpoints"]["ancestor"]["model_sha256"]
            == original["imported_model_sha256"]
            and experiment.digest(candidate.state_dict()) == endpoint["model_sha256"]
            and experiment.digest(optimizer.state_dict()) == endpoint["optimizer_sha256"]
            and experiment.frozen_identity(candidate) == endpoint["frozen_identity"] == experiment.frozen_identity(incumbent)
            and dual == endpoint["dual_state"] and cases == endpoint["completed_case_ids"]
            and experiment.random_identity() == rng_before,
            "Actual restored model, optimizer, dual, execution law or complete prefix differs")
    receipt = {"incumbent_model_sha256": experiment.digest(incumbent.state_dict()),
               "candidate_model_sha256": experiment.digest(candidate.state_dict()),
               "candidate_checkpoint_sha256": sha(directory / "FINAL.pt"),
               "candidate_optimizer_sha256": experiment.digest(optimizer.state_dict()),
               "candidate_dual_state": dual, "candidate_completed_case_ids": cases,
               "candidate_optimizer_step_counts": experiment.optimizer_step_counts(candidate, optimizer),
               "frozen_identity": experiment.frozen_identity(candidate), "incumbent_import": imported,
               "actual_full_checkpoint_restore": True, "new_forward_paths": 0}
    write(output / "ACTUAL_RESTORE.json", receipt)
    return experiment, {"incumbent": incumbent, "candidate": candidate}, optimizer, receipt, rng_before


def proposal(protocol, pins, restored, history, qualification_sha):
    from joint_gate import Bindings, PROFILE, Proposal, digest
    scientific = {name: digest(protocol[name]) for name in ("input_law", "kernel", "target_law", "ndu_objective", "risk_objective")}
    contract = {"source_manifest_sha256": pins["source_manifest_sha256"],
                "study_source_pins": pins["study_source_pins"], "generation_law": protocol["generation_law"]}
    bindings = Bindings(restored["incumbent_model_sha256"], restored["candidate_model_sha256"],
                        scientific["input_law"], scientific["kernel"], scientific["target_law"],
                        scientific["ndu_objective"], scientific["risk_objective"], digest(contract), digest(PROFILE.specification()))
    complete_history = {**history, "actual_restore": restored, "actual_seed_map_parity_sha256": qualification_sha,
                        "source_pins": pins, "no_gate_draws_observed_during_proposal": True}
    return Proposal(protocol["candidate_index"], bindings, digest(complete_history)), complete_history
