"""Single bounded necessary-outer calculation; no executable module side effect."""
from catalog_contracts import Budget, need
from outer_domain import load_problem, LAWS, KIND
from outer_law import prepare
from necessary_outer import construct
from value_io import Evidence, canonical


def bounded_json(evidence, name, value, maximum):
    raw = canonical(value) + b"\n"
    need(len(raw) <= maximum, "declared complete JSON member byte ceiling")
    return evidence.save(name, raw)


def event(evidence, value):
    raw = canonical(value) + b"\n"
    existing = evidence.streams.get("EVENTS.jsonl", {}).get("bytes", 0)
    need(existing + len(raw) <= 1048576, "one MiB event-stream ceiling")
    evidence.event(value)


def count_gate(protocol, budget, computed):
    for name, expected in protocol["expected_complete_counts"].items():
        need(budget.counts[name] == expected, "complete outer count: " + name)
    c = budget.counts
    n = protocol["domain"]["states"]
    k = len(protocol["domain"]["laws"])
    legal = protocol["domain"]["expected_legal_action_members"]
    need(c["retained_actions"] + c["deleted_actions"] == legal,
         "every original legal action has one common retention decision")
    need(c["strict_deletion_reason_checks"] == c["deleted_actions"],
         "every deleted action has a complete strict-failure reason")
    need(c["outer_backup_intents"] == c["outer_backups_completed"] == k * legal and
         c["floor_comparisons"] == k * legal,
         "every legal action evaluated exactly once under every fixed law")
    need(c["component_argmax_comparisons"] == k * (c["retained_actions"] - n) and
         c["retained_upper_comparisons"] == k * c["retained_actions"],
         "complete per-component maxima and independent saved upper checks")
    need(c["fraction_fields_serialized"] == k * (legal + 2 * n),
         "all backups, floors and upper values serialized once per state record")
    need(computed["complete_full_graph"] and len(computed["state_records_descending"]) == n,
         "complete reverse-topological result before final qualification")


class StatePages:
    """Fixed 32-state pages; complete state prefixes are synced, never replayed."""
    def __init__(self, evidence, budget, limits):
        self.evidence, self.budget = evidence, budget
        self.limits = limits
        self.page_number = -1
        self.active = None
        self.active_rows = 0
        self.active_bytes = 0
        self.total_rows = 0
        self.pages = []
        self.state_locations = []

    def emit(self, record):
        # The actual byte check includes all JSON quotes/escapes and the newline.
        raw = canonical(record) + b"\n"
        need(len(raw) <= self.limits["state_record_bytes"], "bounded complete state record")
        if self.active is None:
            self.page_number += 1
            need(self.page_number < self.limits["maximum_pages"], "finite state-page count")
            self.active = "states/part_%02d.jsonl" % self.page_number
            self.active_rows, self.active_bytes = 0, 0
            self.evidence.start(self.active)
        need(self.active_rows < self.limits["states_per_page"] and
             self.active_bytes + len(raw) <= self.limits["page_bytes"], "bounded state page")
        location = {"state": record["state"], "page": self.active,
                    "line": self.active_rows, "byte_offset": self.active_bytes,
                    "bytes": len(raw)}
        self.evidence.append(self.active, raw, sync=True)
        self.active_rows += 1
        self.active_bytes += len(raw)
        self.total_rows += 1
        self.state_locations.append(location)
        self.budget.add("state_rows_written")
        if self.active_rows == self.limits["states_per_page"]:
            self.finish()

    def finish(self):
        if self.active is not None:
            pin = self.evidence.finish(self.active)
            self.pages.append({"pin": pin, "rows": self.active_rows})
            self.active = None
            self.active_rows, self.active_bytes = 0, 0
            self.budget.add("state_pages_completed")


