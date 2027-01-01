"""Isolated context-NDU one-update successor; original four-by-six run is unchanged."""
import time
import traceback
import torch
from training_data import load, unchanged
from training_implicit_ndu import Trace
from training_meter import Budget
from training_evidence import Evidence
from training_environment import sources
from training_law import repeated_atom_preflight
from training_baselines import baselines
from training_runner import run_arm
from model_data import module_types


def run(args, before, environment, started):
    evidence = Evidence(args.output, started)
    trace, budget = Trace(maximum_calls=512), Budget()
    report = dict(schema="hepta.global-ndu-training-context-one-update.v1", passed=False,
        declared_arms=["context_ndu"], maximum_updates_per_arm=1,
        maximum_candidates_per_update=6, original_four_by_six_executed=False,
        objective_target="observed_reconstruction_proxy", physical_fees_in_objective=False,
        execution_complete=False, training_started=False, native_calls=0,
        whole_network_global_optimum_claim=False, simultaneous_multimodal_semantic_claim=False,
        heldout_kind="development_heldout", quality_is_separate_from_functional_update=True,
        arms=[], no_automatic_scientific_retry=True)
    loaded = None
    try:
        evidence.document("SOURCE_BEFORE.json", before)
        evidence.document("ENVIRONMENT.json", environment)
        evidence.guard()
        loaded = load(args.inputs, args.input_manifest_sha256)
        evidence.document("INPUT_BEFORE.json", loaded["before"])
        evidence.document("NORMALIZED_INPUT_IDENTITIES.json", loaded["normalized_identities"])
        rng = torch.get_rng_state().clone()
        report["scalar_replication_preflight"] = repeated_atom_preflight(trace, evidence)
        report["baselines"] = baselines(loaded["datasets"], trace, evidence)
        pinned_types = module_types(args.repo)
        report["pinned_module_type_loads"] = 1
        initial_cache = {}
        for arm in ("context_ndu",):
            evidence.guard()
            report["training_started"] = True
            record = run_arm(arm, pinned_types, loaded, trace, budget, evidence, initial_cache)
            report["arms"].append(record)
            if evidence.retention_errors or time.monotonic() > evidence.deadline:
                break
        report["active_computation_seconds"] = time.monotonic() - started
        report["active_deadline_satisfied"] = report["active_computation_seconds"] <= 450.
        source_after = sources(args.repo, args.source_freeze, args.freeze_sha256)
        report["sources_unchanged"] = source_after == before
        report["inputs_unchanged"] = unchanged(loaded)
        report["rng_unchanged"] = torch.equal(rng, torch.get_rng_state())
        evidence.document("SOURCE_AFTER.json", source_after)
        evidence.document("INPUT_AFTER.json", loaded["before"])
        report["execution_complete"] = (len(report["arms"]) == 1
            and report["arms"][0]["arm"] == "context_ndu"
            and len(report["arms"][0]["updates"]) == 1
            and len(report["arms"][0]["updates"][0]["trials"]) <= 6
            and all(row["completed"] for row in report["arms"])
            and report["active_deadline_satisfied"] and report["sources_unchanged"]
            and report["inputs_unchanged"] and report["rng_unchanged"])
        report["declared_arm_obtained_update"] = (len(report["arms"]) == 1
            and report["arms"][0]["accepted_updates"] == 1)
        report["passed"] = (report["execution_complete"] and report["declared_arm_obtained_update"]
                            and not evidence.retention_errors)
    except BaseException as error:
        report.update(error_type=type(error).__name__, error=str(error)[:1024],
            traceback=traceback.format_exc()[-8192:], failed_partial_work_not_assumed_zero=True)
        try:
            evidence.document("FAILURE.json", dict(error_type=type(error).__name__,
                error=str(error)[:1024], traceback=report["traceback"],
                latest_phase=evidence.latest, actual_work=dict(budget.actual),
                private_files_so_far=dict(evidence.private_files)))
        except BaseException as retention_error:
            evidence.record_retention_failure("FAILURE.json", retention_error)
    finally:
        report["actual_work"] = dict(budget.actual)
        report["implicit_forward_attempts"] = sum(r["phase"] == "forward" for r in trace.records)
        report["implicit_backward_attempts"] = sum(r["phase"] == "backward" for r in trace.records)
        report["scalar_iterations"] = sum(r["scalar_iterations"] for r in trace.records)
        report["recorded_accepted_updates"] = sum(r["accepted_updates"] for r in report["arms"])
        report["unrecorded_failed_updates_not_inferred_zero"] = not report["execution_complete"]
        try:
            evidence.document("IMPLICIT_TRACE.json", trace.records)
            report["evidence"] = evidence.finish()
            report["scientific_seconds_before_result_write"] = time.monotonic() - started
            report["status"] = ("PASSED_SINGLE_CONTEXT_UPDATE" if report["passed"] else
                "COMPLETED_WITHOUT_ACCEPTED_CONTEXT_UPDATE" if report["execution_complete"] else
                "FAILED_OR_PARTIAL")
            evidence.document("RESULT.json", report)
        except BaseException as error:
            report["passed"] = False
            evidence.record_retention_failure("final_result", error)
            evidence.finish()
    return report
