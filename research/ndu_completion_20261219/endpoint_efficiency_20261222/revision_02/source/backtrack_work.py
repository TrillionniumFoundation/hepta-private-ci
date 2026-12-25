"""Pre-admit complete trial budgets; fold actual returned records without invented reverse MACs."""
from backtrack_math import SEEDS, need

FIELDS = ("attempts", "completed", "dense_attempted", "dense_returned", "dense_validated",
          "macs_attempted", "macs_returned", "generator_macs", "actor_macs",
          "reverse_attempted", "reverse_returned", "reverse_validated",
          "reverse_wall_ns", "reverse_cpu_ns", "nodes_attempted", "nodes_returned")
UNIT = {"reference": dict(attempts=0, dense=0, macs=0, reverse=0, nodes=0),
        "witness": dict(attempts=10, dense=82, macs=111872, reverse=0, nodes=34),
        "endpoint": dict(attempts=1024, dense=393216, macs=661946368, reverse=0, nodes=144384)}
PROOF = dict(array_node_bindings=144384, table_consistency_checks=144384,
    endpoint_laws=1024, leaf_numerators=327680, reward_score_attempts=327680,
    new_reward_evaluations=327680, new_qplus_CE_interval_calls=1024,
    mac_integer_identity_rows=512, mac_integer_prefix_terms=5120)
DYNAMIC = "new_reward_exp_keys"


class Work:
    def __init__(self):
        self.phases = {k: dict.fromkeys(FIELDS, 0) for k in UNIT}
        self.proof, self.rows, self.volumes = dict.fromkeys((*PROOF, DYNAMIC), 0), 0, 0
        self.reservations, self.active, self.before = [], None, None

    def reserve(self, seed, k):
        need(self.active is None and seed in SEEDS and type(k) is int and 0 <= k < 8
             and len(self.reservations) < 24
             and not any(r["seed"] == seed and r["k"] == k for r in self.reservations),
             "finite_trial_admission_before_physical_work")
        item = dict(index=len(self.reservations), seed=seed, k=k, complete=False,
                    reserved={p: dict(v) for p, v in UNIT.items()})
        self.reservations.append(item)
        self.active = item
        self.before = dict(phases={p: dict(v) for p, v in self.phases.items()},
                           proof=dict(self.proof), rows=self.rows, volumes=self.volumes)
        return dict(item)

    def observe(self, phase, record):
        need(self.active is not None and phase in ("witness", "endpoint"),
             "physical_record_has_active_reservation")
        data = record.get("path", {}) if phase == "witness" else record
        dense = data.get("dense", {})
        calls, reverse, nodes = dense.get("calls", []), data.get("reverse_calls", []), data.get("nodes", [])
        values = dict(attempts=1, completed=int(record.get("complete") is True),
            dense_attempted=len(calls), dense_returned=sum(c.get("operation_returned") is True for c in calls),
            dense_validated=sum(c.get("returned") is True for c in calls),
            macs_attempted=dense.get("attempted_macs", 0), macs_returned=dense.get("returned_macs", 0),
            generator_macs=dense.get("generator_macs", 0), actor_macs=dense.get("actor_macs", 0),
            reverse_attempted=len(reverse), reverse_returned=sum(c.get("operation_returned") is True for c in reverse),
            reverse_validated=sum(c.get("validated") is True for c in reverse),
            reverse_wall_ns=sum(c.get("wall_ns", 0) for c in reverse),
            reverse_cpu_ns=sum(c.get("cpu_ns", 0) for c in reverse),
            nodes_attempted=len(nodes), nodes_returned=sum(n.get("returned") is True for n in nodes))
        need(set(values) == set(FIELDS) and all(type(v) is int and v >= 0 for v in values.values()),
             "actual_work_integers")
        for key, value in values.items():
            self.phases[phase][key] += value
        current, before, cap = self.phases[phase], self.before["phases"][phase], UNIT[phase]
        need(all(current[field] - before[field] <= cap[name] for field, name in
                 (("attempts", "attempts"), ("dense_attempted", "dense"),
                  ("macs_attempted", "macs"), ("reverse_attempted", "reverse"),
                  ("nodes_attempted", "nodes"))), "within_admitted_trial_work")

    def finish(self):
        need(self.active is not None, "one_active_trial_finish")
        for phase, cap in UNIT.items():
            values = {k: self.phases[phase][k] - self.before["phases"][phase][k] for k in FIELDS}
            need(values["attempts"] == values["completed"] == cap["attempts"]
                 and values["dense_attempted"] == values["dense_returned"] == values["dense_validated"] == cap["dense"]
                 and values["macs_attempted"] == values["macs_returned"] == cap["macs"]
                 and values["generator_macs"] + values["actor_macs"] == cap["macs"]
                 and values["reverse_attempted"] == values["reverse_returned"] == values["reverse_validated"] == 0
                 and values["nodes_attempted"] == values["nodes_returned"] == cap["nodes"],
                 "complete_reserved_trial:" + phase)
        need(all(self.proof.get(k, 0) - self.before["proof"].get(k, 0) == v for k, v in PROOF.items())
             and self.rows - self.before["rows"] == 512 and self.volumes - self.before["volumes"] == 16,
             "complete_trial_proof_and_volumes")
        need(set(self.proof) == set(PROOF) | {DYNAMIC}
             and all(type(v) is int and v >= 0 for v in self.proof.values())
             and 512 <= self.proof[DYNAMIC] - self.before["proof"][DYNAMIC] <= 512 * 640,
             "registered_known_dynamic_reward_keys_per_complete_trial")
        self.active["complete"] = True
        self.active = None
        self.before = None

    def check(self, completed):
        need(self.active is None and completed == len(self.reservations) <= 24
             and all(v["complete"] is True for v in self.reservations), "all_trial_reservations_closed")
        for phase, cap in UNIT.items():
            values = self.phases[phase]
            need(values["attempts"] == values["completed"] == completed * cap["attempts"]
                 and values["dense_returned"] == completed * cap["dense"]
                 and values["macs_returned"] == completed * cap["macs"]
                 and values["nodes_returned"] == completed * cap["nodes"], "complete_bounded_work")
        need(self.rows == completed * 512 and self.volumes == completed * 16
             and set(self.proof) == set(PROOF) | {DYNAMIC}
             and all(self.proof[key] == completed * unit for key, unit in PROOF.items())
             and completed * 512 <= self.proof[DYNAMIC] <= completed * 512 * 640, "all_saved_pairs")

    def report(self):
        return dict(phases={p: dict(v) for p, v in self.phases.items()},
            totals={k: sum(v[k] for v in self.phases.values()) for k in FIELDS},
            proof=dict(self.proof), pair_rows=self.rows, volumes=self.volumes,
            reservations=[dict(r) for r in self.reservations],
            active_reservation=None if self.active is None else dict(self.active),
            reverse_macs=None, optimizer_steps=0, sampler_draws=0,
            upstream_reverse_API_calls=4608, new_reverse_API_calls=0,
            scope="Actual records and pre-admitted trial ceilings are separate. All process/IO/interval CPU is additional measured scope; this is not BP-free.")
