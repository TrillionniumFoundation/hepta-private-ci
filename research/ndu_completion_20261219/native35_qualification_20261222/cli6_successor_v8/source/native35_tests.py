"""Fixed Native35 groups over three real Cargo lib-test artifacts; no CLI build."""
from pathlib import Path
from hashlib import sha256
import json
import re
import byte_inputs as bio
from byte_inputs import require, check_time
import worker_checks as checks

PACKAGES = {
    "codex-hepta-infer-core": "hepta-infer-core",
    "codex-hepta-infer-worker-host": "hepta-infer-worker-host",
    "codex-hepta-ndu": "hepta-ndu"
}
GROUPS = {
    "infer_core4": {
        "id": "infer_core4",
        "stage": "unit29",
        "package": "codex-hepta-infer-core",
        "prefix": "durable_control::native::ndu_evidence::tests::",
        "skip": [],
        "seconds": 60,
        "names": [
            "durable_control::native::ndu_evidence::tests::native_ndu_evidence_preserves_dispatch_revision_abort_and_cold_readback",
            "durable_control::native::ndu_evidence::tests::native_ndu_evidence_rejects_wrong_stage_binding_and_replacement",
            "durable_control::native::ndu_evidence::tests::native_ndu_evidence_bounds_json_and_rejects_cold_field_tampering",
            "durable_control::native::ndu_evidence::tests::native_ndu_evidence_write_failure_poisoning_never_creates_completion"
        ],
        "count": 4
    },
    "ndu_continuation8": {
        "id": "ndu_continuation8",
        "stage": "unit29",
        "package": "codex-hepta-ndu",
        "prefix": "generation_continuation_input::tests::",
        "skip": [],
        "seconds": 60,
        "names": [
            "generation_continuation_input::tests::continuation_complete_payoffs_change_original_dp_selection",
            "generation_continuation_input::tests::continuation_forecast_keeps_original_observe_and_completion_gates",
            "generation_continuation_input::tests::continuation_scope_and_fresh_initial_observation_are_required",
            "generation_continuation_input::tests::continuation_complete_ordered_slots_cannot_create_an_emit",
            "generation_continuation_input::tests::continuation_nonfinite_and_out_of_unit_payoffs_reject",
            "generation_continuation_input::tests::continuation_original_transition_and_budget_validation_remains",
            "generation_continuation_input::tests::continuation_fixed_entropic_profile_differs_from_mean_of_values",
            "generation_continuation_input::tests::continuation_finite_rank_requires_a_real_legal_terminal_slot"
        ],
        "count": 8
    },
    "worker_binding13": {
        "id": "worker_binding13",
        "stage": "unit29",
        "package": "codex-hepta-infer-worker-host",
        "prefix": "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::",
        "skip": [
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::async_cases::native_step_real_loop_refreshes_state_and_evaluates_again_at_final_use",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::async_cases::native_step_exact_candidate_local_seal_uses_fresh_binding_without_new_turn",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::async_cases::native_step_stale_later_cell_and_final_use_refusal_preserve_original_abort",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::projection_cases::native_loop::native_projection_real_app_server_loop_persists_numerics_and_completes",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::projection_cases::native_loop::continuation_cases::native_continuation_real_numeric_loop_binds_complete_model_before_each_send",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::projection_cases::native_loop::continuation_cases::native_continuation_exact_loop_keeps_local_emit_and_bound_actual_output"
        ],
        "seconds": 60,
        "names": [
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::cases::native_step_query_binds_complete_input_profile_and_resource_fields",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::cases::native_step_consumes_real_cell_and_original_complete_ndu_receipt",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::cases::native_step_rejects_stale_input_scope_profile_and_expiry",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::cases::native_step_rejects_catalog_substitution_and_infeasible_selected_action",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::cases::native_step_missing_or_unimplemented_provider_has_no_native_effect",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::projection_cases::cases::native_projection_exact_bytes_and_nonconstant_rows",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::projection_cases::cases::native_projection_fixed_shape_mask_preserves_complete_length",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::projection_cases::cases::native_projection_rejects_wrong_identity_expiry_and_capacity_before_forward",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::projection_cases::cases::native_projection_real_cell_and_nonconstant_action_values",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::projection_cases::journal_cases::native_projection_final_use_recomputes_ndu_without_second_forward_and_persists",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::projection_cases::journal_cases::native_projection_cell_failure_retains_reserved_and_completed_work",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::projection_cases::journal_cases::native_projection_final_use_missing_or_changed_query_refuses",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::projection_cases::journal_cases::native_projection_incomplete_action_model_retains_encoder_work"
        ],
        "count": 13
    },
    "worker_opt_in4": {
        "id": "worker_opt_in4",
        "stage": "unit29",
        "package": "codex-hepta-infer-worker-host",
        "prefix": "native_app_server::generation::tests::continuation_cases::",
        "skip": [],
        "seconds": 60,
        "names": [
            "native_app_server::generation::tests::continuation_cases::native_continuation_complete_table_changes_original_plan_and_begin",
            "native_app_server::generation::tests::continuation_cases::native_continuation_wrong_scope_or_missing_slot_rejects_before_session",
            "native_app_server::generation::tests::continuation_cases::native_continuation_query_keeps_default_bytes_and_binds_unvisited_payoffs",
            "native_app_server::generation::tests::continuation_cases::native_continuation_query_rejects_a_different_original_session"
        ],
        "count": 4
    },
    "worker_original_cli3": {
        "id": "worker_original_cli3",
        "stage": "cli6",
        "package": "codex-hepta-infer-worker-host",
        "prefix": "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::async_cases::",
        "skip": [],
        "seconds": 180,
        "names": [
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::async_cases::native_step_real_loop_refreshes_state_and_evaluates_again_at_final_use",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::async_cases::native_step_exact_candidate_local_seal_uses_fresh_binding_without_new_turn",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::async_cases::native_step_stale_later_cell_and_final_use_refusal_preserve_original_abort"
        ],
        "count": 3
    },
    "worker_concrete_cli3": {
        "id": "worker_concrete_cli3",
        "stage": "cli6",
        "package": "codex-hepta-infer-worker-host",
        "prefix": "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::projection_cases::native_loop::",
        "skip": [],
        "seconds": 180,
        "names": [
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::projection_cases::native_loop::native_projection_real_app_server_loop_persists_numerics_and_completes",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::projection_cases::native_loop::continuation_cases::native_continuation_real_numeric_loop_binds_complete_model_before_each_send",
            "sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::projection_cases::native_loop::continuation_cases::native_continuation_exact_loop_keeps_local_emit_and_bound_actual_output"
        ],
        "count": 3
    }
}
CLI = {
    "path": "/home/qian-qi/.npm-global/lib/node_modules/@openai/codex/node_modules/@openai/codex-linux-x64/vendor/x86_64-unknown-linux-musl/bin/codex",
    "bytes": 286754152,
    "sha256": "1748767b230ebfc3d4ab7e4e254920d0c0ad9691fd8c11f190e7d44511a4a92e"
}

