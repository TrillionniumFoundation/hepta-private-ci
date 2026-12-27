"""Fixed development-only label binding; consumes retained data only.

No filesystem, target lookup, model, native or optimizer invocation.
The caller pins these imports in its new immutable source manifest.
"""
from dataclasses import asdict
import hashlib
import time
import numpy as np
import supervised_terminal as terminal
import natural400_media as media
import memory_codec as memory
import neural_media_codecs as codec
import modal_actuators as actuator
import modal_finite_table as table
import tb2_alignment as alignment

STATIC_KEY = ("static", 15)
ALIGNMENT_SOURCE_SHA256 = "145983ad5e4403071187a3aaea43873e6857adc66f63bbf9f292cf35b3034143"
CODEC_SOURCE_SHA256 = "434853f1eee07fc0e66006516c7370045c3c4de9a62600c099bacefb773e744f"

def rule_definition():
    return {
        "schema": "ndu.mm4.frozen-development-alignment.v1",
        "reference": "before-update static subset 15 hard text",
        "selection": "first four original input-only missing byte positions",
        "algorithm": "original tb2_alignment.propose finite byte Levenshtein",
        "alignment_source_sha256": ALIGNMENT_SOURCE_SHA256,
        "codec_source_sha256": CODEC_SOURCE_SHA256,
        "tie_order": ("diagonal", "deletion", "insertion"),
        "alphabet": (33, 126), "slots": 4,
        "labels_fixed_across_paths_and_candidate": True,
        "numeric_selection": "complete original fixed missing geometry",
        "target_stage": "training", "prospective_target_access": False,
        "no_owner_or_parameter_mutation": True,
    }

def emit(retain, label, value):
    receipt = retain(label, value)
    if type(receipt) is not dict or receipt.get("durable") is not True:
        raise ValueError("Actual durable typed retention required")
    return receipt

def decoded(mode, value):
    if (type(value) is not tuple or len(value) != 3 or value[0] is not True
            or type(value[1]) is not tuple or value[2] != "ok"
            or any(type(x) is not int for x in value[1])):
        raise ValueError("Original successful codec return required")
    values = value[1]
    if mode == 0:
        if len(values) > 63 or any(not 0 <= x <= 255 for x in values):
            raise ValueError("Original bounded text bytes")
        bytes(values).decode("utf-8", "strict")
    else:
        lo, hi = (-32768, 32767) if mode == 2 else (0, 255)
        if len(values) != codec.LENGTHS[mode] or any(not lo <= x <= hi for x in values):
            raise ValueError("Original full numeric codes")
    return values

def expected_numeric_missing(mode):
    if mode == 1:
        return tuple(96*y+3*x+c for y in range(8,24) for x in range(8,24) for c in range(3))
    if mode == 2: return tuple(range(4000,12000))
    if mode == 3: return tuple(range(3072,9216))
    raise ValueError("Numeric modality required")

def verify_observed_text(item):
    offset, missing = 0, []
    for i, char in enumerate(item.raw.decode("utf-8", "strict")):
        if i % 2 and not char.isspace():
            if char != "_": raise ValueError("Original text corruption")
            missing.append(offset)
        offset += len(char.encode("utf-8"))
    if tuple(missing) != item.missing or offset != len(item.raw) or tuple(item.raw) != item.values:
        raise ValueError("Input-only text geometry changed")

def verify_emission(packet, output, emission):
    if (emission["output_identity"] != output.identity
            or emission["emitted"]["observation_identity"] != packet.identity
            or emission["complete_return_receipt"].get("durable") is not True):
        raise ValueError("Complete baseline output/emission binding")
    saved = emission["emitted"]
    if type(saved["payloads"]) is not tuple or len(saved["payloads"]) != 4:
        raise ValueError("Four retained hard payloads")
    for mode, item in enumerate(packet.memories):
        values = decoded(mode, saved["decoded"][mode])
        memory.assert_visible(item, saved["decoded"][mode])
        expected = list(item.values)
        for j in item.missing:
            if mode == 0:
                expected[j] = 33 + int(np.argmax(output.rows[0][j,33:127]))
            else:
                v = float(output.rows[mode][j])
                if not np.isfinite(v) or not -1 <= v <= 1:
                    raise ValueError("Bounded original numeric output")
                expected[j] = int(round(32767*v if mode == 2 else 127.5*(v+1)))
        if tuple(expected) != values:
            raise ValueError("Continuous baseline and saved hard output differ")
        if mode == 0 and saved["payloads"][0] != bytes(values):
            raise ValueError("Text bytes and decoder return differ")
    return saved

