"""Fold actual completed call records; planned totals never replace observations."""
from collections import Counter
from forward_ledger import need


class Work:
    def __init__(self):
        self.groups = {"witness": Counter(), "audit": Counter()}
        self.proof = Counter()

    def add(self, kind, record):
        c = self.groups[kind]
        c["attempts"] += 1
        c["complete"] += record.get("complete") is True
        c["attempt_wall_ns"] += record.get("attempt_wall_ns", 0)
        c["attempt_cpu_ns"] += record.get("attempt_cpu_ns", 0)
        calls = record.get("dense", {}).get("calls", [])
        c["dense_attempts"] += len(calls)
        for call in calls:
            c["attempted_macs"] += call["macs"]
            c["validated_dense_calls"] += call["returned"] is True
            if call["operation_returned"] is not True:
                continue
            c["dense_calls"] += 1
            c["total_macs"] += call["macs"]
            generator = call["kind"] == "generator"
            c["generator_linear_calls" if generator else "actor_calls"] += 1
            c["generator_macs" if generator else "actor_macs"] += call["macs"]
            if generator:
                label = {"encoder.0": "draft_calls", "text_refiner.0": "text_refiner_calls",
                         "image_refiner.0": "image_refiner_calls"}.get(call["name"])
                if label:
                    c[label] += 1
        nodes = record.get("nodes", [])
        c["qplus_compile_attempts"] += len(nodes)
        c["qplus_compile"] += sum("compiled" in n for n in nodes)
        c["fraction_node_checks"] += sum(n["returned"] is True for n in nodes)
        proof = record.get("proof_work", {})
        c["fraction_node_checks"] += proof.get("old_fraction_node_checks", 0)
        for key, count in proof.items():
            self.proof[key] += count
        c["observer_restores"] += record.get("dense", {}).get("binding_restore_observed") is True

    def snapshot(self, decodes):
        total = self.groups["witness"] + self.groups["audit"]
        total["npz_opens"] = sum(d.get("opened") is True for d in decodes)
        total["unique_npz_inputs"] = len({d["path"] for d in decodes if d.get("opened") is True})
        total["selected_old_batch_members"] = sum(len(d.get("selected", {})) for d in decodes if ":V3_batch:" in d["role"])
        return dict(groups={k: dict(v) for k, v in self.groups.items()}, total=dict(total), proof=dict(self.proof),
                    forbidden_source_calls=dict(model_tree=0, old_batch_body_replay=0, backward=0,
                                                optimizer_updates=0, gpu=0, Hepta_FFI=0, sampler_random_draws=0),
                    count_scope="Completed dense operations and recorded compiler/reference returns. On failure, incomplete reference internals are not reconstructed.",
                    native_scope="Hepta FFI count only; Torch/NumPy CPU native-library execution is present.")

    def validate(self, plan, decodes):
        observed = self.snapshot(decodes)
        witness, audit, total = (observed["groups"]["witness"], observed["groups"]["audit"], observed["total"])
        common = ("draft_calls", "text_refiner_calls", "image_refiner_calls", "generator_linear_calls",
                  "actor_calls", "dense_calls", "generator_macs", "actor_macs", "total_macs")
        for group, expected in ((witness, plan["directed_witness"]), (audit, plan["full_audit"]), (total, plan["total"])):
            for key in common:
                need(group.get(key, 0) == expected[key], "observed_fixed_work:" + key)
        need(witness["attempts"] == witness["complete"] == witness["observer_restores"] == 30
             and audit["attempts"] == audit["complete"] == audit["observer_restores"] == 1536,
             "complete_fixed_attempts")
        need(total["dense_attempts"] == total["validated_dense_calls"] == total["dense_calls"]
             and total["attempted_macs"] == total["total_macs"], "no_unreturned_operations")
        for key in ("qplus_compile", "fraction_node_checks", "npz_opens", "unique_npz_inputs", "selected_old_batch_members"):
            need(total[key] == plan["total"][key], "observed_fixed_total:" + key)
        need(witness["qplus_compile"] == witness["fraction_node_checks"] == 102
             and audit["qplus_compile"] == plan["full_audit"]["new_qplus_compile"]
             and audit["fraction_node_checks"] == plan["full_audit"]["fraction_node_checks_old_and_new"], "node_plan")
        for key in ("qplus_laws_old_and_new", "qplus_leaf_numerators", "corresponding_leaf_law_comparisons",
                    "new_reward_evaluations", "reward_fraction_difference_evaluations", "new_qplus_CE_interval_calls"):
            need(self.proof[key] == plan["full_audit"][key], "observed_proof_work:" + key)
        need(all(d.get("returned") is True for d in decodes), "complete_npz_reads")
        return observed
