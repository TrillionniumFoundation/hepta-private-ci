"""Authenticate both prior owners and their already retained complete static8 evidence."""
from hashlib import sha256
import json
import re
from natural400_frozen_c import restore_owner
from natural400_retained_words import unpack
from n4_return_pack import FILE, RecordReader, scan_log
from n4_return_reader import _expand_capture
from nhp_contract import word
from nhp_owner import inventory
from nhp_result_base import plain
from npe_restore import _word
from nmx_image_gate import admit
from nmx_owner import IMAGE_OWNER, C_OWNER, image_change

class ImageRecovery:
    def __init__(self, binding, expected_sha, restored_C, *, retain):
        self.binding = binding; self.C = restored_C; self.retain = retain
        self.root, self.gate = admit(binding, expected_sha, retain)
        self.index = scan_log(self.root / "science/records" / FILE)
        self.reader = RecordReader(self.index["path"])
        self.loaded = set(); self.owner = None; self.reference = None

    def capture(self, label):
        if self.reader is None or label in self.loaded:
            raise ValueError("One original image capture once")
        if label == "selected_owner":
            name = self.binding["selected_owner_capture"]
        else:
            suffix = self.binding["retained_capture_suffixes"][label]
            matches = [n for n in self.index["captures"]
                       if re.fullmatch(r"snapshot_[0-9]{6,}" + re.escape(suffix), n)]
            if len(matches) != 1:
                raise ValueError("Exactly one complete original image snapshot: " + suffix)
            name = matches[0]
        target = self.index["captures"].get(name)
        if target is None: raise ValueError("The published image capture is absent")
        raw = _expand_capture(target, self.index, self.reader)
        self.retain({"operation": "accepted_image_capture", "label": label, "name": name,
            "source_frames": self.gate["frames"], "frame": target["frame"],
            "graph": target["graph"], "return": raw})
        value = unpack(raw); self.loaded.add(label)
        return value

    def load_owner(self):
        if self.owner is not None: raise ValueError("No repeated image owner restoration")
        owner = restore_owner(self.capture("selected_owner"))
        change = image_change(self.C["owner"], owner)
        if (owner.identity != IMAGE_OWNER or owner.identity != self.binding["selected_owner"]
                or self.C["owner"].identity != C_OWNER or not change["passed"]
                or self.binding["permitted_image_coordinates"] != [792,795,891]
                or self.C["original_C_provenance"]["gate"]["binding_sha256"]
                    != self.binding["original_C_binding_sha256"]):
            raise ValueError("Original image owner or independent C lineage differs")
        self.owner = owner
        self.retain({"operation": "accepted_image_owner_restored", "owner": owner,
            "parameters": inventory(owner), "change_from_C": change, "gate": self.gate,
            "integer_code_reconstruction": False})
        return owner

    def close(self):
        if self.reader is not None:
            self.reader.close(); self.reader = None

def _result(loader, label, initial, candidate):
    path = loader.root / "science/RESULT.json"
    expected = loader.binding["files"]["science/RESULT.json"]
    if expected["bytes"] > 16 << 20: raise ValueError("Bounded published original RESULT")
    raw = path.read_bytes()
    if len(raw) != expected["bytes"] or sha256(raw).hexdigest() != expected["sha256"]:
        raise ValueError("Original RESULT changed after admission")
    loader.retain({"operation": label+"_RESULT_after_both_generations",
        "raw": raw, "record": expected, "text_tree_capture": initial["tree_capture"],
        "text_emission_capture": initial["emission_capture"],
        "combined_tree_capture": candidate["tree_capture"],
        "combined_emission_capture": candidate["emission_capture"]})
    return json.loads(raw)

def _rows(loader, input_identity, batch):
    emissions = loader.capture("emissions"); scores = loader.capture("hard_scores")
    if (type(emissions) is not dict or set(emissions) != {()} or len(emissions[()]) != 8
            or scores["tree_binding"]["owner_identity"] != loader.owner.identity
            or scores["tree_binding"]["input_identity"] != input_identity
            or set(scores["exact_hard_scores"]) != {()} or len(scores["exact_hard_scores"][()]) != 8):
        raise ValueError("Original complete static emission/score provenance")
    for i, packet in enumerate(batch.packets):
        emitted, row = emissions[()][i], scores["exact_hard_scores"][()][i]
        if (emitted["observation_identity"] != packet.identity
                or row["observation_identity"] != packet.identity
                or len(emitted["payloads"]) != 4 or row["fees"]["mode"] != "static"
                or row["fees"]["abstract_path_units"] != 15):
            raise ValueError("Original row/packet/static tariff differs")
    return emissions, scores

