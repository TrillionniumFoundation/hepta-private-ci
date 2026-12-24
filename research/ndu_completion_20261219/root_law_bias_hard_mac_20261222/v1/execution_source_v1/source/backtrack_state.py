"""Finite step-major states; incomplete work is never a rejected candidate."""
from backtrack_math import SEEDS, need

CHECKS = {"root_net_CE_strict_increase", "mean_quality_nondecrease",
          "mean_pixel_error_nonincrease", "actual_reference_Armijo_quarter", "mean_path_MAC_nonincrease"}
FINAL_SLOT = {"qualification_rejected", "evaluated_rejected", "accepted",
              "not_run_after_acceptance", "failed_incomplete", "not_run_due_failure",
              "no_positive_reference_direction"}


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
            need(len({v["no_positive_reference_direction"] for v in candidates[seed]}) == 1
                 and all(type(v["no_positive_reference_direction"]) is bool for v in candidates[seed]),
                 "one_complete_LP_classification_per_seed")
            for k, value in enumerate(candidates[seed]):
                need(type(value["qualified"]) is bool, "boolean_candidate_qualification")
                self.slots[(seed, k)] = dict(seed=seed, k=k, state="planned",
                    qualified=value["qualified"], physical_attempted=False, decision=None)

    def next(self):
        need(self.active is None and self.failed is None, "one_active_trial_no_failed_resume")
        while self.cursor < len(self.order):
            key = self.order[self.cursor]
            self.cursor += 1
            seed, k = key
            row = self.slots[key]
            if seed in self.selected:
                row["state"] = "not_run_after_acceptance"
            elif self.candidates[seed][k]["no_positive_reference_direction"]:
                row["state"] = "no_positive_reference_direction"
            elif not row["qualified"]:
                row["state"] = "qualification_rejected"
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
             and set(decision["checks"]) == CHECKS
             and all(type(v) is bool for v in decision["checks"].values())
             and decision["accepted"] is all(decision["checks"].values()),
             "complete_closed_trial_before_selection")
        row = self.slots[self.active]
        row.update(state="accepted" if decision["accepted"] else "evaluated_rejected",
                   decision=decision)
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
            status = ("accepted" if seed in self.selected and complete else "provisional_selection"
                      if seed in self.selected else "no_positive_reference_direction"
                      if complete and self.candidates[seed][0]["no_positive_reference_direction"]
                      else "all_rejected" if complete else "incomplete")
            seeds[str(seed)] = dict(status=status, selected_k=self.selected.get(seed),
                accepted_for_retained_training_domain=complete and seed in self.selected,
                selection_provisional=not complete and seed in self.selected,
                slots=rows, real_holdout_qualified=False, production_adopted=False)
        return dict(complete=complete, failed=self.failed, active=self.active, cursor=self.cursor,
            order=[dict(seed=s, k=k) for s, k in self.order], seeds=seeds,
            physical_attempts=sum(r["physical_attempted"] for r in self.slots.values()),
            completed_trials=sum(r["state"] in {"accepted", "evaluated_rejected"}
                                 for r in self.slots.values()),
            real_holdout_qualified=False, production_adopted=False)
