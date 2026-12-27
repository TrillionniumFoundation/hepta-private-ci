"""Bind the new bound to the two OLD authorized development observations.

Consumes a completed current baseline and its already released target return.
No filesystem/target read, new media decode, encoder or alignment DP. Original
visible checks and saved emission checks are reused, not weakened.
"""
from dataclasses import asdict
import hashlib
from lower_terminal import LowerBinding, digest, canonical, require_digest
from lower_math import text_geometry

PUBLIC_BINDING_SHA256 = "170f1026b7e7536d9c94f4845b9f505fbb830b0cc36dae12658a37cf2b9aae2d"
OBSERVED = (
    ((19, "342890a881fc5cac427183479a01ec73bb80eb5af0738246890a51e682512ca5"),
     (3172, "b6aa757d123f5d6feca9f14ca7e1f3afd940c0adf8c5064214c79569c3ea3858"),
     (32044, "b4fd8596cdbf53d55abed799b24e228c55bb679f757c301f44e2d7cf5a112e5b"),
     (12616, "afcfd1074f5236699f4e3c345c446786017609d224e6a4ccde6a5e1859cf7807")),
    ((11, "151427c7dab5dc9c9f281b4f923ceb5b8282754d8984379fba2deae47676ad01"),
     (3172, "9b450a756bdf55ae1ebe1d8677eca98b48d2197c052be63c044c7c32218095a8"),
     (32044, "ed6b99d136c933b7508f75db6306bdc54b2e4355133dd6456a8abcae46addf24"),
     (12616, "1cead11cc3687057f33a7b69a5b2e55e10e1d195089f9101a0dbdf29d4b43294")))


def rule():
    return {"schema": "ndu.mm4.hard-lower-binding-rule.v1",
        "public_binding_sha256": PUBLIC_BINDING_SHA256,
        "episodes": ("P18_08", "P31_06"), "original_ordinals": (2, 3),
        "exposure": "previously-exposed-development",
        "text": "all original input-only missing byte positions; exact same target byte extent; visible target equality",
        "support": "ASCII33..126 at every missing byte; no EOS or variable-length codec",
        "numeric": "all original missing positions and integer target codes; unchanged full-N denominator",
        "labels_frozen_once_before_both_updates": True,
        "alignment_DP_calls": 0, "P17_P37_or_N7_access": False}


