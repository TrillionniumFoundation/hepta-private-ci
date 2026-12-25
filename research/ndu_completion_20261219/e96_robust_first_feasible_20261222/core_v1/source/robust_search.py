"""Original24 slots, retained10 results, at most14 first-time physical trials."""
from e96_search import Search as OriginalSearch
from backtrack_math import SEEDS, need
from robust_decision import combine


class Search(OriginalSearch):
    def __init__(self, candidates, retained):
        super().__init__(candidates)
        need(type(retained) is dict and len(retained) == 10
             and set(retained) <= set(self.order), "exact_ten_closed_old_slots")
        self.retained, self.reused, self.new_completed = retained, [], 0
        for key, value in retained.items():
            need(value["seed"] == key[0] and value["k"] == key[1]
                 and value["proposal"] == candidates[key[0]][key[1]]
                 and value["complete"] is True and value["restored"] is True
                 and value["evidence_closed"] is True, "same_closed_candidate_and_old_evidence")
            decision = combine(value["decision"], value["certificate"])
            need(decision["accepted"] is False and decision["disposition"] == "rejected",
                 "this_protocol_starts_after_all_ten_old_nine_gate_rejections")
        for row in self.slots.values():
            row.update(retained_evidence_consumed=False, robust_decision=None,
                       source_kind=None, actual_physical_work_this_run=False)

    def next(self):
        need(self.active is None and self.failed is None, "one_successor_trial_no_failed_resume")
        while self.cursor < len(self.order):
            key = self.order[self.cursor]
            self.cursor += 1
            seed, k = key
            row = self.slots[key]
            if seed in self.selected:
                row["state"] = "not_run_after_first_accept"
            elif not row["qualified"]:
                row["state"] = row["word_reference_status"]
            elif key in self.retained:
                old = self.retained[key]
                decision = combine(old["decision"], old["certificate"])
                row.update(state="retained_rejected", decision=old["decision"],
                    robust_decision=decision, retained_evidence_consumed=True,
                    source_kind="closed_previous_run", source=old["source"])
                self.reused.append(key)
            else:
                need(sum(r["physical_attempted"] for r in self.slots.values()) < 14,
                     "only_original_fourteen_never_run_slots")
                row.update(state="reserved", source_kind="new_owned_trial")
                self.active = key
                return self.candidates[seed][k]
        return None

    def launched(self):
        need(self.active not in self.retained, "never_replay_a_closed_old_slot")
        super().launched()
        self.slots[self.active]["actual_physical_work_this_run"] = True

    def complete(self, decision, restored, evidence_closed, certificate):
        need(self.active is not None and self.slots[self.active]["state"] == "running"
             and restored is True and evidence_closed is True, "closed_new_trial_before_nine_gate_selection")
        joined = combine(decision, certificate)
        row = self.slots[self.active]
        row.update(state=joined["disposition"], decision=decision, robust_decision=joined)
        if joined["accepted"]:
            seed, k = self.active
            need(seed not in self.selected, "first_nine_gate_acceptance")
            self.selected[seed] = k
        self.new_completed += 1
        self.active = None

    def report(self):
        complete = self.failed is None and self.active is None and self.cursor == 24
        final = {"accepted", "rejected", "robust_unresolved", "retained_rejected",
                 "not_run_after_first_accept", "word_reference_rejected",
                 "word_reference_bounds_unresolved"}
        if complete:
            need(all(r["state"] in final for r in self.slots.values())
                 and set(self.reused) == set(self.retained) and len(self.reused) == 10
                 and self.new_completed <= 14, "complete_new_protocol_without_lost_historical_slot")
        seeds = {}
        for seed in SEEDS:
            rows = [self.slots[(seed, k)] for k in range(8)]
            unresolved = any(r["state"] in ("robust_unresolved", "word_reference_bounds_unresolved")
                             for r in rows)
            status = ("accepted" if seed in self.selected and complete else
                      "provisional_selection" if seed in self.selected else "incomplete" if not complete else
                      "no_certified_slot_with_unresolved" if unresolved else "all_finite_slots_rejected")
            seeds[str(seed)] = dict(status=status, selected_k=self.selected.get(seed),
                accepted_for_retained_training_domain=complete and seed in self.selected,
                selection_provisional=not complete and seed in self.selected,
                started=any(r["physical_attempted"] for r in rows), slots=rows,
                real_holdout_qualified=False, production_adopted=False)
        return dict(schema="hepta.e96.robust-first-feasible.search.v1",
            complete=complete, failed=self.failed, active=self.active, cursor=self.cursor,
            order=[dict(seed=s, k=k) for s, k in self.order], seeds=seeds,
            started_seeds=sorted({s for (s, k), r in self.slots.items() if r["physical_attempted"]}),
            physical_attempts=sum(r["physical_attempted"] for r in self.slots.values()),
            completed_trials=self.new_completed, retained_trials=len(self.reused),
            retained_order=[dict(seed=s, k=k) for s, k in self.reused],
            maximum_new_trials=14, maximum_historical_trials=10,
            old_five_gate_decisions_changed=False, real_holdout_qualified=False, production_adopted=False)
