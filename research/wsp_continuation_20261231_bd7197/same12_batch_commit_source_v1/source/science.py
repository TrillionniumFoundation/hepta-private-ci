"""Once-only same12 DIRECT / 128-projection PGD scientific orchestration.
The process owner supplies verified immutable inputs, runtime, evidence, deadlines.
"""
from .rational import Arithmetic, Q, LimitStop, need, digest
from . import dense_qp as S
from . import independent_dense_check as K
from . import supervised_problem as P
from . import fixed_realization as F
from . import payload_check as W
from . import bp_phase as BP
from . import autodiff_fixtures as AD
import hashlib
import time
from .phase_metrics import phase

_STARTED = False
FIXTURE_SECONDS = 5.0
SETUP_SECONDS = 30.0
ARM_SECONDS = 240.0

def delta(after, before):
    return {key: value-before.get(key, 0) for key, value in after.items()
            if value != before.get(key, 0)}

def run(archive_raw, deadline, evidence, counts):
    global _STARTED
    need(not _STARTED and not counts, "FRESH_ONCE_SCIENCE")
    _STARTED = True
    a = Arithmetic(deadline, counts)
    metrics = evidence.metrics
    start_wall, start_cpu = time.monotonic(), time.process_time()
    a.arm_deadline = min(deadline, start_wall + FIXTURE_SECONDS)
    with phase(metrics, "fixtures"):
        fixtures = AD.run(a, evidence.emit, evidence.save)
    evidence.commit_barrier("fixtures_acceptance")
    a.due()
    evidence.save("AD_FIXTURE_SUMMARY.public.json", fixtures)
    fixture_cost = {"wall_prefix_seconds": time.monotonic()-start_wall,
                    "cpu_prefix_seconds": time.process_time()-start_cpu,
                    "counts": dict(counts),
                    "semantic_TRAIN_decoding_before_fixtures": 0}
    evidence.save("AD_FIXTURE_COST.public.json", fixture_cost)
    a.arm_deadline = min(deadline, time.monotonic() + SETUP_SECONDS)
    with phase(metrics, "shared_construct"):
        problem = P.construct(archive_raw, a, evidence.emit, evidence.save)
    with phase(metrics, "shared_prepare"):
        context = F.prepare(problem, a)
    with phase(metrics, "shared_anchor_objective"):
        anchor_objective = P.objective_value(problem, problem["a0"], a, evidence.emit, "SHARED_ANCHOR")
    evidence.save("ANCHOR_OBJECTIVE.private.json", anchor_objective)
    evidence.save_bytes("ORIGINAL_CURRENT.f32le", problem["data"]["current_raw"])
    evidence.save_bytes("ORIGINAL_PARENT.f32le", problem["data"]["parent_raw"])
    evidence.commit_barrier("shared_acceptance")
    a.due()
    shared = {"wall_prefix_seconds": time.monotonic()-start_wall,
              "cpu_prefix_seconds": time.process_time()-start_cpu, "counts": dict(counts),
              "shared_setup_is_charged_once_and_reported_separately": True}
    evidence.save("SHARED_SETUP_COST.private.json", shared)
    a.arm_deadline = None
    arms = {}
    for label in ("DIRECT", "BP"):
        arm_start, cpu_start = time.monotonic(), time.process_time()
        before = dict(counts)
        a.arm_deadline = min(deadline, arm_start + ARM_SECONDS)
        evidence.emit("ARM_INTENT", {"arm": label, "start": problem["a0"],
              "acceptance_deadline_seconds": ARM_SECONDS, "same_original_domain": True})
        completed, reason, endpoint, checked, realization, endpoint_objective = False, None, None, None, None, None
        try:
            a.due()
            if label == "DIRECT":
                with phase(metrics, "direct_solve"):
                    result = S.solve(problem["Q"], problem["f"], problem["rows"], problem["a0"],
                                     a, evidence.emit, "DIRECT")
                with phase(metrics, "direct_kkt"):
                    checked = K.verify(problem["Q"], problem["f"], problem["rows"], result["point"],
                                       result["dual"], a, evidence.emit, "DIRECT", full_slacks=True)
                evidence.save("DIRECT_DENSE_KKT.private.json", checked)
                endpoint = result["point"]
                with phase(metrics, "direct_endpoint_objective"):
                    endpoint_objective = P.objective_value(problem, endpoint, a, evidence.emit, "DIRECT_ENDPOINT")
                evidence.save("DIRECT_ENDPOINT_OBJECTIVE.private.json", endpoint_objective)
            else:
                with phase(metrics, "bp_run"):
                    result = BP.run(problem, a, evidence.emit, evidence.save,
                                    warm_working=True, schur_projection=True, metrics=metrics)
                endpoint = result["point"]
                endpoint_objective = result["diagnostics"][128]
            with phase(metrics, "direct_realize" if label == "DIRECT" else "bp_realize"):
                realization = F.realize(context, endpoint, a, evidence.emit, label)
            evidence.save(label+"_F32_PHYSICAL.private.json", realization["physical"])
            evidence.save(label+"_F32_SELECTION.private.json",
                {k: v for k, v in realization.items() if k not in ("raw", "physical")})
            if realization["identity_bytes"]:
                final_objective = dict(anchor_objective)
                final_objective["label"] = label+"_F32_IDENTITY_REUSED_SHARED_ANCHOR"
                final_objective["new_objective_call_performed"] = False
            else:
                with phase(metrics, "direct_final_objective" if label == "DIRECT" else "bp_final_objective"):
                    final_objective = P.objective_value(problem, realization["point"], a,
                                                        evidence.emit, label+"_F32_FINAL")
                final_objective["new_objective_call_performed"] = True
            evidence.save(label+"_F32_OBJECTIVE.private.json", final_objective)
            evidence.commit_barrier(label+"_acceptance")
            a.due()
            completed = True
            raw = realization["raw"]
            selected = realization["point"]
        except LimitStop as error:
            reason = str(error)
            # Earlier diagnostics are retained but never used as a fallback winner.
            raw, selected = problem["data"]["current_raw"], problem["a0"]
            final_objective = dict(anchor_objective)
            evidence.emit("ARM_INCOMPLETE_IDENTITY", {"arm": label, "reason": reason,
                "earlier_candidates_not_selected": True, "fallback_original_payload_sha256":
                hashlib.sha256(raw).hexdigest(), "not_a_domain_infeasibility_proof": True})
        finally:
            a.arm_deadline = None
        # These final files identify the actual selected field, including whole-arm failure.
        evidence.save_bytes(label+"_FINAL.f32le", raw)
        npy = W.npy_bytes(raw)
        evidence.save_bytes(label+"_FINAL.npy", npy)
        evidence.save_bytes(label+"_FINAL.npz", W.npz_bytes(npy, "hcsn.npy"))
        result_record = {"arm": label, "status": "COMPLETED" if completed else "INCOMPLETE_IDENTITY",
            "incomplete_reason": reason, "selected_point": selected,
            "selected_payload_sha256": hashlib.sha256(raw).hexdigest(),
            "selected_payload_bytes": len(raw), "identity_bytes": raw == problem["data"]["current_raw"],
            "same379_domain": True, "old48_fixed": True, "budget_anchor": "original_zero_q_parent",
            "action_protection_anchor": "original_current_primary",
            "selected_objective_value": final_objective["objective_value"],
            "continuous_original_objective_global_minimum_proved":
                bool(completed and label == "DIRECT"),
            "stored_F32_global_minimum_proved": False, "quality_or_NDU_improvement_proved": False,
            "continuous_endpoint_sha256": digest(endpoint) if endpoint is not None else None,
            "diagnostic_endpoint_retained_but_not_selected_on_failure": not completed and endpoint is not None,
            "count_delta": delta(counts, before),
            "wall_prefix_before_result_seconds": time.monotonic()-arm_start,
            "cpu_prefix_before_result_seconds": time.process_time()-cpu_start,
            "failure_identity_qualification_source": "INDEPENDENT_CONSTRUCTION.private.json" if not completed else None,
            "no_new_full379_check_claim_for_failure_identity_reuse": not completed}
        evidence.save(label+"_ARM_RESULT.private.json", result_record)
        evidence.emit("ARM_RESOLVED", result_record)
        arms[label] = result_record
    both = all(record["status"] == "COMPLETED" for record in arms.values())
    if both:
        need(counts.get("qp_calls_returned") == counts.get("independent_KKT_completed") == 129,
             "ONE_DIRECT_PLUS128_PROJECTORS")
        need(counts.get("BP_backwards_returned") == counts.get("BP_projected_updates_completed") == 128,
             "EXACT_FIXED_BP_PLAN_COMPLETED")
    return {"schema": "hepta.same12.science-result.v5", "arms": arms,
        "both_fixed_arms_resolved": True, "both_optimizer_paths_completed": both,
        "all_requested_experiments_completed": both, "counts": dict(counts), "shared_setup": shared,
        "reverse_graph_fixtures": fixtures, "fixture_cost": fixture_cost,
        "primary_method_comparison_status": "COMPLETED_COMPARABLE" if both else "INCOMPLETE_NOT_COMPARABLE",
        "identity_fallback_is_not_a_failed_arm_quality_ranking": True,
        "comparison": "SAME12_EXACT_DIRECT_VS_128_SCALAR_F64_REVERSE_MODE_EXACT_PROJECTED_GD",
        "C_score_calls": 0, "encoder_filter_calls": 0, "new_samples": 0,
        "exposed64_semantic_reads": 0, "fresh_holdout_rows": 0,
        "task_RNG_calls_requested": 0, "task_backend_uses_RNG": False,
        "framework_imports": 0, "same_Torch_execution_claimed": False,
        "quality_admission": False, "production_adoption": False,
        "optimizer_compute_matched": False, "wall_clock_matched_actual_claimed": False,
        "mathematical_PGD_convergence_with_F64_view_gradients_claimed": False,
        "actual_consumer_followup_requires_new_owner": True,
        "known_training_accuracy_upper_bound": "362/384 conditional on actual final action guards; reachability not proved",
        "original_all354_protections_preserved": True}
