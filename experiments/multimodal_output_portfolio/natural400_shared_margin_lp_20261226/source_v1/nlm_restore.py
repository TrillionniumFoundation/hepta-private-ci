"""Actual shared8 full-owner recovery; C and earlier d891 remain separate."""
from hashlib import sha256
import json
from natural400_frozen_c import restore_owner
from n4_return_pack import FILE, RecordReader, scan_log
from npe_restore import SelectedRecovery, prior_change, _word
from nhp_owner import inventory
from nhp_result_base import plain
from nlm_selected_gate import admit
from nlm_problem import LABELS

class CurrentRecovery(SelectedRecovery):
    def __init__(self, binding, expected_sha, restored_C, *, retain):
        self.binding = binding; self.C = restored_C; self.retain = retain
        self.root, self.gate = admit(binding, expected_sha, retain)
        self.index = scan_log(self.root/"science/records"/FILE)
        self.reader = RecordReader(self.index["path"])
        self.loaded = set(); self.owner = None; self.reference = None

    def load_owner(self):
        if self.owner is not None: raise ValueError("No repeated current owner restoration")
        owner = restore_owner(self.capture("selected_owner"))
        change = prior_change(self.C["owner"], owner, 1)
        if (owner.identity != self.binding["selected_owner"]
                or self.C["owner"].identity != self.binding["original_C_owner"]
                or plain(inventory(owner)) != self.binding["selected_parameters"]
                or not change["passed"]
                or self.C["original_C_provenance"]["gate"]["binding_sha256"]
                    != self.binding["original_C_binding_sha256"]):
            raise ValueError("Full accepted owner or independent original C lineage differs")
        self.owner = owner
        self.retain({"operation": "current_shared_owner_restored", "owner": owner,
            "C_to_current1598_only": change,
            "original_d891_to_current_change": self.binding["original_success_change"],
            "different_comparisons_not_relabelled": True, "gate": self.gate,
            "new_edit": False, "old_tree_reconstruction": False})
        return owner

    def after_current_generated(self, stage, batch):
        if self.owner is None or self.reference is not None:
            raise ValueError("One opening after actual current complete static8")
        batch.validate(); tree = stage["tree"]; tree.validate()
        if (tree.static is not True or len(tree.nodes) != 1 or len(tree.packets) != 8
                or tree.owner is not self.owner or tree.owner.identity != self.owner.identity
                or tuple(p.identity for p in tree.packets) != tuple(p.identity for p in batch.packets)
                or set(stage["emissions"]) != {()} or len(stage["emissions"][()]) != 8
                or not stage["tree_capture"] or not stage["emission_capture"]):
            raise ValueError("Actual current static8 emission must precede old quality decoding")
        path = self.root/"science/RESULT.json"; raw = path.read_bytes()
        expected = self.binding["files"]["science/RESULT.json"]
        if len(raw) != expected["bytes"] or sha256(raw).hexdigest() != expected["sha256"]:
            raise ValueError("Original shared result changed after admission")
        self.retain({"operation": "accepted_shared_RESULT_after_current_static8",
                     "raw": raw, "new_emissions": stage["emission_capture"]})
        result = json.loads(raw); d = result["decision"]
        if (result.get("schema") != self.binding["result_schema"]
                or result.get("passed") is not True or result.get("accepted") is not True
                or result.get("branch") != "candidate"
                or result.get("selected_owner_identity") != self.owner.identity
                or result.get("selected_owner_capture") != self.binding["selected_owner_capture"]
                or result.get("selected_parameters") != self.binding["selected_parameters"]
                or result.get("owner_change") != self.binding["original_success_change"]
                or tuple(result["labels"]["labels"]) != LABELS
                or tuple(d["labels"]) != LABELS or d.get("position") != 1
                or d.get("accepted") is not True or d.get("invariants_passed") is not True
                or not d.get("invariants") or not all(v is True for v in d["invariants"].values())
                or not d.get("acceptance_tests") or not all(v is True for v in d["acceptance_tests"].values())
                or d.get("strict_interval_gate", {}).get("certified") is not True):
            raise ValueError("Complete actual accepted shared8 result required")
        emissions = self.capture("emissions"); scores = self.capture("hard_scores")
        if (type(emissions) is not dict or set(emissions) != {()} or len(emissions[()]) != 8
                or scores["tree_binding"]["owner_identity"] != self.owner.identity
                or scores["tree_binding"]["input_identity"] != tree.input_tape.identity
                or set(scores["exact_hard_scores"]) != {()}
                or len(scores["exact_hard_scores"][()]) != 8 or len(d["per_row"]) != 8):
            raise ValueError("Original actual8 emission/score binding")
        for i, (packet, emitted, row, public) in enumerate(zip(batch.packets, emissions[()],
                scores["exact_hard_scores"][()], d["per_row"])):
            if (emitted["observation_identity"] != packet.identity
                    or row["observation_identity"] != packet.identity
                    or plain(row["gross_quality"]) != public["candidate_gross"]
                    or plain(row["external_net_reward"]) != public["candidate_net"]
                    or plain(row["fees"]) != public["candidate_fees"]
                    or emitted["payloads"][0][1] != LABELS[i]):
                raise ValueError("Original actual8 row identity or fixed label")
        ce = _word(d["candidate_ce_word"]); ndu = _word(d["candidate_ndu_word"])
        B = _word(d["fixed_baseline_ce_word"])
        if (B != self.C["baseline"].external_ce_f64le
                or B != _word(self.binding["expected_original_B_word"])
                or ce != _word(self.binding["expected_accepted_static_CE_word"])
                or ndu != _word(self.binding["expected_accepted_static_NDU_word"])):
            raise ValueError("Historical B and current actual objective words differ")
        reference = {"emissions": emissions, "scores": scores, "ce_word": ce, "ndu_word": ndu,
            "historical_B_word": B, "owner_identity": self.owner.identity,
            "original_actual_logits_words": tuple(tuple(row["actual_F64_logits_word_hex"])
                                                  for row in d["per_row"]),
            "prior_exact_real_CE_gate": d["strict_interval_gate"],
            "new_prior_qualification_calls": 0, "old_tree_reconstructed": False,
            "source_result": expected}
        self.retain({"operation": "current_shared8_reference_returned", "return": reference})
        self.reference = reference
        return reference