def build_bindings(baseline_return, *, public_binding_sha256, retain):
    # These original modules must be imported from the pinned old closure.
    import frozen_alignment as old
    import memory_codec as memory
    import modal_finite_table as table
    import natural400_media as media

    def emit(label, value):
        receipt = retain(label, value)
        if type(receipt) is not dict or receipt.get("durable") is not True:
            raise ValueError("Complete durable binding retention")
        return receipt

    def call(label, function, *args, **kwargs):
        emit(label + ".request", {"args": args, "kwargs": kwargs})
        try:
            result = function(*args, **kwargs)
        except BaseException as error:
            emit(label + ".failure", {"type": type(error).__name__, "message": str(error)})
            raise
        emit(label + ".return", result)
        return result

    if public_binding_sha256 != PUBLIC_BINDING_SHA256 or not callable(retain):
        raise ValueError("Only the unchanged already exposed ordinal2/3 public binding")
    rows, closed, release = (baseline_return[k] for k in ("rows", "generation_close", "release"))
    emit("hard_lower.binding.request", {"rule": rule(), "generation_close": closed,
        "release": release, "public_binding_sha256": public_binding_sha256})
    completed, evidence = [], []
    try:
        call("hard_lower.binding.original_table_verify_closed", table.verify_closed, rows, closed)
        if (release["stage"] != "training" or release["generation_identity"] != closed["identity"]
                or release["target_return_receipt"].get("durable") is not True
                or type(rows) is not tuple or len(rows) != 2):
            raise ValueError("Current complete baseline and original development target-release gate")
        returned = release["returned"]
        observations = tuple(row["packet"].identity for row in rows)
        if (len(set(observations)) != 2 or returned["observation_identities"] != observations
                or type(returned["targets"]) is not tuple or len(returned["targets"]) != 2):
            raise ValueError("The same complete two-row target return")
        for name in ("target_manifest_sha256", "target_law_identity"):
            require_digest(returned[name], name)
        rule_identity = digest(rule())
        for i, row in enumerate(rows):
            packet = row["packet"]
            call("hard_lower.binding.row%d.packet" % i, media.validate_packet, packet)
            if len(packet.memories) != 4:
                raise ValueError("Four original visible memories")
            for m, item in enumerate(packet.memories):
                if ((len(item.raw), hashlib.sha256(item.raw).hexdigest()) != OBSERVED[i][m]
                        or item.mode != m or item.sha256 != OBSERVED[i][m][1]):
                    raise ValueError("No new or prospective observation may enter this binding")
            targets = returned["targets"][i]
            if type(targets) is not tuple or len(targets) != 4:
                raise ValueError("Four old decoded development targets")
            values = tuple(call("hard_lower.binding.row%d.saved_decode%d" % (i, m), old.decoded, m, item)
                for m, item in enumerate(targets))
            call("hard_lower.binding.row%d.corruption" % i, memory.reward_corruption_check, packet.memories, targets)
            call("hard_lower.binding.row%d.observed_text" % i, old.verify_observed_text, packet.memories[0])
            text = call("hard_lower.binding.row%d.text_extent" % i, text_geometry,
                packet.memories[0].raw, packet.memories[0].missing, bytes(values[0]))
            frame = row["frames"][("static", 15)]
            output = frame.output.validate()
            emission = row["emitted"][("static", 15)]
            if output.packet_identity != packet.identity or emission["frame_identity"] != frame.identity:
                raise ValueError("Current baseline frame/output binding")
            call("hard_lower.binding.row%d.saved_emission" % i, old.verify_emission, packet, output, emission)
            missing = tuple(item.missing for item in packet.memories[1:])
            if missing != tuple(old.expected_numeric_missing(m) for m in (1, 2, 3)):
                raise ValueError("Original numeric geometry; no target-dependent selected samples")
            bundle = {"schema": "ndu.mm4.canonical-decoded-development-target.v1",
                "target_manifest_sha256": returned["target_manifest_sha256"],
                "target_law_identity": returned["target_law_identity"],
                "observation_identity": packet.identity, "row": i, "targets": targets}
            raw = canonical(bundle)
            target_sha = hashlib.sha256(raw).hexdigest()
            emit("hard_lower.binding.row%d.canonical_target_return" % i,
                {"canonical_bytes": raw, "sha256": target_sha, "value": bundle})
            binding = LowerBinding(packet_identity=packet.identity, target_artifact_sha256=target_sha,
                target_law_identity=returned["target_law_identity"], baseline_output_identity=output.identity,
                release_binding_identity=release["binding_identity"], rule_identity=rule_identity,
                provenance="released-development-target", byte_length=text["byte_length"],
                text_positions=text["positions"], text_labels=text["labels"], numeric_missing=missing,
                numeric_target_codes=tuple(tuple(values[m][p] for p in missing[m-1]) for m in (1, 2, 3)),
                memory_identities=tuple(item.sha256 for item in packet.memories)).validate()
            completed.append(binding)
            evidence.append({"row": i, "packet_identity": packet.identity,
                "baseline_output_identity": output.identity, "binding_identity": binding.identity,
                "all_text_missing_count": len(binding.text_positions),
                "old_four_slot_T_owner_not_expanded": True,
                "visible_target_equality_and_same_byte_extent_verified": True})
            emit("hard_lower.binding.row%d.complete" % i, {"binding": asdict(binding), "evidence": evidence[-1]})
        result = {"schema": "ndu.mm4.hard-lower-binding-return.v1",
            "bindings": tuple(asdict(b) for b in completed),
            "binding_identities": tuple(b.identity for b in completed), "evidence": tuple(evidence),
            "rule": rule(), "rule_identity": rule_identity,
            "target_law_identity": returned["target_law_identity"],
            "generation_identity": closed["identity"], "additional_private_target_reads": 0,
            "alignment_DP_calls": 0, "new_codec_model_native_encoder_calls": 0,
            "training_labels_for_all_paths_and_both_arms_frozen_once": True}
        emit("hard_lower.binding.complete_return", result)
        return result
    except BaseException as error:
        emit("hard_lower.binding.failed_prefix", {"type": type(error).__name__, "message": str(error),
            "completed_bindings": tuple(asdict(b) for b in completed), "evidence": tuple(evidence)})
        raise


