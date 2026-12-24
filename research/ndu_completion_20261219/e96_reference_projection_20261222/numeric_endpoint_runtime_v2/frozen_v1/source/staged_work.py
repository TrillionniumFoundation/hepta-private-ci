"""One complete baseline origin per seed; hits have zero new forward/copy/compiler work."""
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
        self.cache_hits, self.origin_seeds = 0, set()
        self.cache_attempts, self.cache_node_attempted, self.cache_node_returned = 0, 0, 0

    def reserve(self, seed, k, reuse=False):
        need(type(reuse) is bool and (seed in self.origin_seeds) is reuse,
             "cache_work_admits_first_origin_then_hits")
        super().reserve(seed, k)
        self.before["cache_hits"] = self.cache_hits
        self.before["cache_attempts"] = self.cache_attempts
        self.active.update(CE_capacity=dict(CE_CAPACITY), CE_evaluated=None,
                           baseline_reuse=reuse, cached_baseline_rows=None)
        self.active["reserved"] = {p: self.cap(p) for p in UNIT}
        return dict(self.active)

    def cap(self, phase):
        value = dict(UNIT[phase])
        if phase == "endpoint" and self.active["baseline_reuse"]:
            value = {key: amount // 2 for key, amount in value.items()}
        return value

    def observe(self, phase, record):
        if phase == "endpoint" and record.get("baseline_evaluation", {}).get("kind") == "hit":
            evidence = record["baseline_evaluation"]
            need(self.active is not None and self.active["baseline_reuse"] is True
                 and record["spec"]["weight_role"] == "baseline"
                 and record["spec"]["seed"] == self.active["seed"] and "dense" not in record
                 and type(record["complete"]) is bool
                 and all(evidence[k] is False for k in
                         ("physical_forward_executed", "node_compilation_executed", "role_copy_executed")),
                 "explicit_reuse_not_a_new_physical_attempt")
            counts = record["cached_reference_nodes"]
            need(set(counts) == {"attempted", "returned"} and all(type(v) is int for v in counts.values())
                 and 0 <= counts["returned"] <= counts["attempted"] <= 141
                 and (not record["complete"] or counts["returned"] == counts["attempted"] == 141),
                 "actual_partial_or_complete_cached_reference_construction")
            self.cache_attempts += 1
            self.cache_hits += int(record["complete"])
            self.cache_node_attempted += counts["attempted"]
            self.cache_node_returned += counts["returned"]
            need(self.cache_attempts - self.before["cache_attempts"] <= 512, "bounded_baseline_cache_hits")
            return
        super().observe(phase, record)
        cap = self.cap(phase)
        need(all(self.phases[phase][field] - self.before["phases"][phase][field] <= cap[name]
                 for field, name in (("attempts", "attempts"), ("dense_attempted", "dense"),
                                     ("macs_attempted", "macs"), ("nodes_attempted", "nodes"))),
             "within_actual_origin_or_hit_trial_reservation")

    def finish(self, summary):
        need(self.active is not None and summary["CE_evaluation_status"] in ("evaluated", "not_evaluated"),
             "one_active_staged_trial_finish")
        enabled = summary["CE_evaluation_status"] == "evaluated"
        need(summary["CE_rows_completed"] == 512 * int(enabled)
             and (all(summary["cheap_actual_checks"].values()) is enabled),
             "CE_executed_exactly_after_all_cheap_gates")
        for phase in UNIT:
            cap = self.cap(phase)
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
        hits = self.cache_hits - self.before["cache_hits"]
        need(hits == self.cache_attempts - self.before["cache_attempts"]
             == 512 * int(self.active["baseline_reuse"]), "all_required_baseline_hits_observed")
        if not self.active["baseline_reuse"]:
            self.origin_seeds.add(self.active["seed"])
        self.active.update(complete=True, CE_evaluated=enabled, cached_baseline_rows=hits)
        self.active, self.before = None, None

    def check(self, completed):
        need(self.active is None and completed == len(self.reservations) <= 24
             and all(v["complete"] is True and type(v["CE_evaluated"]) is bool
                     and v["CE_capacity"] == CE_CAPACITY for v in self.reservations),
             "all_staged_reservations_closed")
        origins = sum(not r["baseline_reuse"] for r in self.reservations)
        need(origins == len(self.origin_seeds) and 0 <= origins <= 3
             and self.cache_hits == self.cache_attempts == 512 * (completed - origins)
             and self.cache_node_attempted == self.cache_node_returned == 141*self.cache_hits,
             "one_complete_origin_per_seed")
        for phase, cap in UNIT.items():
            multiplier = (completed + origins) if phase == "endpoint" else 2 * completed
            expected = {key: value * multiplier // 2 for key, value in cap.items()}
            values = self.phases[phase]
            need(values["attempts"] == values["completed"] == expected["attempts"]
                 and values["dense_attempted"] == values["dense_returned"] == values["dense_validated"]
                    == expected["dense"]
                 and values["macs_attempted"] == values["macs_returned"] == expected["macs"]
                 and values["nodes_attempted"] == values["nodes_returned"] == expected["nodes"],
                 "same_complete_bounded_physical_work")
        ce_trials = sum(v["CE_evaluated"] for v in self.reservations)
        need(self.rows == completed * 512 and self.volumes == completed * 16
             and set(self.proof) == set(FIXED) | set(CE) | {DYNAMIC}
             and all(self.proof[k] == completed * v for k, v in FIXED.items())
             and all(self.proof[k] == ce_trials * v for k, v in CE.items())
             and ce_trials * 512 <= self.proof[DYNAMIC] <= ce_trials * 327680,
             "complete_counts_preserve_unexecuted_CE_zero")

    def report(self):
        value = super().report()
        value["baseline_reuse"] = dict(origin_seeds=sorted(self.origin_seeds),
            cache_hit_attempts=self.cache_attempts, cached_baseline_rows=self.cache_hits,
            cached_reference_nodes_attempted=self.cache_node_attempted,
            cached_reference_nodes_returned=self.cache_node_returned,
            reused_rows_are_not_new_forward_or_compiler_calls=True)
        return value
