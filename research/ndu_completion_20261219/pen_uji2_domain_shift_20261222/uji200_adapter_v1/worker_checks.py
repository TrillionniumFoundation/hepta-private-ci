"""Fixed UJI200 command cap; the original Owner and command verification are unchanged."""
from hashlib import sha256
from pathlib import Path
import json
import re
import time
import byte_inputs as bio
from byte_inputs import require, check_time, raw_file, file_identity, IO
from owned_command import run

RESERVATIONS = []
OBSERVED = []
BORROW_OBSERVED = []
RUNTIME_OBSERVED = {"passed": False, "actual_names": [], "passed_expected_names": []}
PROFILE_OBSERVED = {"passed": False, "actual_names": [], "passed_expected_names": []}
MEMORY_OBSERVED = {"passed": False, "status": "not_run", "actual_names": [],
                   "passed_expected_names": [], "test_result_observed": False, "first_error": None}
MEMORY_NAMES = (
    "model_worker::tests::ordinary_run_total_memory_boundary_includes_other_loaded_models",
    "model_worker::tests::ordinary_failed_run_total_memory_overrun_fences_the_worker",
    "model_worker::tests::ordinary_cancelled_run_keeps_no_dispatch_and_selected_residency",
)
PROFILE_NAMES = (
    "evaluator::tests::explicit_profile_invalid_weights_reject_in_every_candidate_branch",
    "evaluator::tests::explicit_profile_valid_weights_preserve_single_candidate_recommendations",
    "evaluator::tests::explicit_profile_scalarization_allows_a_nondominated_tradeoff",
    "evaluator::tests::explicit_profile_root_objective_uses_an_absolute_resource_ceiling",
    "owner::tests::explicit_profile_owner_rejects_invalid_weights_before_store_creation",
    "owner::tests::explicit_profile_owner_accepts_valid_single_axis_weights",
)
BORROW = (
    ("C01", "borrow_ok.rs", 0, None),
    ("C02", "borrow_mutation_rejected.rs", 1, "E0502"),
    ("C03", "borrow_escape_rejected.rs", 1, "E0515"),
    ("C04", "event_write_rejected.rs", 1, "E0594"),
)
RUNTIME_NAMES = (
    "observed_path_tests::observed_path_borrows_successful_events_and_keeps_all_gaps",
    "observed_path_tests::observed_path_does_not_log_pre_begin_rejections",
    "observed_path_tests::observed_path_retains_validator_failure_and_modeled_charge",
    "observed_path_tests::observed_path_keeps_unknown_terminal_and_does_not_retry",
)