def build_bindings(baseline_return, *, retain):
    """Return plain binding_values; caller validates TargetBinding objects."""
    if not callable(retain): raise TypeError("Durable retain callback required")
    started = time.monotonic()
    rows = baseline_return["rows"]
    closed = baseline_return["generation_close"]
    release = baseline_return["release"]
    if release["stage"] != "training":
        raise ValueError("Prospective targets cannot enter supervised binding")
    table.verify_closed(rows, closed)
    if (release["generation_identity"] != closed["identity"]
            or release["target_return_receipt"].get("durable") is not True):
        raise ValueError("Released targets must match completed baseline")
    returned = release["returned"]
    observations = tuple(row["packet"].identity for row in rows)
    if (returned["observation_identities"] != observations or len(rows) != 2
            or len(set(observations)) != 2
            or type(returned["targets"]) is not tuple or len(returned["targets"]) != 2):
        raise ValueError("Exact two-row development cohort")
    for name in ("target_manifest_sha256", "target_law_identity"):
        terminal.require_digest(returned[name], name)
    rule = rule_definition(); rule_identity = terminal.digest(rule)
    frames = tuple(row["frames"][STATIC_KEY] for row in rows)
    outputs = tuple(frame.output.validate() for frame in frames)
    emissions = tuple(row["emitted"][STATIC_KEY] for row in rows)

    emit(retain, "supervised_alignment.request", {
        "rule": rule, "rule_identity": rule_identity,
        "baseline_generation_identity": closed["identity"],
        "target_release": release, "packets": tuple(row["packet"] for row in rows),
        "reference_outputs": outputs, "reference_emissions": emissions,
    })
    bindings, qualifications = [], []
    try:
        for index, (row, output, emission, targets) in enumerate(
                zip(rows, outputs, emissions, returned["targets"], strict=True)):
            packet = row["packet"]
            media.validate_packet(packet)
            if type(targets) is not tuple or len(targets) != 4:
                raise ValueError("Four complete development target returns")
            target_values = tuple(decoded(mode, value) for mode, value in enumerate(targets))
            memory.reward_corruption_check(packet.memories, targets)
            verify_observed_text(packet.memories[0])
            if (output.packet_identity != packet.identity
                    or emission["frame_identity"] != frames[index].identity):
                raise ValueError("Reference frame and packet identity")
            saved = verify_emission(packet, output, emission)
            selected = actuator.selected_positions(packet, 0, 0)
            if len(selected) != 4 or selected != packet.memories[0].missing[:4]:
                raise ValueError("Exactly four original input-only text slots")
            numeric_missing, numeric_targets = [], []
            for mode in (1, 2, 3):
                missing = packet.memories[mode].missing
                if (missing != expected_numeric_missing(mode)
                        or actuator.selected_positions(packet, mode, 0) != missing):
                    raise ValueError("Complete original numeric mask required")
                numeric_missing.append(missing)
                numeric_targets.append(tuple(target_values[mode][j] for j in missing))

            proposal = alignment.propose(
                saved["payloads"][0], bytes(target_values[0]), selected,
                retain_partial=lambda value: emit(retain,
                    "supervised_alignment.partial." + str(index), value))
            emit(retain, "supervised_alignment.proposal." + str(index), proposal)
            incumbent, target = saved["payloads"][0], bytes(target_values[0])
            proposed = proposal["proposed_bytes"]
            if (len(proposed) != len(incumbent)
                    or any(proposed[j] != incumbent[j] for j in range(len(incumbent))
                           if j not in selected)
                    or proposal["labels"] != tuple(proposed[j] for j in selected)
                    or any(not 33 <= label <= 126 for label in proposal["labels"])
                    or codec.edit_distance(proposed, target) != proposal["minimum_distance"]
                    or proposal["minimum_distance"] > codec.edit_distance(incumbent, target)):
                raise ValueError("Finite legal text label proposal failed readback")
            bundle = {
                "schema": "ndu.mm4.canonical-decoded-development-target.v1",
                "target_manifest_sha256": returned["target_manifest_sha256"],
                "target_law_identity": returned["target_law_identity"],
                "observation_identity": packet.identity, "row": index, "targets": targets,
            }
            raw = terminal.canonical(bundle)
            target_digest = hashlib.sha256(raw).hexdigest()
            emit(retain, "supervised_alignment.decoded_target." + str(index),
                 {"canonical_bytes": raw, "sha256": target_digest, "value": bundle})
            binding = terminal.TargetBinding(
                packet_identity=packet.identity, target_artifact_sha256=target_digest,
                baseline_output_identity=output.identity, alignment_rule_sha256=rule_identity,
                provenance="released-development-target", text_positions=selected,
                text_labels=proposal["labels"], numeric_missing=tuple(numeric_missing),
                numeric_target_codes=tuple(numeric_targets)).validate()
            bindings.append(binding)

            qualifications.append({
                "row": index, "packet_identity": packet.identity,
                "reference_frame_identity": frames[index].identity,
                "reference_output_identity": output.identity,
                "reference_payload_sha256": tuple(hashlib.sha256(p).hexdigest()
                                                  for p in saved["payloads"]),
                "target_artifact_sha256": target_digest,
                "target_artifact_kind": "canonical decoded target bundle, not raw payload",
                "binding_identity": binding.identity,
                "text_positions": selected, "text_labels": proposal["labels"],
                "text_distance_before": codec.edit_distance(incumbent, target),
                "text_proposal_minimum_distance": proposal["minimum_distance"],
                "alignment_dp_table_cells": (len(incumbent)+1)*(len(target)+1),
                "quality_edit_distance_rechecks": 3,
                "text_labels_are_finite_legal_proposal": True,
                "numeric_missing_counts": tuple(map(len, numeric_missing)),
                "numeric_full_lengths": tuple(len(v) for v in target_values[1:]),
                "numeric_visible_counts": tuple(item.visible_count for item in packet.memories[1:]),
                "target_corruption_and_visible_anchors_checked": True,
                "retained_hard_codes_match_reference_output": True,
                "unselected_text_bytes_preserved": True,
            })
            emit(retain, "supervised_alignment.qualification." + str(index),
                 qualifications[-1])
        result = {
            "schema": "ndu.mm4.frozen-development-binding-return.v1",
            "binding_values": tuple(asdict(binding) for binding in bindings),
            "binding_identities": tuple(binding.identity for binding in bindings),
            "rule": rule, "rule_identity": rule_identity,
            "baseline_generation_identity": closed["identity"],
            "target_release_binding_identity": release["binding_identity"],
            "qualifications": tuple(qualifications),
            "labels_fixed_for_all_paths_and_candidate": True,
            "additional_target_reads": 0, "model_forwards": 0,
            "native_calls": 0, "optimizer_steps": 0, "hard_payload_serializations": 0,
            "elapsed_seconds": time.monotonic() - started,
        }
        emit(retain, "supervised_alignment.complete_return", result)
        return result
    except BaseException as error:
        emit(retain, "supervised_alignment.failure", {
            "type": type(error).__name__, "message": str(error),
            "completed_binding_values": tuple(asdict(binding) for binding in bindings),
            "completed_qualifications": tuple(qualifications),
            "elapsed_seconds": time.monotonic() - started,
        })
        raise
