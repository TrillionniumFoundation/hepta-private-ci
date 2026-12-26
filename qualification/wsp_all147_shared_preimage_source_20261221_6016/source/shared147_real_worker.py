"""Source-only real all147 exact-word compilation; no CLI or implicit execution.

The reviewed entry must apply the fixed process envelope before calling run.
All new arithmetic, source bindings, serialization and failed prefixes count.
No native, Actor, body, Bellman/DP, optimizer, rank scan or candidate is called.
"""
import hashlib
import time
from collections import Counter
from io_support import need, checked_file, encoded
from planning_contracts import admit_real_saved_inputs
from all147_admission import KEY
from software_backend import ExactSoftwareBackend
from shared147_inverse import compile_bound_world
from bounded_trace_store import BoundedStore, StateTracePages
from policy_switch_structure import PolicySwitchStructure


class WorkBudget:
    def __init__(self, limits):
        need(limits["worker_cooperative_CPU_seconds"] == 40 and
             limits["worker_cooperative_wall_seconds"] == 55 and
             limits["high_level_operation_cap"] == 2000000 and
             limits["compiler_reference_operation_cap"] == 2000000,
             "one fixed finite arithmetic and cooperative budget")
        self.cpu_start, self.wall_start = time.process_time(), time.monotonic()
        self.limits, self.counts, self.total = limits, Counter(), 0

    def check(self):
        need(time.process_time() - self.cpu_start <= self.limits["worker_cooperative_CPU_seconds"],
             "cooperative worker CPU limit")
        need(time.monotonic() - self.wall_start <= self.limits["worker_cooperative_wall_seconds"],
             "cooperative worker wall limit")

    def hit(self, name, amount=1):
        self.check()
        need(type(amount) is int and amount >= 0 and self.total + amount <=
             self.limits["high_level_operation_cap"], "fixed high-level operation count")
        self.total += amount
        self.counts[name] += amount

    def report(self):
        return {"counts": dict(self.counts), "total_high_level_count": self.total,
            "worker_entry_CPU_increment_seconds": time.process_time() - self.cpu_start,
            "worker_entry_wall_seconds": time.monotonic() - self.wall_start,
            "worker_is_not_an_independent_watchdog": True}


def _reference_report(arithmetic):
    if arithmetic is None:
        return None
    return {"counts": dict(arithmetic.counts), "charged_operations": arithmetic.total,
        "operation_cap": arithmetic.cap, "max_normalized_numerator_bits": arithmetic.max_numerator_bits,
        "max_normalized_denominator_bits": arithmetic.max_denominator_bits}


