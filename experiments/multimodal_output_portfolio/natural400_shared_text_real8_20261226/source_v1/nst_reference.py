"""New static-only reference gate; original paired recovery stays unchanged.

The original SelectedRecovery.after_generated requires static plus dynamic.
This separate profile freezes a different static-only opening rule. It never
passes a fake second stage to the old paired gate. Original owner/source/
normal/complete-file admission is inherited unchanged.
"""
from hashlib import sha256
import json
from nhp_contract import point
from nhp_result_base import plain
from npe_restore import SelectedRecovery, _word

class StaticSelectedRecovery(SelectedRecovery):
    def after_current_generated(self, static, batch):
        if self.owner is None or self.reference is not None:
            raise ValueError("One reference admission after complete current static8")
        batch.validate()
        for stage, is_static, nodes in ((static, True, 1),):
            tree = stage["tree"]; tree.validate()
            if (tree.static is not is_static or len(tree.nodes) != nodes or len(tree.packets) != 8
                    or tree.owner is not self.owner or tree.owner.identity != self.owner.identity
                    or tuple(p.identity for p in tree.packets) != tuple(p.identity for p in batch.packets)
                    or set(stage["emissions"]) != set(tree.nodes)
                    or any(len(v) != 8 for v in stage["emissions"].values())
                    or not stage["tree_capture"] or not stage["emission_capture"]):
                raise ValueError("Complete current static8 must precede old quality semantics")
        path = self.root / "science/RESULT.json"; raw = path.read_bytes()
        expected = self.binding["files"]["science/RESULT.json"]
        if len(raw) != expected["bytes"] or sha256(raw).hexdigest() != expected["sha256"]:
            raise ValueError("Original result changed after hash admission")
        self.retain({"operation": "accepted_text_RESULT_after_current_static8", "raw": raw,
            "static_emissions": static["emission_capture"], "new_dynamic_generation": False})
        result = json.loads(raw); decision = result["decision"]
        if (result.get("schema") != self.binding["result_schema"]
                or result.get("passed") is not True or result.get("accepted") is not True
                or result.get("branch") != "candidate"
                or result.get("chosen_code") != 105 or decision.get("position") != 1
                or result.get("selected_owner_identity") != self.owner.identity
                or result.get("selected_owner_capture") != self.binding["selected_owner_capture"]
                or result.get("selected_parameters") != self.binding["selected_parameters"]
                or result.get("owner_change") != self.binding["prior_owner_change"]
                or decision.get("accepted") is not True or not decision.get("invariants")
                or not all(decision["invariants"].values())
                or not decision.get("acceptance_tests") or not all(decision["acceptance_tests"].values())
                or decision.get("strict_interval_gate", {}).get("certified") is not True):
            raise ValueError("Original accepted whole-cohort result is incomplete")
        emissions = self.capture("emissions"); scores = self.capture("hard_scores")
        tree = static["tree"]
        if (type(emissions) is not dict or set(emissions) != {()} or len(emissions[()]) != 8
                or scores["tree_binding"]["owner_identity"] != self.owner.identity
                or scores["tree_binding"]["input_identity"] != tree.input_tape.identity
                or set(scores["exact_hard_scores"]) != {()} or len(scores["exact_hard_scores"][()]) != 8
                or len(decision["per_row"]) != 8):
            raise ValueError("Original accepted static8 evidence binding")
        for packet, emitted, row, public in zip(batch.packets, emissions[()],
                scores["exact_hard_scores"][()], decision["per_row"]):
            if (emitted["observation_identity"] != packet.identity
                    or row["observation_identity"] != packet.identity
                    or plain(row["gross_quality"]) != public["candidate_gross"]
                    or plain(row["external_net_reward"]) != public["candidate_net"]
                    or plain(row["fees"]) != public["candidate_fees"]):
                raise ValueError("Original full actual row provenance differs")
        ce = _word(decision["candidate_ce_word"]); ndu = _word(decision["candidate_ndu_word"])
        B = _word(decision["fixed_baseline_ce_word"])
        if (B != self.C["baseline"].external_ce_f64le
                or B != _word(self.binding["expected_original_B_word"])
                or ce != _word(self.binding["expected_accepted_static_CE_word"])
                or ndu != _word(self.binding["expected_accepted_static_NDU_word"])):
            raise ValueError("Fixed historical B and accepted reference words differ")
        reference = {"emissions": emissions, "scores": scores, "ce_word": ce, "ndu_word": ndu,
            "owner_identity": self.owner.identity, "source_result": expected,
            "historical_B_word": B, "new_prior_qualification_calls": 0,
            "old_tree_reconstructed": False}
        self.retain({"operation": "accepted_text_static_reference_returned", "return": reference})
        self.reference = reference
        return reference

