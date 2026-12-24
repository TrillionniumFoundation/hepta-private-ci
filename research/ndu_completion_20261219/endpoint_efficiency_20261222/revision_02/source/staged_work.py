"""Same physical trial ceilings; optional CE is reserved, measured and refolded separately."""
from backtrack_work import Work as PhysicalWork, UNIT, FIELDS, PROOF as OLD_PROOF, DYNAMIC
from backtrack_math import need

FIXED = {k: v for k, v in OLD_PROOF.items() if k != "new_qplus_CE_interval_calls"}
FIXED["CE_staged_payload_bytes"] = 13107200
CE = dict(new_qplus_CE_interval_calls=1024, CE_rows_completed=512)
CE_CAPACITY = dict(pair_rows=512, endpoint_CE_calls=1024, exp_keys=327680, staged_payload_bytes=13107200)


class Work(PhysicalWork):
    def __init__(self):
        super().__init__()
        self.proof = dict.fromkeys((*FIXED, *CE, DYNAMIC), 0)

    def reserve(self, seed, k):
        super().reserve(seed, k)
        self.active.update(CE_capacity=dict(CE_CAPACITY), CE_evaluated=None)
        return dict(self.active)

    def finish(self, summary):
        need(self.active is not None and summary["CE_evaluation_status"] in ("evaluated", "not_evaluated"),
             "one_active_staged_trial_finish")
        enabled = summary["CE_evaluation_status"] == "evaluated"
        need(summary["CE_rows_completed"] == 512 * int(enabled)
             and (all(summary["cheap_actual_checks"].values()) is enabled),
             "CE_executed_exactly_after_all_cheap_gates")
        for phase, cap in UNIT.items():
            values = {k: self.phases[phase][k] - self.before["phases"][phase][k] for k in FIELDS}
            need(values["attempts"] == values["completed"] == cap["attempts"]
                 and values["dense_attempted"] == values["dense_returned"] == values["dense_validated"] == cap["dense"]
                 and values["macs_attempted"] == values["macs_returned"] == cap["macs"]
                 and values["generator_macs"] + values["actor_macs"] == cap["macs"]
                 and values["reverse_attempted"] == values["reverse_returned"] == values["reverse_validated"] == 0
                 and values["nodes_attempted"] == values["nodes_returned"] == cap["nodes"],
                 "complete_reserved_physical_trial:" + phase)
        need(set(self.proof) == set(FIXED) | set(CE) | {DYNAMIC}
             and all(type(v) is int and v >= 0 for v in self.proof.values()),
             "exact_staged_proof_registry")
        delta = {k: v - self.before["proof"].get(k, 0) for k, v in self.proof.items()}
        need(all(delta[k] == v for k, v in FIXED.items())
             and all(delta[k] == int(enabled) * v for k, v in CE.items())
             and self.rows - self.before["rows"] == 512
             and self.volumes - self.before["volumes"] == 16,
             "complete_actual_optional_CE_and_physical_proof")
        need((512 <= delta[DYNAMIC] <= 327680) if enabled else delta[DYNAMIC] == 0,
             "real_exp_keys_or_no_exp_after_short_circuit")
        self.active.update(complete=True, CE_evaluated=enabled)
        self.active, self.before = None, None

    def check(self, completed):
        need(self.active is None and completed == len(self.reservations) <= 24
             and all(v["complete"] is True and type(v["CE_evaluated"]) is bool
                     and v["CE_capacity"] == CE_CAPACITY for v in self.reservations),
             "all_staged_reservations_closed")
        for phase, cap in UNIT.items():
            values = self.phases[phase]
            need(values["attempts"] == values["completed"] == completed * cap["attempts"]
                 and values["dense_attempted"] == values["dense_returned"] == values["dense_validated"]
                    == completed * cap["dense"]
                 and values["macs_attempted"] == values["macs_returned"] == completed * cap["macs"]
                 and values["nodes_attempted"] == values["nodes_returned"] == completed * cap["nodes"],
                 "same_complete_bounded_physical_work")
        ce_trials = sum(v["CE_evaluated"] for v in self.reservations)
        need(self.rows == completed * 512 and self.volumes == completed * 16
             and set(self.proof) == set(FIXED) | set(CE) | {DYNAMIC}
             and all(self.proof[k] == completed * v for k, v in FIXED.items())
             and all(self.proof[k] == ce_trials * v for k, v in CE.items())
             and ce_trials * 512 <= self.proof[DYNAMIC] <= ce_trials * 327680,
             "complete_counts_preserve_unexecuted_CE_zero")