def run(raw_inputs, protocol, output_root):
    need(protocol["schema"] == "hepta.fixed-law-necessary-action-outer.v1" and
         tuple(protocol["domain"]["laws"]) == LAWS,
         "new frozen scientific contract, exactly two original laws")
    budget = Budget(protocol["arithmetic_budget"])
    evidence = Evidence(output_root, protocol["output_limits"]["total_bytes"],
                        protocol["output_limits"]["per_file_bytes"])
    pages = StatePages(evidence, budget, protocol["state_pages"])
    completed_phases = []
    problem = None
    result = None
    computed = None
    laws = {}
    try:
        event(evidence, {"event": "OUTER_WORKER_STARTED", "scientific_key": protocol["scientific_key"],
                        "domain_kind": KIND, "new_model_or_parameter_queries": 0})
        problem = load_problem(raw_inputs, protocol["inputs"], protocol["domain"], budget)
        bounded_json(evidence, "INPUT_DOMAIN_BINDING.json", {
            "domain_kind": problem.kind, "domain_digest": problem.digest,
            "case_id": problem.case_id, "states": problem.n, "root": problem.root,
            "world_sha256": problem.world_sha256,
            "source_catalog_domain_digest": problem.source_domain_digest,
            "source_law_identities": dict(problem.source_law_identities),
            "initial_actions": "ALL_TRUE_ORIGINAL_MASK_ENTRIES",
            "floors": "ORIGINAL_FULL_R3_VALUES", "qualified_inner_used_as_A0": False,
            "qualified_reference": dict(problem.qualification),
            "inputs": {name: {k: p[k] for k in ("bytes", "sha256")}
                       for name, p in problem.input_pins.items()}}, 262144)
        completed_phases.append("complete_original_and_actual_qualification_bindings")
        event(evidence, {"event": "INPUTS_BOUND", "domain_digest": problem.digest,
                        "budget": budget.snapshot()})
        for name in LAWS:
            event(evidence, {"event": "LAW_PREPARE_INTENT", "law": name})
            laws[name] = prepare(problem, name, budget)
            event(evidence, {"event": "LAW_PREPARE_COMPLETED", "law": name,
                            "law_identity": laws[name].identity,
                            "source_law_identity": laws[name].source_identity,
                            "raw_law_digest": laws[name].raw_digest,
                            "budget": budget.snapshot()})
        completed_phases.append("two_original_raw_laws_new_normalization")
        event(evidence, {"event": "REVERSE_TOPOLOGICAL_OUTER_INTENT",
                        "states": problem.n, "all_legal_actions": 1173})
        computed = construct(problem, laws, budget, pages.emit)
        pages.finish()
        completed_phases.append("necessary_outer_recursion_returned")
        bounded_json(evidence, "STATE_PAGE_INDEX.json", {"pages": pages.pages,
            "state_locations": pages.state_locations, "rows": pages.total_rows,
            "complete_full_graph": computed["complete_full_graph"],
            "direction": "strict_reverse_topological",
            "every_completed_state_contains_all_laws_and_all_original_legal_actions": True}, 262144)
        if computed["first_empty_record"] is not None:
            bounded_json(evidence, "FIRST_EMPTY_STATE.json", computed["first_empty_record"], 131072)
        if computed["complete_full_graph"]:
            count_gate(protocol, budget, computed)
            bounded_json(evidence, "NECESSARY_ACTION_SETS.json", {
                "domain_kind": problem.kind, "domain_digest": problem.digest,
                "case_id": problem.case_id, "states": problem.n, "root": problem.root,
                "world_sha256": problem.world_sha256,
                "source_law_identities": dict(problem.source_law_identities),
                "outer_law_identities": {name: laws[name].identity for name in LAWS},
                "floor_input_pins": {name: {k: problem.input_pins[name][k]
                                           for k in ("bytes", "sha256")}
                                     for name in ("reference_r3_independent_VALUES.json.gz",
                                                  "reference_r3_learned_VALUES.json.gz")},
                "rows": [{"state": s, "actions": list(actions)}
                         for s, actions in enumerate(computed["all_retained_action_sets"])],
                "qualified": computed["invariants_passed"],
                "semantics": "necessary all-state floor action envelope under both fixed laws",
                "actions_are_sufficiently_safe": False,
                "nonempty_proves_common_policy_feasibility": False,
                "parameter_family_or_Actor_qualified": False,
                "new_policy_or_candidate_selected": False}, 262144)
        budget.check()
        result = {
            "schema": protocol["schema"], "scientific_key": protocol["scientific_key"],
            "status": computed["status"], "worker_passed": computed["invariants_passed"],
            "execution_contract_status": "entry_and_parent_ending_guards_pending",
            "domain_kind": problem.kind, "domain_digest": problem.digest,
            "case_id": problem.case_id, "states": problem.n, "root": problem.root,
            "laws": list(LAWS), "complete_full_graph": computed["complete_full_graph"],
            "completed_phases": completed_phases,
            "completed_state_records": len(computed["state_records_descending"]),
            "states_with_upper": len(computed["states_with_upper_descending"]),
            "first_empty_state": (None if computed["first_empty_record"] is None
                                  else computed["first_empty_record"]["state"]),
            "invariant_failure_count": len(computed["invariant_failures"]),
            "all_invariant_failure_rows_saved_in_state_pages": True,
            "all_deleted_action_backups_and_failure_laws_saved": True,
            "known_reference_feasible_from_completed_originals": True,
            "new_problem_infeasibility_admitted": False,
            "component_argmax_is_common_candidate": False,
            "original_baseline_backups_repeated": 0,
            "original_evaluate_calls": 0, "policy_BFS_calls": 0,
            "head_Actor_native_model_calls": 0, "training_optimizer_calls": 0,
            "parameter_queries": 0, "new_policies_or_checkpoints": 0,
            "Q_family_or_NDU_or_deployment_qualified": False,
            "budget": budget.snapshot(), "state_pages": pages.pages}
    except BaseException as error:
        result = {"schema": protocol.get("schema"), "scientific_key": protocol.get("scientific_key"),
            "status": "FAILED_WITH_RETAINED_OUTER_PREFIX", "worker_passed": False,
            "execution_contract_status": "entry_and_parent_ending_guards_pending",
            "error": type(error).__name__ + ": " + str(error),
            "completed_phases": completed_phases, "state_rows_written": pages.total_rows,
            "completed_pages": pages.pages, "budget": budget.snapshot(),
            "inflight_original_prepare_or_row_work_may_exceed_completed_counts": True,
            "complete_outer_or_interval_conclusion_claimed": False,
            "automatic_retry_authorized": False}
        try:
            event(evidence, {"event": "OUTER_EXCEPTION", "error": result["error"],
                            "budget": budget.snapshot()})
        except BaseException:
            pass
    finally:
        try:
            event(evidence, {"event": "OUTER_WORKER_TERMINAL", "status": result["status"],
                            "state_rows_written": pages.total_rows})
            if "EVENTS.jsonl" in evidence.streams:
                evidence.finish("EVENTS.jsonl")
            bounded_json(evidence, "RESULT.json", result, 65536)
            bounded_json(evidence, "OUTPUT_MANIFEST.json", {
                "schema": "hepta.necessary-outer.output-manifest.v1",
                "files": [evidence.records[name] for name in sorted(evidence.records)],
                "manifest_self_excluded": True,
                "unfinished_page_is_raw_prefix_not_a_completed_page": True}, 65536)
        finally:
            evidence.close_open()
    return result
