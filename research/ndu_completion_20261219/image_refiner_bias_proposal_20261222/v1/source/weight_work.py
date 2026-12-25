"""Actual registered work; incomplete calls stay distinct from returned and validated calls."""
from forward_ledger import need

PHASES = ("fit", "witness", "endpoint")
TOTAL = dict(attempts=4638, completed_attempts=4638, dense_attempted=1216758,
    dense_operation_returned=1216758, dense_validated=1216758,
    attempted_macs=2070765312, returned_macs=2070765312,
    generator_returns=848064, generator_macs=1964581440, actor_returns=368694,
    actor_macs=106183872, encoder0_returns=4638, image_refiner2_returns=353298,
    text_refiner2_returns=61458, qplus_node_attempts=433254, qplus_nodes_completed=433254)
PHASE = {
    "fit": dict(attempts=1536, completed_attempts=1536, dense_attempted=36864,
                dense_operation_returned=36864, dense_validated=36864,
                attempted_macs=84590592, returned_macs=84590592,
                qplus_node_attempts=0, qplus_nodes_completed=0),
    "witness": dict(attempts=30, completed_attempts=30, dense_attempted=246,
                    dense_operation_returned=246, dense_validated=246,
                    attempted_macs=335616, returned_macs=335616,
                    qplus_node_attempts=102, qplus_nodes_completed=102),
    "endpoint": dict(attempts=3072, completed_attempts=3072, dense_attempted=1179648,
                     dense_operation_returned=1179648, dense_validated=1179648,
                     attempted_macs=1985839104, returned_macs=1985839104,
                     qplus_node_attempts=433152, qplus_nodes_completed=433152)}
PROOF = dict(array_node_bindings=433152, table_consistency_checks=433152,
             endpoint_laws=3072, leaf_numerators=983040, reward_score_attempts=983040,
             new_reward_evaluations=983040, new_qplus_CE_interval_calls=3072)
FIT_WORK = dict(rows_started=1536, rows_completed=1536, contexts_attempted=15360,
    contexts_completed=15360, residual_terms=983040, log_calls=98304, log1p_calls=98304,
    bias_float_roundings=192, coordinates_completed=192)


class Work:
    def __init__(self):
        self.total = {k: 0 for k in TOTAL}
        self.phases = {p: {k: 0 for k in TOTAL} for p in PHASES}
        self.proof, self.fit, self.volumes, self.rows = {}, {}, 0, 0

    def observe(self, phase, record):
        need(phase in PHASES, "work_phase")
        data = record.get("path", {}) if phase == "witness" else record
        dense = data.get("dense", {})
        counts = {k: 0 for k in TOTAL}
        calls, nodes = dense.get("calls", []), data.get("nodes", [])
        counts.update(attempts=1, completed_attempts=int(record.get("complete") is True),
            dense_attempted=len(calls),
            dense_operation_returned=sum(c.get("operation_returned") is True for c in calls),
            dense_validated=sum(c.get("returned") is True for c in calls),
            attempted_macs=dense.get("attempted_macs", 0), returned_macs=dense.get("returned_macs", 0),
            qplus_node_attempts=len(nodes), qplus_nodes_completed=sum(n.get("returned") is True for n in nodes))
        for call in calls:
            need(call["kind"] in ("actor", "generator"), "registered_dense_kind")
            if call.get("operation_returned") is not True:
                continue
            key = call["kind"]
            counts[key + "_returns"] += 1
            counts[key + "_macs"] += call["macs"]
            for name, field in (("encoder.0", "encoder0_returns"),
                                ("image_refiner.2", "image_refiner2_returns"),
                                ("text_refiner.2", "text_refiner2_returns")):
                counts[field] += int(call["kind"] == "generator" and call["name"] == name)
        for key, value in counts.items():
            need(type(value) is int and value >= 0, "actual_work_integer")
            self.total[key] += value
            self.phases[phase][key] += value

    def fit_finished(self, work):
        for k, v in work.items():
            need(type(v) is int and v >= 0, "fit_work_integer")
            self.fit[k] = self.fit.get(k, 0) + v

    def check(self):
        need(self.total == TOTAL, "all_actual_registered_work")
        need(all(all(self.phases[p][k] == n for k, n in expected.items())
                 for p, expected in PHASE.items()), "phase_registered_work")
        need(all(self.proof.get(k) == n for k, n in PROOF.items()), "complete_endpoint_proof_work")
        need(all(self.fit.get(k) == n for k, n in FIT_WORK.items())
             and 0 <= self.fit.get("nextafter_calls", -1) <= 192, "complete_fit_work")
        need(self.rows == 1536 and self.volumes == 48, "complete_saved_pairs")

    def report(self):
        return dict(total=dict(self.total), phases=self.phases, proof=dict(self.proof),
                    fit=dict(self.fit), paired_rows=self.rows, volumes_written=self.volumes,
                    actual_operator_scope="Attempted, operation-returned and validated registered Dense work; other CPU/IO is timed separately.",
                    layer2_returns_do_not_alone_prove_completed_refinements=True)
