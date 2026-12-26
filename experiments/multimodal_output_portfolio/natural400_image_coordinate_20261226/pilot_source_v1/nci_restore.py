"""Separate original C law and accepted-current words; never reconstruct a Tree."""
import json
import sys
from hashlib import sha256
from fractions import Fraction as Q
from natural400_frozen_c import Recovery, restore_owner
from natural400_retained_words import unpack
from n4_return_pack import FILE, RecordReader, scan_log
from n4_return_reader import _expand_capture
from nhp_recovery_adapter import from_recovered
from nhp_owner import inventory, change_report
from nhp_result import plain
from nhp_contract import point
from nci_selected_gate import admit, canonical

def _word(row):
    if type(row) is not dict or set(row) != {"bytes", "hex", "sha256"} or row["bytes"] != 8:
        raise ValueError("One authenticated original objective word required")
    raw = bytes.fromhex(row["hex"])
    if len(raw) != 8 or sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError("Original F64 word descriptor differs")
    point(raw)
    return raw

def original_C(binding, expected_sha, retain):
    if canonical(binding) != expected_sha:
        raise ValueError("Original C input authorization differs")
    retain({"operation": "original_C_recovery", "phase": "request", "binding": binding})
    loader = Recovery(binding, retain=retain)
    primary = tb = result = None
    try:
        value = loader.load("train")
        result = from_recovered(value, expected_sha)
        rows = value.score_tree["exact_hard_scores"][()]
        net = tuple(row["external_net_reward"] for row in rows)
        fees = tuple(row["fees"]["external_total_fee"] for row in rows)
        if len(net) != 8 or any(type(x) is not Q for x in (*net, *fees)):
            raise TypeError("All eight original historical exact net rewards and fees required")
        result["historical_net"] = net
        result["historical_fees"] = fees
        result["historical_root_state"] = value.root_state
        retain({"operation": "original_C_recovery", "phase": "returned", "return": result})
    except BaseException as error:
        primary, tb = error, sys.exc_info()[2]
    try:
        loader.close()
    except BaseException as error:
        if primary is None: primary, tb = error, sys.exc_info()[2]
        else:
            try: print("Original C close failed: " + repr(error), file=sys.stderr, flush=True)
            except BaseException: pass
    if primary is not None:
        raise primary.with_traceback(tb)
    return result

class SelectedRecovery:
    def __init__(self, binding, expected_sha, restored_C, *, retain):
        self.binding = binding; self.C = restored_C; self.retain = retain
        self.root, self.gate = admit(binding, expected_sha, retain)
        self.index = scan_log(self.root / "science/records" / FILE)
        self.reader = RecordReader(self.index["path"])
        self.loaded = set()
        self.owner = None
        self.reference = None

    def capture(self, label):
        if self.reader is None or label in self.loaded:
            raise ValueError("One original selected capture once per loader")
        expected = self.binding["captures"][label]
        name = expected["name"]
        target = self.index["captures"].get(name)
        if (target is None or target["frame"] != expected["frame"]
                or target["graph"] != expected["graph"]):
            raise ValueError("Exact original selected capture locator differs")
        raw = _expand_capture(target, self.index, self.reader)
        self.retain({"operation": "selected_retained_capture", "label": label, "return": raw})
        value = unpack(raw)
        self.loaded.add(label)
        return value

    def load_owner(self):
        if self.owner is not None:
            raise ValueError("Do not restore the same selected owner twice")
        owner = restore_owner(self.capture("selected_owner"))
        original = self.C["owner"]
        report = change_report(original, owner)
        if (owner.identity != self.binding["selected_owner"]
                or original.identity != self.binding["original_C_owner"]
                or plain(inventory(owner)) != self.binding["selected_parameters"]
                or not report["passed"] or not report["input_body_driver_actor_fixed"]
                or self.C["original_C_provenance"]["gate"]["binding_sha256"]
                    != self.binding["original_C_binding_sha256"]):
            raise ValueError("Selected original 17-block owner or independent C lineage differs")
        self.owner = owner
        self.retain({"operation": "selected_owner_restored", "owner": owner,
                     "allowed_prior_change_from_C": report, "gate": self.gate})
        return owner

    def after_generated(self, stage, batch):
        if self.owner is None or self.reference is not None:
            raise ValueError("Exactly one current-generation reference admission")
        tree = stage["tree"]; tree.validate(); batch.validate()
        if (not tree.static or set(tree.nodes) != {()} or len(tree.packets) != 8
                or tree.owner.identity != self.owner.identity
                or tuple(p.identity for p in tree.packets) != tuple(p.identity for p in batch.packets)
                or set(stage["emissions"]) != {()} or len(stage["emissions"][()]) != 8
                or not stage["tree_capture"] or not stage["emission_capture"]):
            raise ValueError("All eight fresh current outputs must be retained before reference semantics")
        path = self.root / "science/RESULT.json"
        raw = path.read_bytes()
        expected = self.binding["files"]["science/RESULT.json"]
        if len(raw) != expected["bytes"] or sha256(raw).hexdigest() != expected["sha256"]:
            raise ValueError("Original selected RESULT changed after hash admission")
        self.retain({"operation": "selected_original_RESULT_after_generation", "raw": raw,
                     "new_tree_capture": stage["tree_capture"],
                     "new_emission_capture": stage["emission_capture"]})
        result = json.loads(raw)
        decision = result["decision"]
        if (result.get("passed") is not True or result.get("accepted") is not True
                or result.get("selected_owner_identity") != self.owner.identity
                or result.get("selected_owner_capture") != self.binding["captures"]["selected_owner"]["name"]
                or result.get("selected_parameters") != self.binding["selected_parameters"]
                or decision.get("accepted") is not True or not all(decision["invariants"].values())
                or not all(decision["acceptance_tests"].values())):
            raise ValueError("Original selected F64 acceptance is not complete")
        emissions = self.capture("emissions")
        scores = self.capture("hard_scores")
        if (type(emissions) is not dict or set(emissions) != {()} or len(emissions[()]) != 8
                or scores["tree_binding"]["owner_identity"] != self.owner.identity
                or scores["tree_binding"]["input_identity"] != tree.input_tape.identity
                or set(scores["exact_hard_scores"]) != {()} or len(scores["exact_hard_scores"][()]) != 8):
            raise ValueError("Original selected static emissions and score provenance differ")
        rows = scores["exact_hard_scores"][()]
        for packet, emitted, scored, public in zip(batch.packets, emissions[()], rows, decision["per_row"]):
            if (emitted["observation_identity"] != packet.identity
                    or scored["observation_identity"] != packet.identity
                    or plain(scored["gross_quality"]) != public["candidate_gross"]
                    or plain(scored["fees"]) != public["candidate_fees"]):
                raise ValueError("Original selected complete hard-score binding differs")
        ce = _word(decision["candidate_ce_word"])
        ndu = _word(decision["candidate_ndu_word"])
        if _word(decision["fixed_baseline_ce_word"]) != self.C["baseline"].external_ce_f64le:
            raise ValueError("Historical C B_word was replaced by the selected value")
        reference = {"emissions": emissions, "scores": scores, "ce_word": ce, "ndu_word": ndu,
            "owner_identity": self.owner.identity, "source_result": expected,
            "historical_B_word": self.C["baseline"].external_ce_f64le,
            "initial_real_feasibility_not_previously_certified": True,
            "no_old_tree_reconstructed": True}
        self.retain({"operation": "selected_reference_returned", "return": reference})
        self.reference = reference
        return reference

    def close(self):
        if self.reader is not None:
            self.reader.close()
            self.reader = None