def admit_direct_export(definition, *, expected_definition_identity,
        expected_source_manifest_sha256, target_return, packets, retain):
    """No Direct refit: consume the JOINT-frozen bound and the SAME old law.

    Caller first admits raw export bytes/normal/archive and the original target
    cache, then seals its current Direct128 payloads and calls cache.reuse.
    This function accepts only that returned in-memory target object. It does
    not authorize target access, read a file, update a label or decode media.
    The JSON tuple/list restoration below is explicit, not original-type parity.
    """
    from lower_terminal import LowerTerminal, CODEC_PINS
    import frozen_alignment as old
    import memory_codec as memory
    import natural400_media as media

    def emit(label, value):
        receipt = retain(label, value)
        if type(receipt) is not dict or receipt.get("durable") is not True:
            raise ValueError("Durable original export/target comparison required")

    emit("hard_lower.Direct.definition_admission.request", {
        "definition": definition, "expected_definition_identity": expected_definition_identity,
        "expected_source_manifest_sha256": expected_source_manifest_sha256,
        "target_return": target_return, "packets": packets})
    bindings, observations = [], []
    try:
        require_digest(expected_definition_identity, "expected frozen lower terminal")
        if (digest(definition) != expected_definition_identity
                or definition["source_manifest_sha256"] != expected_source_manifest_sha256
                or definition["codec_source_pins"] != CODEC_PINS
                or type(packets) is not tuple or len(packets) != 2
                or len(definition["bindings"]) != 2
                or target_return["observation_identities"] != tuple(p.identity for p in packets)):
            raise ValueError("Exact joint-frozen definition and independent Direct cohort")
        for i, (packet, original, targets) in enumerate(zip(packets,
                definition["bindings"], target_return["targets"], strict=True)):
            media.validate_packet(packet)
            for m, item in enumerate(packet.memories):
                if (len(item.raw), hashlib.sha256(item.raw).hexdigest()) != OBSERVED[i][m]:
                    raise ValueError("Reserved inputs cannot enter Direct")
            values = tuple(old.decoded(m, value) for m, value in enumerate(targets))
            memory.reward_corruption_check(packet.memories, targets)
            geometry = text_geometry(packet.memories[0].raw, packet.memories[0].missing, bytes(values[0]))
            b = dict(original)
            for name in ("text_positions", "text_labels", "memory_identities"):
                b[name] = tuple(b[name])
            for name in ("numeric_missing", "numeric_target_codes"):
                b[name] = tuple(tuple(row) for row in b[name])
            bound = LowerBinding(**b).validate()
            bundle = {"schema": "ndu.mm4.canonical-decoded-development-target.v1",
                "target_manifest_sha256": target_return["target_manifest_sha256"],
                "target_law_identity": target_return["target_law_identity"],
                "observation_identity": packet.identity, "row": i, "targets": targets}
            if (bound.packet_identity != packet.identity or bound.rule_identity != digest(rule())
                    or bound.provenance != "released-development-target"
                    or bound.target_artifact_sha256 != digest(bundle)
                    or bound.target_law_identity != target_return["target_law_identity"]
                    or bound.byte_length != geometry["byte_length"]
                    or bound.text_positions != geometry["positions"] or bound.text_labels != geometry["labels"]
                    or bound.numeric_missing != tuple(item.missing for item in packet.memories[1:])
                    or bound.memory_identities != tuple(item.sha256 for item in packet.memories)
                    or bound.numeric_target_codes != tuple(tuple(values[m][p] for p in bound.numeric_missing[m-1])
                        for m in (1, 2, 3))):
                raise ValueError("No changed target, alignment, mask, label or terminal in Direct")
            bindings.append(bound)
            observations.append({"row": i, "binding_identity": bound.identity,
                "same_complete_original_target_artifact": True})
            emit("hard_lower.Direct.definition_admission.row%d" % i, observations[-1])
        terminal = LowerTerminal(expected_source_manifest_sha256, CODEC_PINS, tuple(bindings), retain).validate()
        if terminal.identity != expected_definition_identity:
            raise ValueError("Explicit JSON restoration changed the exact terminal definition")
        emit("hard_lower.Direct.definition_admission.complete_return", {
            "definition": terminal.definition, "terminal_definition_identity": terminal.identity,
            "observations": tuple(observations), "new_alignment_or_target_read": False,
            "independent_own_gradient_required": True})
        return terminal
    except BaseException as error:
        emit("hard_lower.Direct.definition_admission.failed_prefix", {
            "type": type(error).__name__, "message": str(error), "completed": tuple(observations)})
        raise
