"""Recover one accepted full owner and its static evidence; never an old Tree."""
from hashlib import sha256
import json
import re
import numpy as np
from natural400_frozen_c import restore_owner
from natural400_retained_words import unpack
from n4_return_pack import FILE, RecordReader, scan_log
from n4_return_reader import _expand_capture
from nhp_contract import point
from nhp_owner import blocks, inventory
from nhp_result_base import plain
from npe_selected_gate import admit

def _word(row):
    if type(row) is not dict or set(row) != {"bytes", "hex", "sha256"} or row["bytes"] != 8:
        raise ValueError("One authenticated original F64 word")
    raw = bytes.fromhex(row["hex"])
    if len(raw) != 8 or sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError("Original word identity")
    point(raw)
    return raw

def prior_change(original, candidate, position):
    left, right = blocks(original), blocks(candidate)
    if type(position) is not int or position != 1 or set(left) != set(right):
        raise ValueError("The already accepted text position and complete layout")
    indices = tuple(position * 257 + a for a in range(33, 127))
    rows = {}; changed = outside = allowed = 0
    for name, a in left.items():
        b = right[name]
        if a.shape != b.shape or a.dtype != b.dtype:
            raise ValueError("Original seventeen-block layout")
        diff = a.view(np.uint64) != b.view(np.uint64)
        mask = np.zeros(a.shape, dtype=bool)
        if name == "head_w0": mask[list(indices), :] = True
        if name == "head_b0": mask[list(indices)] = True
        count = int(np.count_nonzero(diff)); bad = int(np.count_nonzero(diff & ~mask))
        rows[name] = {"changed_words": count, "unselected_changed_words": bad,
            "original_sha256": sha256(a.tobytes()).hexdigest(),
            "candidate_sha256": sha256(b.tobytes()).hexdigest()}
        changed += count; outside += bad; allowed += int(mask.sum())
    return {"passed": allowed == 1598 and outside == 0 and changed <= 1598,
        "original_owner": original.identity, "candidate_owner": candidate.identity,
        "parameter_words": 825327, "allowed_words": allowed, "changed_words": changed,
        "unselected_changed_words": outside, "blocks": rows, "position": position}

class SelectedRecovery:
    def __init__(self, binding, expected_sha, restored_C, *, retain):
        self.binding = binding; self.C = restored_C; self.retain = retain
        self.root, self.gate = admit(binding, expected_sha, retain)
        self.index = scan_log(self.root / "science/records" / FILE)
        self.reader = RecordReader(self.index["path"])
        self.loaded = set(); self.owner = None; self.reference = None

    def capture(self, label):
        if self.reader is None or label in self.loaded:
            raise ValueError("Read each admitted capture once")
        if label == "selected_owner":
            name = self.binding["selected_owner_capture"]
        else:
            suffix = self.binding["retained_capture_suffixes"][label]
            matches = [n for n in self.index["captures"]
                       if re.fullmatch(r"snapshot_[0-9]{6,}" + re.escape(suffix), n)]
            if len(matches) != 1:
                raise ValueError("Exactly one original full snapshot: " + suffix)
            name = matches[0]
        target = self.index["captures"].get(name)
        if target is None:
            raise ValueError("The fixed original capture is absent")
        raw = _expand_capture(target, self.index, self.reader)
        self.retain({"operation": "accepted_text_capture", "label": label, "name": name,
            "source_frames": self.gate["frames"], "frame": target["frame"],
            "graph": target["graph"], "return": raw})
        value = unpack(raw)
        self.loaded.add(label)
        return value

    def load_owner(self):
        if self.owner is not None:
            raise ValueError("No repeated owner restoration")
        owner = restore_owner(self.capture("selected_owner"))
        change = prior_change(self.C["owner"], owner, self.binding["input_position"])
        if (owner.identity != self.binding["selected_owner"]
                or self.C["owner"].identity != self.binding["original_C_owner"]
                or plain(inventory(owner)) != self.binding["selected_parameters"]
                or change != self.binding["prior_owner_change"] or not change["passed"]
                or self.C["original_C_provenance"]["gate"]["binding_sha256"]
                    != self.binding["original_C_binding_sha256"]):
            raise ValueError("Original accepted owner words or independent C lineage differ")
        self.owner = owner
        self.retain({"operation": "accepted_text_owner_restored", "owner": owner,
            "original_accepted_change": change, "gate": self.gate,
            "new_edit": False, "old_tree_reconstruction": False})
        return owner

    def after_generated(self, static, dynamic, batch):
        if self.owner is None or self.reference is not None:
            raise ValueError("One reference admission after both complete generations")
        batch.validate()
        for stage, is_static, nodes in ((static, True, 1), (dynamic, False, 21)):
            tree = stage["tree"]; tree.validate()
            if (tree.static is not is_static or len(tree.nodes) != nodes or len(tree.packets) != 8
                    or tree.owner is not self.owner or tree.owner.identity != self.owner.identity
                    or tuple(p.identity for p in tree.packets) != tuple(p.identity for p in batch.packets)
                    or set(stage["emissions"]) != set(tree.nodes)
                    or any(len(v) != 8 for v in stage["emissions"].values())
                    or not stage["tree_capture"] or not stage["emission_capture"]):
                raise ValueError("Both new actual N8 generations must precede old quality semantics")
        path = self.root / "science/RESULT.json"; raw = path.read_bytes()
        expected = self.binding["files"]["science/RESULT.json"]
        if len(raw) != expected["bytes"] or sha256(raw).hexdigest() != expected["sha256"]:
            raise ValueError("Original result changed after hash admission")
        self.retain({"operation": "accepted_text_RESULT_after_both_generations", "raw": raw,
            "static_emissions": static["emission_capture"], "dynamic_emissions": dynamic["emission_capture"]})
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

    def close(self):
        if self.reader is not None:
            self.reader.close()
            self.reader = None