def after_generated(text_loader, image_loader, initial, candidate, batch, restored_C, combined_owner):
    if text_loader.reference is not None or image_loader.reference is not None:
        raise ValueError("One reference admission after both new generations")
    batch.validate()
    for stage, expected_owner in ((initial, text_loader.owner), (candidate, combined_owner)):
        tree = stage["tree"]; tree.validate()
        if (tree.static is not True or set(tree.nodes) != {()} or len(tree.packets) != 8
                or tree.owner is not expected_owner
                or tuple(p.identity for p in tree.packets) != tuple(p.identity for p in batch.packets)
                or set(stage["emissions"]) != {()} or len(stage["emissions"][()]) != 8
                or not stage["tree_capture"] or not stage["emission_capture"]):
            raise ValueError("Both actual N8 static outputs must precede old reference semantics")
    if initial["tree"].input_tape.identity != candidate["tree"].input_tape.identity:
        raise ValueError("The new combined input words differ")
    tb, ib = text_loader.binding, image_loader.binding
    text = _result(text_loader, "accepted_text", initial, candidate)
    image = _result(image_loader, "accepted_image", initial, candidate)
    decision = text["decision"]
    if (text.get("schema") != tb["result_schema"] or text.get("passed") is not True
            or text.get("accepted") is not True or text.get("branch") != "candidate"
            or text.get("chosen_code") != 105 or decision.get("position") != 1
            or text.get("selected_owner_identity") != text_loader.owner.identity
            or text.get("selected_owner_capture") != tb["selected_owner_capture"]
            or text.get("selected_parameters") != plain(inventory(text_loader.owner))
            or text.get("selected_parameters") != tb["selected_parameters"]
            or text.get("owner_change") != tb["prior_owner_change"]
            or decision.get("accepted") is not True
            or not decision.get("invariants") or not all(decision["invariants"].values())
            or not decision.get("acceptance_tests") or not all(decision["acceptance_tests"].values())
            or decision.get("strict_interval_gate",{}).get("certified") is not True):
        raise ValueError("The original complete text acceptance differs")
    if (image.get("schema") != ib["result_schema"] or image.get("passed") is not True
            or image.get("accepted_any") is not True or image.get("accepted_rounds") != 2
            or image.get("fixed_rounds") != 2 or len(image.get("steps",[])) != 2
            or image.get("selected_owner_identity") != image_loader.owner.identity
            or image.get("selected_owner_capture") != ib["selected_owner_capture"]
            or image.get("selected_parameters") != plain(inventory(image_loader.owner))
            or image.get("original_C_owner_identity") != restored_C["owner"].identity
            or image.get("final_current_real_feasible") is not True):
        raise ValueError("The original complete image acceptance differs")
    for actual, expected in zip(image["steps"], ib["expected_round_decisions"]):
        if any(actual.get(k) != v for k,v in expected.items()):
            raise ValueError("The original two image decisions differ")
        hard, real = actual["hard_report"], actual["real_certificate"]
        if (hard.get("hard_passed") is not True or hard.get("invariants_passed") is not True
                or not hard.get("invariants") or not all(hard["invariants"].values())
                or not hard.get("hard_acceptance_tests") or not all(hard["hard_acceptance_tests"].values())
                or real.get("certified") is not True):
            raise ValueError("Both original image rounds must have complete hard/real acceptance")
    ti = initial["tree"].input_tape.identity
    te, ts = _rows(text_loader, ti, batch); ie, ims = _rows(image_loader, ti, batch)
    B = restored_C["baseline"].external_ce_f64le
    text_ce = _word(decision["candidate_ce_word"]); text_ndu = _word(decision["candidate_ndu_word"])
    image_ce = word(image["final_actual_CE"]); image_ndu = word(image["final_actual_NDU"])
    if (_word(decision["fixed_baseline_ce_word"]) != B
            or _word(image["historical_B_word"]) != B
            or _word(tb["expected_original_B_word"]) != B or _word(ib["expected_original_B_word"]) != B
            or _word(tb["expected_accepted_static_CE_word"]) != text_ce
            or _word(tb["expected_accepted_static_NDU_word"]) != text_ndu
            or _word(image["steps"][-1]["hard_report"]["candidate_CE_word"]) != image_ce
            or _word(image["steps"][-1]["hard_report"]["candidate_NDU_word"]) != image_ndu):
        raise ValueError("Original fixed B and actual objective words differ")
    for i, row in enumerate(ts["exact_hard_scores"][()]):
        public = decision["per_row"][i]
        if (plain(row["gross_quality"]) != public["candidate_gross"]
                or plain(row["external_net_reward"]) != public["candidate_net"]
                or plain(row["fees"]) != public["candidate_fees"]):
            raise ValueError("Saved text row differs from its published result")
    for i, row in enumerate(ims["exact_hard_scores"][()]):
        if plain(row["external_net_reward"]) != image["final_actual_net_rewards"][i]:
            raise ValueError("Saved final image row differs from its published result")
    result = {"text": {"emissions":te,"scores":ts,"ce_word":text_ce,"ndu_word":text_ndu,
                         "owner_identity":text_loader.owner.identity},
        "image": {"emissions":ie,"scores":ims,"ce_word":image_ce,"ndu_word":image_ndu,
                  "owner_identity":image_loader.owner.identity},
        "historical_B_word":B,"prior_result_records":{"text":tb["files"]["science/RESULT.json"],
        "image":ib["files"]["science/RESULT.json"]},
        "both_reference_results_read_only_after_two_complete_generations": True,
        "new_prior_qualification_calls":0,"old_tree_reconstructed":False}
    text_loader.reference=result["text"]; image_loader.reference=result["image"]
    text_loader.retain({"operation":"both_accepted_static_references_returned","return":result})
    return result
