"""Finite step-major states; incomplete work is never a rejected candidate."""
from backtrack_math import SEEDS, need
from staged_decision import validate_decision

CHECKS = {"root_net_CE_strict_increase", "mean_quality_nondecrease",
          "mean_pixel_error_nonincrease", "actual_reference_Armijo_quarter", "mean_path_MAC_nonincrease"}
WORD_STATUS = {"word_reference_qualified", "word_reference_rejected", "word_reference_bounds_unresolved"}
FINAL_SLOT = {"word_reference_rejected", "word_reference_bounds_unresolved",
              "cheap_rejected", "evaluated_rejected", "accepted",
              "not_run_after_first_accept", "failed_incomplete", "not_run_due_failure",
              }


class Search:
    def __init__(self, candidates):
        need(set(candidates) == set(SEEDS), "three_fixed_candidate_tables")
        self.candidates, self.slots, self.selected = candidates, {}, {}
        self.active, self.failed, self.cursor = None, None, 0
        self.order = [(seed, k) for k in range(8) for seed in SEEDS]
        for seed in SEEDS:
            need(len(candidates[seed]) == 8
                 and [(v["seed"], v["k"]) for v in candidates[seed]]
                     == [(seed, k) for k in range(8)], "frozen_eight_candidate_order")
            need(all(v["schema"]=="hepta.e96.robust-vertex.word-slot.v1"
                     and v["status"] in WORD_STATUS and type(v["qualified"]) is bool
                     and v["qualified"] is (v["status"]=="word_reference_qualified")
                     and v["reference_rows_checked"]==2048
                     and v["all_original_rows_rechecked_on_actual_stored_step"] is True
                     for v in candidates[seed]),"complete_fixed_word_statuses_without_assumed_success")
            for k, value in enumerate(candidates[seed]):
                need(type(value["qualified"]) is bool, "boolean_candidate_qualification")
                self.slots[(seed, k)] = dict(seed=seed, k=k, state="planned",
                    qualified=value["qualified"], word_reference_status=value["status"],
                    physical_attempted=False, decision=None)

    def next(self):
        need(self.active is None and self.failed is None, "one_active_trial_no_failed_resume")
        while self.cursor < len(self.order):
            key = self.order[self.cursor]
            self.cursor += 1
            seed, k = key
            row = self.slots[key]
            if seed in self.selected:
                row["state"] = "not_run_after_first_accept"
            elif not row["qualified"]:
                row["state"] = row["word_reference_status"]
            else:
                row["state"] = "reserved"
                self.active = key
                return self.candidates[seed][k]
        return None

    def launched(self):
        need(self.active is not None and self.slots[self.active]["state"] == "reserved",
             "one_launch_after_reservation")
        self.slots[self.active].update(state="running", physical_attempted=True)

    def complete(self, decision, restored, evidence_closed):
        need(self.active is not None and self.slots[self.active]["state"] == "running"
             and restored is True and evidence_closed is True and type(decision["accepted"]) is bool
             and set(decision["checks"]) == CHECKS,

             "complete_closed_trial_before_selection")
        validate_decision(decision)
        row = self.slots[self.active]
        row.update(state=decision["disposition"], decision=decision)
        if decision["accepted"]:
            seed, k = self.active
            need(seed not in self.selected, "first_accepted_only")
            self.selected[seed] = k
        self.active = None

    def fail(self, failure):
        need(self.failed is None and type(failure) is dict
             and set(failure) == {"type", "message", "traceback"}
             and all(type(v) is str for v in failure.values()) and bool(failure["type"]),
             "first_structured_search_failure_retained")
        self.failed = failure
        if self.active is not None:
            self.slots[self.active].update(state="failed_incomplete", failure=failure)
            self.active = None
        for row in self.slots.values():
            if row["state"] == "planned":
                row["state"] = "not_run_due_failure"

    def report(self):
        complete = self.failed is None and self.active is None and self.cursor == len(self.order)
        if complete:
            need(all(row["state"] in FINAL_SLOT for row in self.slots.values()), "all_slots_disposed")
        seeds = {}
        for seed in SEEDS:
            rows = [self.slots[(seed, k)] for k in range(8)]
            attempted=any(r["physical_attempted"] for r in rows)
            unresolved=any(r["word_reference_status"]=="word_reference_bounds_unresolved" for r in rows)
            status = ("accepted" if seed in self.selected and complete else "provisional_selection"
                      if seed in self.selected else "incomplete" if not complete
                      else "not_accepted_with_word_reference_unresolved" if unresolved
                      else "all_attempted_endpoints_rejected" if attempted else "all_word_slots_rejected")
            seeds[str(seed)] = dict(status=status, selected_k=self.selected.get(seed),
                accepted_for_retained_training_domain=complete and seed in self.selected,
                selection_provisional=not complete and seed in self.selected,
                started=attempted,word_reference_qualified_slots=[r["k"] for r in rows if r["qualified"]],
                word_reference_unresolved_slots=[r["k"] for r in rows
                    if r["word_reference_status"]=="word_reference_bounds_unresolved"],
                slots=rows, real_holdout_qualified=False, production_adopted=False)
        return dict(complete=complete, failed=self.failed, active=self.active, cursor=self.cursor,
            order=[dict(seed=s, k=k) for s, k in self.order], seeds=seeds,
            started_seeds=sorted({s for (s,k),r in self.slots.items() if r["physical_attempted"]}),
            physical_attempts=sum(r["physical_attempted"] for r in self.slots.values()),
            completed_trials=sum(r["state"] in {"accepted", "evaluated_rejected", "cheap_rejected"}
                                 for r in self.slots.values()),
            real_holdout_qualified=False, production_adopted=False)
