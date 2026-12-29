"""New exploratory registration semantics, independent of old V1's gate.

This module does not grant runtime/account access, launch a task, modify an old
protocol, prove a global absence of executions, or discover registry entries.
It checks a new operator-provided, immutable, explicitly incomplete-history
registration. Templates with unknown required pins are refused.
"""
import re
from bounded_rational import Trace

SCHEMA = "ndu.joint-quality-vector.exploratory-registration.v1"
NEW_PROFILE = "joint-quality-vector-exploratory-v1"
OLD_HARDFLOOR_SOURCE = "a1fb3de2e0410573a317336da462d3d49030d185feba956a9eea6ecd4bbe7207"
PIN_NAMES = (
    "source_manifest_sha256", "protocol_sha256", "input_manifest_sha256",
    "target_binding_sha256", "exposure_record_sha256", "registry_observation_sha256",
    "fixed_initial_owner_sha256", "objective_definition_sha256",
    "quality_definition_sha256", "utility_definition_sha256", "fee_rule_sha256",
    "split_and_roles_sha256", "fixed_candidate_schedule_sha256",
    "resource_contract_sha256", "normal_interface_contract_sha256",
    "result_retention_contract_sha256",
)


def _pin(value):
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError("Actual immutable complete-source/data/report SHA256 required")
    return value


def validate_registration(registration, authorization, launch_observation, *, retain):
    """Source-only consumer; a passing return is not a launch authorization.

    A matching root authorization and same-key observation are necessary
    inputs. The owner/runtime service must still independently admit the task.
    An UNKNOWN or already issued launch for this exact key always holds.
    """
    trace = Trace(retain)
    trace.emit("quality_vector.registration.request", {
        "registration": registration, "authorization": authorization,
        "launch_observation": launch_observation,
    })
    try:
        r, a, o = registration, authorization, launch_observation
        if type(r) is not dict or type(a) is not dict or type(o) is not dict:
            raise ValueError("Complete explicit registration/authorization/observation")
        if r.get("schema") != SCHEMA or r.get("profile") != NEW_PROFILE:
            raise ValueError("This is a distinct new exploratory profile")
        if (type(r.get("run_key")) is not str
                or re.fullmatch(r"[A-Za-z0-9_.-]{16,120}", r["run_key"]) is None):
            raise ValueError("Explicit fixed new profile key")
        for key in PIN_NAMES:
            _pin(r[key])
        if r["source_manifest_sha256"] == OLD_HARDFLOOR_SOURCE:
            raise ValueError("Old V1 cannot be relaunched through this new registration")
        history = r["history"]
        if (history.get("global_registry_coverage") != "incomplete_unknown"
                or history.get("same_profile_prior_execution") != "unknown_not_proved_absent"
                or history.get("old_v1_gate_status") != "unchanged_not_admitted"
                or history.get("known_missing_registry_count") != 627
                or history.get("missing_count_scope") !=
                    "reported_in_existing_operator_observation_not_recounted_here"):
            raise ValueError("Honest fixed incomplete-history disclosure required")
        claims = r["claims"]
        required_claims = {
            "global_first_execution": False,
            "new_unexposed_holdout": False,
            "population_generalization": False,
            "old_v1_retroactive_admission": False,
            "conditional_exploratory_method_result": True,
        }
        if claims != required_claims:
            raise ValueError("No novelty, global absence or holdout assertion")
        roles = r["roles"]
        if roles != {
            "selection_and_acceptance": "fixed_exposed_training_inputs_only",
            "previous_evaluation_inputs": "exposed_report_only_no_new_tuning",
            "future_unexposed_validation": "none_in_this_profile",
        }:
            raise ValueError("Frozen development and report-only roles")
        if (r["registration_timing"] != "before_this_authorized_launch"
                or r["new_profile_motivation"] != "response_to_previously_observed_tradeoff"
                or r["all_started_trials_retained"] is not True
                or r["failed_or_negative_result_reported"] is not True
                or r["automatic_retry"] is not False):
            raise ValueError("Prospective protocol for a disclosed exploratory question")
        if (a.get("authorized_by") != "root"
                or a.get("execution_authorized") is not True
                or a.get("profile") != r["profile"]
                or a.get("run_key") != r["run_key"]
                or a.get("source_manifest_sha256") != r["source_manifest_sha256"]
                or a.get("protocol_sha256") != r["protocol_sha256"]):
            raise PermissionError("Separate explicit root authorization required")
        for key in ("authorization_original_sha256", "runtime_ownership_admission_sha256",
                    "resource_admission_sha256"):
            _pin(a[key])
        if a.get("runtime_permission_independently_admitted") is not True:
            raise PermissionError("This registration cannot replace runtime/account permission")
        if (o.get("run_key") != r["run_key"]
                or o.get("operator_scope") != "this_operator_exact_key_complete_local_control_log"
                or o.get("state") != "not_submitted_in_this_operator_scope"
                or o.get("global_nonexecution_inference") is not False):
            raise ValueError("Issued/unknown same-key launch must be reconciled, not retried")
        _pin(o["complete_control_observation_sha256"])
        result = {
            "status": "ADMIT_NEW_EXPLORATORY_REGISTRATION_CONDITIONAL",
            "profile": r["profile"], "run_key": r["run_key"],
            "global_history_remains_unknown": True, "old_v1_gate_unchanged": True,
            "live_runtime_permission_checked_here": False,
            "launch_or_source_import_performed": False,
            "scope": "metadata consistency conditional on independently read actual originals",
        }
        trace.emit("quality_vector.registration.return", result)
        return result
    except Exception as exc:
        trace.emit("quality_vector.registration.failure", {
            "type": type(exc).__name__, "message": str(exc),
            "old_v1_or_runtime_permission_override": False,
        })
        raise