def run(protocol, output_root):
    """Run at most once, after a frozen caller has set limits and verified itself."""
    need(protocol["scientific_key"] == KEY and protocol["source_only_at_preparation"] is True,
         "new all147 identity")
    budget = WorkBudget(protocol["limits"])
    store = BoundedStore(output_root)
    admission_progress = {}
    pages = backend = policies = admission = compiled = policy_summary = None
    failures = []
    complete = False
    try:
        # The current mathematical/source closure is read before any data model
        # binding. This does not replace the outer entry's load and ending gates.
        for name, pin in sorted(protocol["sources"].items()):
            budget.check()
            checked_file(pin)
            budget.hit("current_source_complete_byte_reads")
        problem, admission = admit_real_saved_inputs(protocol, budget.check, store.json,
                                                      admission_progress)
        backend = ExactSoftwareBackend(protocol["limits"]["compiler_reference_operation_cap"],
            budget.check, protocol["backend_source_sha256"], protocol["numeric_profile_sha256"])
        policies = PolicySwitchStructure(problem, budget)
        pages = StateTracePages(store, problem, admission["geometry_records"],
                                admission["geometry"], budget, policies)
        store.begin_events()

        def retain_state(record):
            pages.emit(record)
            # This is a nonexecuted-work estimate of one explicitly defined
            # independent algorithm: repeat that coordinate's entire fixed tail
            # and prefix inversion. It neither provides answers nor guides cuts.
            for family in record["families"]:
                kind = family["inverse_trace"]["kind"]
                if kind in ("variable_product", "zero_hidden"):
                    budget.counts["structural_independent_repeat_tail_inverse_estimate"] += (
                        49 - family["coordinate"] % 49)
                    budget.counts["structural_independent_feature_cases_estimated"] += 1
                elif kind == "variable_bias_direct":
                    budget.counts["structural_independent_direct_bias_estimate"] += 1
                budget.hit("structural_reference_cost_records_visited")

        compiled = compile_bound_world(problem, backend, budget, store.event, retain_state)
        need(budget.counts["states_completed"] == 319 and
             budget.counts["family_state_constraints_completed"] == 30305 and
             budget.counts["fixed_parent_literal_q_rows_completed"] == 957 and
             budget.counts["fixed_parent_mul_completed"] == 45936 and
             budget.counts["fixed_parent_add_completed"] == 46893 and
             store.event_rows == 63162 and pages.next_state == 319,
             "complete real state/family axis and fixed parent forward accounting")
        policy_bytes, policy_summary = policies.complete()
        store.put("POLICY_SWITCHES.bin", policy_bytes)
        store.json("POLICY_SWITCH_SUMMARY.json", policy_summary)
        store.json("ALL147_INVERSE_RESULT.json", compiled)
        complete = True
    except BaseException as exc:
        failures.append({"type": type(exc).__name__, "message": str(exc)[:2048],
                         "phase": admission_progress.get("stage", "before_admission")})
    finally:
        store.close_prefixes()
        if pages is not None:
            try:
                store.json("STATE_PAGE_INDEX.json", pages.index(), terminal=True)
            except BaseException as exc:
                failures.append({"type": type(exc).__name__, "message": str(exc)[:2048],
                                 "phase": "state_prefix_index"})
        ending_sources = False
        ending_inputs = False
        try:
            for pin in protocol["sources"].values():
                checked_file(pin)
            ending_sources = True
            for group in (protocol["inputs"], protocol["references"],
                          protocol["qualified_original_math_sources"]):
                for pin in group.values():
                    checked_file(pin)
                    budget.counts["ending_complete_input_or_reference_reads"] += 1
            checked_file(protocol["numeric_profile"])
            ending_inputs = True
        except BaseException as exc:
            failures.append({"type": type(exc).__name__, "message": str(exc)[:2048],
                             "phase": "ending_source_readback"})
    passed = complete and not failures and not store.poison and ending_sources and ending_inputs
    shared_inverse = (budget.counts.get("suffix_inverse_add_completed", 0) +
                      budget.counts.get("prefix_inverse_add_completed", 0))
    independent_estimate = budget.counts.get("structural_independent_repeat_tail_inverse_estimate", 0)
    result = {"schema": "hepta.shared147.real-inverse-compilation-result.v1", "scientific_key": KEY,
        "worker_passed": passed, "status": "ALL147_REAL_SAVED_INPUT_INVERSES_AND_POLICY_SWITCHES_COMPLETE"
                                             if passed else "FAILED_OR_INCOMPLETE_RETAINED_PREFIX",
        "complete_mathematical_compilation": complete, "ending_source_readback": ending_sources,
        "ending_input_reference_and_numeric_profile_readback": ending_inputs,
        "failures": failures, "admission_progress_stage": admission_progress.get("stage"),
        "admission_counts_including_failure": dict(admission_progress.get("counts", {})),
        "admission_numeric_reference": _reference_report(admission_progress.get("arithmetic")),
        "admission": None if admission is None else {k: admission[k] for k in ("receipt", "geometry")},
        "worker_cost": budget.report(),
        "compiler_exact_reference": _reference_report(None if backend is None else backend.arithmetic),
        "completed_state_records": 0 if pages is None else pages.next_state,
        "complete_families_only_if_all_states_finished": complete,
        "cost_comparison": {"actual_completed_shared_inverse_adds": shared_inverse,
            "structural_independent_repeat_tail_inverse_adds": independent_estimate,
            "structural_signed_difference": independent_estimate - shared_inverse,
            "independent_algorithm_was_executed": False, "CPU_speedup_claimed": False,
            "comparison_is_to_one_explicit_repeat_tail_algorithm_not_an_optimal_lower_bound": True,
            "full147_structural_max_per_state": {"shared_inverse_adds": 288,
                "independent_repeat_tail_inverse_adds": 3672, "direct_bias_cuts_both": 3},
            "actual95_families_and_legal_masks_may_give_smaller_or_negative_saving": True,
            "high_level_and_reference_ledgers_overlap_and_must_not_be_summed": True},
        "shared_input_parent": "563ac58c18ffc34e9f5914ec3ad02fa324622e734f8fb55efc266d69ed748a86",
        "body_H_source": "retained same-call e6 H48 with full unchanged nonQ lineage",
        "new_literal_seq48_row_evaluations": budget.counts.get("fixed_parent_literal_q_rows_completed", 0),
        "new_exact_inverse_arithmetic_is_counted_not_called_zero_science": True,
        "new_native_calls": 0, "new_Actor_calls": 0, "new_body_or_Belief_calls": 0,
        "new_backup_BFS_DP_training_optimizer_calls": 0, "new_rank_bisection_queries": 0,
        "new_parameter_or_checkpoint_candidates": 0, "old_qualifications_reexecuted": 0,
        "original_BLAS_policy_family_or_NDU_optimum_or_quality_improvement_claimed": False,
        "full_shared_algorithm_was_not_previously_qualified_by_tiny_synthetic_cases": True,
        "prior_unknown_jobs_replayed_or_relabelled": False,
        "evidence_before_result": store.manifest()}
    store.json("RESULT.json", result, terminal=True)
    store.json("EVIDENCE_MANIFEST.json", store.manifest(), terminal=True)
    return result
