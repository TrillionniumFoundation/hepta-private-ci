"""Read every completed producer capture; never replay generation or scoring."""
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path

from a72g_contract import PROFILE, BANK_SHA, INDICES, GENERATION_CALLS, PATHS
from a72g_typed import decode_capture, INERT
from actor72_support import digest
from n4_return_reader import read_captures

EXPECTED_CAPTURE_COUNT = 2514
EXPECTED_EVENT_COUNT = 322
EXPECTED_FRAME_COUNT = 2836


def verify_generation(records, capture_names, kernel, counts, close):
    if kernel["status"] != "PASSED" or kernel["schema"] != PROFILE + ":scientific-return":
        raise ValueError("Actual complete producer return")
    if (type(capture_names) is not dict or set(capture_names) != {"names", "callbacks", "major"}
            or len(capture_names["names"]) != EXPECTED_CAPTURE_COUNT):
        raise ValueError("Exact complete producer capture inventory")
    names = tuple(capture_names["names"])
    if len(set(names)) != len(names): raise ValueError("Unique original capture names")
    expected = dict(GENERATION_CALLS, input_gate_admission=1, bank_postcheck=1)
    if (sum(expected.values()) != 1342 or counts["actual_returned_calls"] != 1342
            or counts["recorded_return_calls"] != 1342 or counts["durable_return_calls"] != 1342
            or counts["pending_return_ids"] or counts["logging_errors"] or counts["open_call_ids"]):
        raise ValueError("All actual paid returns recorded and durable")
    if (close["status"] != "ACKNOWLEDGED_COMPLETE" or close["captures_recorded"] != EXPECTED_CAPTURE_COUNT
            or close["captures_durable"] != EXPECTED_CAPTURE_COUNT
            or close["events_recorded"] != EXPECTED_EVENT_COUNT
            or close["events_durable"] != EXPECTED_EVENT_COUNT
            or close["frontier"]["completed_frames"] != EXPECTED_FRAME_COUNT
            or close["frontier"]["durable_frames"] != EXPECTED_FRAME_COUNT):
        raise ValueError("Whole successful producer recording matrix")
    loc = kernel["capture_names"]
    if set(loc) != {"dynamic_tree", "static_tree", "dynamic_emissions", "static_emissions",
                    "dynamic_scores", "static_scores", "generation_seal", "target_release"}:
        raise ValueError("Frozen complete-return locators")
    needed = set(loc.values())
    callbacks = capture_names["callbacks"]
    if set(callbacks) != {"fixed_input_original", "bank_original"}:
        raise ValueError("Exactly the two retained input-source callback families")
    if len(callbacks["fixed_input_original"]) != 55 or len(callbacks["bank_original"]) != 94:
        raise ValueError("All original file/array/target-source callbacks")
    bank_names = set(callbacks["bank_original"])
    if len(bank_names) != 94 or not needed.issubset(names):
        raise ValueError("All declared captures are actually present")
    summaries, selected, bank_rows, actual_returns = {}, {}, [], Counter()
    for name, cap in read_captures(Path(records), names):
        m = cap["manifest"]
        summaries[name] = {"manifest_sha256": m["frame"]["manifest_sha256"],
            "frame_sequence": m["frame_sequence"], "capture_sequence": m["capture_sequence"]}
        called = m["computation_returned"]
        if called is not None and called.get("role") == "actual_return_before_any_assert":
            if called.get("phase") != "hard_generation":
                raise ValueError("Unexpected scientific phase in actual call")
            actual_returns[called["operation"]] += 1
        if name in needed or name in bank_names:
            value = decode_capture(cap)
            if name in needed: selected[name] = value
            if name in bank_names: bank_rows.append((m["frame_sequence"], value))
    if len(summaries) != EXPECTED_CAPTURE_COUNT or dict(actual_returns) != expected:
        raise ValueError("All actual return operations independently read from frames")
    seal_row = selected[loc["generation_seal"]]
    if (seal_row.get("operation") != "hard_generation_seal" or seal_row.get("phase") != "returned"
            or seal_row["value"] != kernel["generation_seal"]
            or digest(seal_row["value"]) != kernel["generation_seal_sha256"]):
        raise ValueError("Actual immutable pre-target seal return")
    seal = seal_row["value"]; seal_frame = summaries[loc["generation_seal"]]["frame_sequence"]
    if (seal["actual_bundles"] != 44 or seal["actual_payloads"] != 176
            or seal["target_reads_at_seal"] != 0
            or seal["original_compose_returns_equal_complete_typed_readback"] is not True):
        raise ValueError("Complete target-free hard payload boundary")
    for role in ("dynamic_tree", "static_tree", "dynamic_emissions", "static_emissions"):
        if not summaries[loc[role]]["frame_sequence"] < seal_frame:
            raise ValueError("Every complete generation return must precede the seal")
    target_frame = summaries[loc["target_release"]]["frame_sequence"]
    if not seal_frame < target_frame:
        raise ValueError("Target-release return must follow its original seal")
    manifest_bytes = [r["raw"] for _, r in bank_rows
        if r.get("operation") == "bank_manifest_read" and r.get("phase") == "returned"]
    if len(manifest_bytes) != 1 or hashlib.sha256(manifest_bytes[0]).hexdigest() != BANK_SHA:
        raise ValueError("Exactly the fixed original sixteen-row bank manifest")
    mf = json.loads(manifest_bytes[0]); descriptors = {}
    for i in INDICES:
        packet = mf["packets"][i]
        if packet["split"] != "train": raise ValueError("The two fixed training rows")
        for d in (*packet["inputs"], packet["embedding"], *packet["targets"]):
            if d["name"] in descriptors: raise ValueError("Distinct selected original files")
            descriptors[d["name"]] = d
    if len(descriptors) != 18: raise ValueError("Ten input and eight target source files")
    targets = {(i, d["name"]): d for i in INDICES for d in mf["packets"][i]["targets"]}
    pending = None; actual_targets, target_decodes, input_reads, post_names = [], [], [], []
    for frame, row in sorted(bank_rows):
        operation, phase = row.get("operation"), row.get("phase")
        if operation == "bank_read":
            if phase == "request":
                if pending is not None: raise ValueError("No manufactured/overlapping original read")
                pending = (row["kind"], row["index"], row["descriptor"])
                if row["kind"] == "reward-target" and not seal_frame < frame < target_frame:
                    raise ValueError("Original target read requested outside sealed release")
            elif phase == "returned":
                if pending is None: raise ValueError("Target/input return without original request")
                kind, index, pin = pending; pending = None
                if (row["kind"], row["index"], row["name"]) != (kind, index, pin["name"]):
                    raise ValueError("Original read request/return binding")
                if (len(row["raw"]) != pin["bytes"]
                        or hashlib.sha256(row["raw"]).hexdigest() != pin["sha256"]
                        or descriptors.get(pin["name"]) != pin):
                    raise ValueError("Full actual file bytes differ from original bank descriptor")
                if kind == "reward-target":
                    if targets.get((index, pin["name"])) != pin or not seal_frame < frame < target_frame:
                        raise ValueError("Exactly the two selected original reward quartets")
                    actual_targets.append((index, pin["name"]))
                else:
                    if kind not in ("observation", "embedding") or frame >= seal_frame:
                        raise ValueError("Only prior observed inputs precede generation")
                    input_reads.append((kind, index, pin["name"]))
            else: raise ValueError("Unknown original bank-read phase")
        elif operation == "target_decode":
            if not seal_frame < frame < target_frame:
                raise ValueError("Target decode only within the sealed single release")
            if phase == "returned": target_decodes.append((row["index"], row["mode"]))
        elif operation == "bank_postcheck" and phase == "returned":
            pin = ({"bytes": len(manifest_bytes[0]), "sha256": BANK_SHA}
                   if row["name"] == "BANK_MANIFEST.json" else descriptors.get(row["name"]))
            if pin is None or len(row["raw"]) != pin["bytes"] or hashlib.sha256(row["raw"]).hexdigest() != pin["sha256"]:
                raise ValueError("Original used-file postcheck words")
            if frame <= target_frame: raise ValueError("Used-file postcheck follows target release")
            post_names.append(row["name"])
    if (pending is not None or set(actual_targets) != set(targets) or len(actual_targets) != 8
            or len(input_reads) != 10 or set(target_decodes) != {(i, m) for i in INDICES for m in range(4)}
            or len(target_decodes) != 8 or set(post_names) != set(descriptors) | {"BANK_MANIFEST.json"}
            or len(post_names) != 19):
        raise ValueError("Complete fixed input/release/postcheck counts")
    payload_rows = 0; hard_rows = 0
    for mode in ("dynamic", "static"):
        tree = selected[loc[mode + "_tree"]]
        emissions = selected[loc[mode + "_emissions"]]
        scores = selected[loc[mode + "_scores"]]
        paths = PATHS if mode == "dynamic" else ((),)
        if (tree.get(INERT) != "natural400_adaptive_actor_core.Tree"
                or tree["identity"] != kernel[mode + "_tree_identity"]
                or tree["owner"]["identity"] != kernel["owner_identity"]
                or set(emissions) != set(paths) or set(scores["exact_hard_scores"]) != set(paths)
                or scores["tree_binding"]["core_tree_identity"] != tree["identity"]):
            raise ValueError("All actual new-type tree, hard return and score bindings")
        for p in paths:
            if len(emissions[p]) != 2 or len(scores["exact_hard_scores"][p]) != 2:
                raise ValueError("All generated/scored two-row bundles")
            for e, s in zip(emissions[p], scores["exact_hard_scores"][p]):
                if (e["target_accesses"] != 0 or e["complete_heads_consumed"] != 4
                        or len(e["payloads"]) != 4 or any(type(b) is not bytes for b in e["payloads"])
                        or type(s["gross_quality"]) is not Fraction or not 0 <= s["gross_quality"] <= 1
                        or s["is_ndu_value"] is not False or s["hard_codec_gradient_claimed"] is not False):
                    raise ValueError("Actual hard quality, no continuous-terminal substitute")
                payload_rows += 1; hard_rows += 1
    if payload_rows != 44 or hard_rows != 44: raise ValueError("All 176 hard payloads and 44 scores")
    target_names = {name for _, name in actual_targets}
    integrity_target_names = [name for name in post_names if name in target_names]
    if len(integrity_target_names) != 8 or set(integrity_target_names) != target_names:
        raise ValueError("All eight actual target-file integrity rereads retained")
    return {"schema": PROFILE + ":complete-readback", "passed": True,
        "captures_read": len(summaries), "actual_returns_read": dict(actual_returns),
        "capture_identities": summaries, "target_reads": actual_targets,
        "target_read_count": 8, "target_read_count_scope": "first_release_admissions_only",
        "target_first_release_file_returns": len(actual_targets),
        "target_integrity_recheck_file_returns": len(integrity_target_names),
        "target_payload_physical_file_returns": len(actual_targets) + len(integrity_target_names),
        "target_decode_return_count": 8, "input_read_count": 10,
        "postcheck_original_count": 19, "pre_target_seal_frame": seal_frame,
        "target_release_frame": target_frame, "hard_bundle_rows": hard_rows,
        "hard_payloads": payload_rows * 4, "all_source_files_bound": True,
        "new_model_codec_scoring_calls_in_readback": 0,
        "actual_normal_archive_still_required": True}
