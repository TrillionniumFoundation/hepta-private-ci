"""Fixed complete USPS work; returned, validated and attempted Dense counts remain distinct."""
from forward_ledger import need

TOTAL = dict(attempts=12042, completed_attempts=12042, dense_attempted=4624128,
    dense_operation_returned=4624128, dense_validated=4624128,
    attempted_macs=7784334144, returned_macs=7784334144,
    generator_returns=3179088, generator_macs=7368162624,
    actor_returns=1445040, actor_macs=416171520,
    encoder0_returns=12042, image_refiner2_returns=1324620, text_refiner2_returns=240840,
    qplus_node_attempts=1697922, qplus_nodes_completed=1697922)
PROOF = dict(array_node_bindings=1697922, table_consistency_checks=1697922,
             endpoint_laws=12042, leaf_numerators=3853440, reward_score_attempts=3853440,
             new_reward_evaluations=3853440, new_qplus_CE_interval_calls=12042)
PLAN = dict(seeds=[7103, 8207, 9301], rows_per_seed=2007, roles=["baseline", "candidate"],
            paired_rows=6021, volumes=189, volume_rows=32, final_volume_rows=23,
            npz_opens=12, role_copies=24087, fit_calls=0, optimizer_steps=0, explicit_sampler_draws=0,
            total=TOTAL, proof=PROOF, candidate_count_per_seed=1, source_data_decode_calls=1,
            science_files=395, outer_and_science_files=401, gzip_streams=192,
            paired_trace_records=6021, ce_records=6021, total_jsonl_records=12042)


def validate_plan(plan):
    need(plan["schema"] == "hepta.usps.evaluation-plan.v1" and plan["planned"] == PLAN,
         "fixed_complete_2007_evaluation")
    limits = plan["limits"]
    keys = ("child_seconds", "owner_seconds", "final_seconds", "supervisor_seconds", "output_limit_bytes",
            "start_free_bytes", "keep_free_bytes", "cpu_percent", "memory_limit_bytes")
    need(isinstance(limits, dict) and set(limits) == set(keys)
         and all(type(limits[k]) is int and limits[k] > 0 for k in keys), "actual_budget_required")
    need(limits["child_seconds"] < limits["owner_seconds"] < limits["final_seconds"] < limits["supervisor_seconds"]
         and limits["cpu_percent"] == 200 and limits["memory_limit_bytes"] == 1 << 31
         and (1 << 26) <= limits["output_limit_bytes"] <= (1 << 32)
         and limits["keep_free_bytes"] >= 1 << 26
         and limits["start_free_bytes"] >= limits["output_limit_bytes"] + limits["keep_free_bytes"],
         "separate_usps_resource_contract")
    return limits


class Work:
    def __init__(self):
        self.total = {k: 0 for k in TOTAL}
        self.proof, self.rows, self.volumes = {}, 0, 0

    def observe(self, record):
        dense, nodes = record.get("dense", {}), record.get("nodes", [])
        calls = dense.get("calls", [])
        counts = {k: 0 for k in TOTAL}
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
            kind = call["kind"]
            counts[kind + "_returns"] += 1
            counts[kind + "_macs"] += call["macs"]
            for name, field in (("encoder.0", "encoder0_returns"),
                                ("image_refiner.2", "image_refiner2_returns"),
                                ("text_refiner.2", "text_refiner2_returns")):
                counts[field] += int(kind == "generator" and call["name"] == name)
        for key, value in counts.items():
            need(type(value) is int and value >= 0, "actual_work_integer")
            self.total[key] += value

    def check(self):
        need(self.total == TOTAL and self.rows == 6021 and self.volumes == 189, "all_actual_work")
        need(all(self.proof.get(k) == v for k, v in PROOF.items())
             and 0 <= self.proof.get("new_reward_exp_keys", -1) <= 3853440, "complete_endpoint_proof_work")

    def report(self):
        return dict(total=dict(self.total), proof=dict(self.proof), paired_rows=self.rows,
                    volumes_written=self.volumes, fit_calls=0, explicit_sampler_draws=0,
                    scope="Registered Dense calls and MAC; all non-Dense, conversion and evidence work is separately timed.")
