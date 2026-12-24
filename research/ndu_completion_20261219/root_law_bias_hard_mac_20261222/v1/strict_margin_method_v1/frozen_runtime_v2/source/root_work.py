"""Fold only returned attempt records; reverse work is counted and timed, never assigned invented MACs."""
from forward_ledger import need

PLAN = {
    "reference": dict(attempts=1536, dense=23040, macs=992919552, reverse=4608, nodes=0),
    "witness": dict(attempts=30, dense=246, macs=335616, reverse=0, nodes=102),
    "endpoint": dict(attempts=3072, dense=1179648, macs=1985839104, reverse=0, nodes=433152)}
FIELDS = ("attempts", "completed", "dense_attempted", "dense_returned", "dense_validated",
          "macs_attempted", "macs_returned", "generator_macs", "actor_macs",
          "reverse_attempted", "reverse_returned", "reverse_validated",
          "reverse_wall_ns", "reverse_cpu_ns", "nodes_attempted", "nodes_returned")


class Work:
    def __init__(self):
        self.phases = {k: dict.fromkeys(FIELDS, 0) for k in PLAN}
        self.proof, self.rows, self.volumes = {}, 0, 0

    def observe(self, phase, record):
        need(phase in PLAN, "registered_phase")
        data = record.get("path", {}) if phase == "witness" else record
        dense = data.get("forward", {}) if phase == "reference" else data.get("dense", {})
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
        need(self.phases[phase]["attempts"] <= PLAN[phase]["attempts"]
             and self.phases[phase]["dense_attempted"] <= PLAN[phase]["dense"]
             and self.phases[phase]["macs_attempted"] <= PLAN[phase]["macs"]
             and self.phases[phase]["reverse_attempted"] <= PLAN[phase]["reverse"]
             and self.phases[phase]["nodes_attempted"] <= PLAN[phase]["nodes"], "phase_work_cap")

    def check(self):
        for phase, plan in PLAN.items():
            actual = self.phases[phase]
            need(actual["attempts"] == actual["completed"] == plan["attempts"]
                 and actual["dense_attempted"] == actual["dense_returned"] == actual["dense_validated"] == plan["dense"]
                 and actual["macs_attempted"] == actual["macs_returned"] == plan["macs"]
                 and actual["generator_macs"] + actual["actor_macs"] == plan["macs"]
                 and actual["reverse_attempted"] == actual["reverse_returned"] == actual["reverse_validated"] == plan["reverse"]
                 and actual["nodes_attempted"] == actual["nodes_returned"] == plan["nodes"], "complete_work:" + phase)
        expected = dict(array_node_bindings=433152, table_consistency_checks=433152,
            endpoint_laws=3072, leaf_numerators=983040, reward_score_attempts=983040,
            new_reward_evaluations=983040, new_qplus_CE_interval_calls=3072)
        need(all(self.proof.get(k) == v for k, v in expected.items()), "all_endpoint_proof_work")
        need(self.rows == 1536 and self.volumes == 48, "all_saved_endpoint_pairs")

    def report(self):
        return dict(phases={k: dict(v) for k, v in self.phases.items()},
            totals={k: sum(v[k] for v in self.phases.values()) for k in FIELDS},
            proof=dict(self.proof), pair_rows=self.rows, volumes=self.volumes,
            reverse_macs=None, optimizer_steps=0, sampler_draws=0,
            scope="Dense forward MACs are actual attempted/returned values; reverse API calls and wall/CPU are separate.")


class ObservedOutput:
    """Work folding occurs once before the same original bounded evidence write."""
    def __init__(self, output, work):
        self.output, self.work = output, work

    def __getattr__(self, name):
        return getattr(self.output, name)

    def append(self, name, record):
        if name.endswith("/REFERENCE_TRACE.jsonl.gz"):
            self.work.observe("reference", record)
        elif name == "WITNESSES_TRACE.jsonl.gz":
            self.work.observe("witness", record)
        elif "/TRACE_" in name:
            need(set(record.get("endpoints", {})) <= {"baseline", "candidate"}, "paired_trace_roles")
            for role in ("baseline", "candidate"):
                if role in record["endpoints"]:
                    self.work.observe("endpoint", record["endpoints"][role])
        else:
            raise ValueError("unregistered_attempt_trace")
        self.output.append(name, record)