STATE = {"stage": None, "passed": False, "first_error": None, "groups": {},
         "artifact_before": {}, "artifact_after": {}, "CLI_before": None, "CLI_after": None}


def select_three_lib_tests(stdout, tree, target, deadline):
    finished, artifacts = [], {}
    for line in stdout.splitlines():
        check_time(deadline)
        row = json.loads(line)
        if row.get("reason") == "build-finished":
            finished.append(row)
        if row.get("reason") != "compiler-artifact":
            continue
        matches = [p for p in PACKAGES if p.replace("-", "_") == row["target"]["name"]]
        if not matches or row["target"]["kind"] != ["lib"] or row["profile"]["test"] is not True:
            continue
        package = matches[0]
        require(package not in artifacts and type(row.get("executable")) is str and
                bool(row["executable"]), "unique_real_lib_test_executable")
        path = Path(row["executable"])
        artifacts[package] = {"path": str(path),
            "pin": None, "compiler_artifact": row}
    require(len(finished) == 1 and finished[0]["success"] is True and
            set(artifacts) == set(PACKAGES) and len({a["path"] for a in artifacts.values()}) == 3,
            "three_unique_successful_lib_test_artifacts")
    sizes = {}
    for package, artifact in artifacts.items():
        path = Path(artifact["path"])
