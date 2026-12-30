"""Explicit finite path whitelist derived from the frozen qualification sources."""

BASELINES = ("no_output_wait_to_deadline", "image_only", "video_only",
             "original_full_parallel", "known_image_copy_and_video")
OWNER_LABELS = (
    "stale_epoch", "stale_revision", "stale_state", "illegal_control_action",
    "nonzero_coordinator_quote", "restore_model_generation", "restore_objective_digest",
    "restore_support_digest", "restore_resource_profile_digest", "restore_legal_actions_digest",
    "restore_missing_member", "planner_before_admission", "insufficient_resource", "copy_dtype",
    "copy_shape", "copy_range", "copy_digest", "nonzero_decision_ticket", "restore_pending_quote",
    "wrong_bound_past")
INTERFACE_LABELS = (
    "bank_split", "bank_duplicate", "bank_model", "bank_dataset", "bank_collector", "bank_scorer",
    "bank_contract", "unsupported_empty_cell", "query_future", "query_remaining", "query_operations",
    "query_quota", "query_identity", "value_authority", "value_setup", "value_work", "value_plan",
    "value_past", "step_slot", "step_progress", "step_budget", "step_operations", "native_magic",
    "native_bind", "native_input", "native_profile", "native_count", "native_authority",
    "native_state_order", "native_state_domain", "native_action_order", "native_action_interval",
    "native_terminal", "native_gap", "native_work", "native_trailing", "native_unterminated")


def make_paths(scientific_sources, transport_names):
    allowed = set("science_repo/" + item["relative_path"] for item in scientific_sources)
    allowed.update("transport/" + name for name in transport_names)
    allowed.update(("RUN_FREEZE.json", "PREPARATION_RECEIPT.json", "SUPERVISOR_COMMAND.json",
                    "SUPERVISION_RECEIPT.json", "science.stdout.log", "science.stderr.log",
                    "supervisor.stdout.log", "supervisor.stderr.log"))
    root_names = ("QUALIFICATION.json", "POLICY_READ_LOG.json", "POLICY_INPUT_AFTER.json",
                  "SELECTION_SEAL.json", "NUMERIC_REVIEW.json", "NUMERIC_FAILED.json",
                  "TERMINAL_AUDIT.json", "TERMINAL_AUDIT_FAILED.json", "FULL_FAILED.json")
    allowed.update("results/" + name for name in root_names)
    for mode, prefix in (("full", "results/"), ("score", "results/"),
                         ("crash", "results/recovery/"), ("resume", "results/recovery/")):
        for stem in ("SOURCE_BEFORE_", "RESOURCE_BEFORE_", "SOURCE_AFTER_", "ENTRY_FAILED_", "ENTRY_RECEIPT_"):
            allowed.add(prefix + stem + mode + ".json")
    for index in range(24):
        allowed.add("results/PROGRESS_%02d.json" % (index + 1))
        allowed.add("results/SCORE_%02d.json" % index)
    for name, prefix in (("terminal_score", "results/"), ("crash", "results/recovery/"),
                         ("resume", "results/recovery/")):
        for suffix in (".stdout.log", ".stderr.log", ".receipt.json"):
            allowed.add(prefix + name + suffix)
    case_names = [str(index) + "_" + policy for index in range(4) for policy in ("ndu", *BASELINES)]
    case_names.append("recovery")
    case_files = ("REGISTERED.json", "SETUP.json", "PLANNED.json", "RESULT.json", "OWNER_FINAL.json",
                  "STAGE_COSTS.json", "CASE_GATE.json", "UNSUPPORTED.json", "FAILED.json",
                  "FIXED_EXECUTION.json", "repeat_paid_plan.json")
    for name in case_names:
        prefix = "results/" + name + "/"
        allowed.update(prefix + value for value in case_files)
        allowed.update(prefix + "SLOT_%d.json" % index for index in range(8))
        for index in range(64):
            allowed.add(prefix + "admission_observations/%03d.json" % index)
    recovery_files = ("CRASH_PLANNED.json", "PAID_VALUE.json", "COMMITTED_EXIT.json", "CRASH_FAILED.json",
                      "RESUME_INITIAL.json", "RESUME_GATE.json", "RESUME_FAILED.json",
                      "RECOVERY_COMPARISON.json", "RESUME_CONFIG.json")
    allowed.update("results/recovery/" + name for name in recovery_files)
    allowed.update("results/recovery/RESUMED_SLOT_%d.json" % index for index in range(1, 8))
    for folder in ("crash_admission_observations", "resume_admission_observations"):
        allowed.update("results/recovery/" + folder + "/%03d.json" % index for index in range(64))
    native_roots = ["%d_ndu" % index for index in range(4)] + ["recovery", "charged_native_failure"]
    for name in native_roots:
        for group in range(2):
            for filename in ("INPUT.tsv", "OUTPUT.tsv", "stderr.log", "RECEIPT.json", "VALIDATION.json"):
                allowed.add("results/%s/native/%02d/%s" % (name, group, filename))
    for name in ("FAULT_OBSERVED.json", "FAULT_GATE.json", "FAILED.json",
                 "REJECTION_local_retry.json", "REJECTION_owner_restore.json"):
        allowed.add("results/charged_native_failure/" + name)
    allowed.update("results/charged_native_failure/admission_observations/%03d.json" % i for i in range(64))
    allowed.update("results/owner_guards/" + name + ".json" for name in OWNER_LABELS)
    allowed.update(("results/owner_guards/OWNER_GUARDS.json", "results/owner_guards/FAILED.json"))
    for name in ("quote", "wrong_past"):
        allowed.add("results/owner_guards/" + name + "/CHARGED_FINAL.json")
        allowed.update("results/owner_guards/" + name + "/admission_observations/%03d.json" % i for i in range(64))
    for index, name in enumerate(INTERFACE_LABELS, 1):
        allowed.add("results/interface_guards/%02d_%s.json" % (index, name))
    allowed.add("results/interface_guards/REJECTIONS.json")
    allowed.update("results/postseal_model_monitor/%03d.json" % index for index in range(64))
    # Private by construction: *.input, fresh_inputs, every DB/WAL/PT/F32 and all private_inputs.
    return sorted(allowed)
