"""One preregistered lower-bound update, using the original full reverse."""
from pathlib import Path
from dataclasses import asdict
import hashlib
import json
import os
import numpy as np
import hl_contract as C
import hl_reports as reports
from hl_io import read, public as project, pin_bytes
from hl_cache import ExposedTargets
from modal_recording import Recorder, cost
import modal_study as full
import mm4_direct as direct
import mm4_inputs
import mm4_restore
import mm4_fees
import modal_actuators as act
import modal_proposals as proposals
import modal_native_adapter as native
import qvi_batch as q
import ndu_weighted_driver as driver
from native_c0_client import NativeClient
import saved_checkpoint
import once_support
import direct_support
import direct_live
import mm4_live_reverse as live
import lower_binding
import lower_terminal
import lower_live_port as port


def call(store, label, function, *args, **kwargs):
    store.snapshot(label + ".request", {"args": args, "kwargs": kwargs})
    try: value = function(*args, **kwargs)
    except BaseException as exc:
        try:
            store.snapshot(label + ".failure", {"type": type(exc).__name__, "message": str(exc)})
        except BaseException as keep_error:
            exc.add_note("failure retention also failed: " + repr(keep_error))
        raise
    store.snapshot(label + ".return", value)
    return value


def save_arrays(writer, label, arrays, store):
    path = writer.root / (label + ".npz")
    writer.reserve_file(2 << 20)
    store.snapshot("paired.array_file.request", {"name": path.name, "arrays": arrays})
    with path.open("xb") as f:
        np.savez(f, **arrays); f.flush(); os.fsync(f.fileno())
    raw, pin = read(path, 2 << 20)
    writer.adopt_existing(path.name, 2 << 20)
    store.snapshot("paired.array_file.original_file_return", {"file": path.name, **pin})
    with np.load(path, allow_pickle=False, max_header_size=65536) as saved:
        if set(saved.files) != set(arrays): raise ValueError("Complete parameter/cotangent word array set")
        for name, value in arrays.items():
            other = saved[name]
            if other.dtype != value.dtype or other.shape != value.shape or other.tobytes() != value.tobytes():
                raise ValueError("Whole original array word readback")
    result = {"file": path.name, **pin, "arrays": {name: {"dtype": value.dtype.str,
        "shape": tuple(value.shape), **pin_bytes(value.tobytes())} for name, value in arrays.items()}}
    store.snapshot("paired.array_file.complete_return", result)
    return result


def gradients(parameters):
    return dict(zip(proposals.NAMES, (parameters["text_weight"], parameters["text_bias"],
        parameters["numeric_weights"][0], parameters["numeric_biases"][0],
        parameters["numeric_weights"][1], parameters["numeric_biases"][1],
        parameters["numeric_weights"][2], parameters["numeric_biases"][2], parameters["drive_raw"],
        parameters["critic_weight"], parameters["critic_bias"])))


def run(root, source_sha, arm, store, writer, env, *, joint_export=None, client_slot):
    root = Path(root); old = root / "dependencies/base"
    input_raw, input_pin = read(root / "metadata/PUBLIC_INPUT_BINDING.original.json")
    if input_pin["sha256"] != C.PUBLIC_SOURCE: raise ValueError("Original ordinal2/3 only")
    if np.__version__ != env["lock"]["numpy_version"]: raise ValueError("Exact original NumPy")
    store.set_phase("admission")
    admitted = call(store, "paired.public_binding_admission", mm4_inputs.admit_public_binding,
                    json.loads(input_raw), str(old))
    store.set_phase("inputs")
    load_rec = Recorder(cost(decode=8), store.retain, max_calls=128)
    public = mm4_inputs.load_public(admitted, load_rec)
    base, kernel = mm4_restore.load(admitted, recorder=load_rec)
    store.snapshot("paired.complete_original_input_return", {"public": public, "base": base,
        "kernel": kernel, "ledger": load_rec.record()}, compare=True)
    store.set_phase("checkpoint")
    cp_metadata = json.loads(read(root / "metadata/JOINT_CHECKPOINT_METADATA.json")[0])
    cp_rec = Recorder(cost(), store.retain, max_calls=64)
    owner, control = saved_checkpoint.load(base, kernel, cp_metadata, recorder=cp_rec)
    frozen = saved_checkpoint.frozen_words(base, kernel)
    words = call(store, "paired.same_original_before_words", port.start_words, base, owner, control,
                 kernel_identity=kernel.source_id)
    writer.save("BEFORE_WORDS.json", words)
    writer.reserve_file(2 << 20)
    before_npz = once_support.save_new11(writer.root, "NEW11_BEFORE", owner, control)
    writer.adopt_existing(before_npz["file"], 2 << 20)
    store.snapshot("paired.actual_before_checkpoint_file", before_npz)
    control_words = direct_support.frozen_controls(owner, control)
    store.set_phase("fee_admission")
    fee_source = hashlib.sha256(read(old / "bindings/ORIGINAL_T_FEE_CONTRACT.txt")[0]).hexdigest()
    price = call(store, "paired.original_fixed_price", mm4_fees.policy, fee_source)
    fees = tuple(call(store, "paired.original_row%d_fees" % i, mm4_fees.per_row, packet, price)
                 for i, packet in enumerate(public["packets"]))
    writer.save("FIXED_FEES.json", {"price": price, "fees": fees,
        "projection": "Fraction numerator/denominator and tuple-to-JSON-list; typed original retained"})
    mf = json.loads(read(root / "SOURCE_MANIFEST.json")[0])
    cache = ExposedTargets(root, public, owner.source_manifest_sha256, arm=arm,
        retain=store.snapshot, reader_source_sha=mf["files"]["source/hl_cache.py"]["sha256"],
        run_identity=store.run_identity)
    counts = tuple(len(act.selected_positions(p, 0, 0)) for p in public["packets"])
    if counts != (4, 4): raise ValueError("Original four T slots; supervision does not enlarge its parameters")
    expected = (full if arm == "joint" else direct).expected_work(counts)
    writer.save("EXPECTED_ENDPOINT_WORK.json", expected)
    store.snapshot("paired.fixed_arm_work_before_science", {"arm": arm, "full_endpoint_work": expected,
        "new_block_step": "1/16", "joint11_or_Direct8": 11 if arm == "joint" else 8,
        "fixed_Direct_training_mask": 15, "posthoc_static_menu_not_training_selection": True})

    client = adapter = None
    if arm == "joint":
        native_binding = json.loads(read(old / "bindings/NATIVE_ORIGIN.json")[0])["binding"]
        read(native_binding["binary_path"], 16 << 20,
             {"bytes": 593656, "sha256": native_binding["binary_sha256"]})
        client = NativeClient(native_binding, retain=store.native, before_compute=store.gate)
        client_slot.append(client)
        adapter = native.ModalNativeAdapter(q, driver, client)
    first_phase, second_phase = C.RELEASE_PHASES[arm]
    store.set_phase(first_phase)
    before_rec = Recorder(expected, store.retain, max_calls=1600 if arm == "joint" else 800)
    if arm == "joint":
        baseline = full.run(base, owner, control, public, kernel, adapter, fees,
                            cache.binding, cache, recorder=before_rec)
        before_reference = store.returned_reference("modal.complete_endpoint_return_before_checks", baseline)
        before_hard = once_support.compact_endpoint(baseline)
    else:
        baseline = direct.run(base, owner, public, fees, cache, recorder=before_rec)
        before_reference = store.returned_reference("mm4.direct.complete_endpoint_return_before_checks", baseline)
        before_hard = direct_support.compact_hard(baseline)
    writer.save("HARD_BEFORE.json", before_hard)
    writer.save("BEFORE_STATIC_PAYLOADS.json", reports.static_payloads(baseline))
    store.set_phase("fixed_lower_definition")
    if arm == "joint":
        bound = lower_binding.build_bindings(baseline, public_binding_sha256=C.PUBLIC_SOURCE,
                                              retain=store.snapshot)
        terminal = lower_terminal.LowerTerminal(C.LOWER_SOURCE, lower_terminal.CODEC_PINS,
            tuple(lower_terminal.LowerBinding(**v).validate() for v in bound["bindings"]), store.snapshot).validate()
        definition = terminal.definition
        writer.save("BINDING_RETURN.json", bound)
        export = {"schema": "ndu.mm4.hard-lower.matched-definition-export.v1", "definition": definition,
            "terminal_definition_identity": terminal.identity, "source_manifest_sha256": source_sha,
            "lower_source_manifest_sha256": C.LOWER_SOURCE, "run_identity": store.run_identity,
            "before_words": words, "before_checkpoint": before_npz,
            "cohort_identity": public["cohort_identity"], "generation_identity": baseline["generation_close"]["identity"],
            "complete_before_return": before_reference, "original_export_evidence": cache.evidence,
            "definition_frozen_before_any_new_update": True, "previously_exposed_development": True,
            "Direct_must_not_import_updated_Joint_parameters": True}
        store.snapshot("paired.complete_frozen_lower_definition_export", export, compare=True)
        writer.save("FROZEN_LOWER_EXPORT.json", export)
    else:
        if type(joint_export) is not dict or joint_export["schema"] != "ndu.mm4.hard-lower.matched-definition-export.v1":
            raise ValueError("Complete admitted new Joint definition, not its updated weights")
        if (joint_export["run_identity"] != store.run_identity or joint_export["source_manifest_sha256"] != source_sha
                or joint_export["lower_source_manifest_sha256"] != C.LOWER_SOURCE
                or joint_export["before_words"] != project(words)
                or joint_export["cohort_identity"] != public["cohort_identity"]):
            raise ValueError("Same before start, same actual N2 and same frozen definition source")
        definition = joint_export["definition"]
        terminal = lower_binding.admit_direct_export(definition,
            expected_definition_identity=joint_export["terminal_definition_identity"],
            expected_source_manifest_sha256=C.LOWER_SOURCE, target_return=baseline["target_cache_return"],
            packets=public["packets"], retain=store.snapshot)
        # The pinned admission restores only the documented tuple fields from
        # the public JSON export; subsequent equality is on this actual ABI.
        definition = terminal.definition
        for i, row in enumerate(baseline["rows"]):
            if row["frames"][("static", 15)].output.identity != terminal.bindings[i].baseline_output_identity:
                raise ValueError("Independent Direct restored exactly the original shared BEFORE output")
    writer.save("TERMINAL_DEFINITION.json", definition)
    store.set_phase(arm + "_lower_update")
    if arm == "joint":
        update = port.joint_one_step(base, owner, control, baseline["rows"], fees, adapter, terminal,
            kernel_identity=kernel.source_id, proposal_source_sha256=source_sha, retain=store.live)
        before_tape = update["live_before_tape"]
        preference_before = reports.hard_and_lower_preferences(baseline, before_tape, retain=store.snapshot)
        before_value = before_tape.context_value
    else:
        update = port.direct_one_step(base, owner, control, baseline["rows"], fees, terminal,
            kernel_identity=kernel.source_id, proposal_source_sha256=source_sha, retain=store.snapshot)
        before_tape = update["live_before_tape"]
        preference_before = {"native_used": False, "static_preference_is_fixed_ETA4": True}
        before_value = before_tape["returned"]["value"]
    before_lower_check = reports.lower_comparison(before_tape, baseline, arm=arm, retain=store.snapshot)
    writer.save("LOWER_BEFORE.json", {"value": before_value, "terminal_definition_identity": terminal.identity,
        "pointwise_hard_comparison": before_lower_check, "preference_law": preference_before,
        "ordinary_F64_objective_not_full_IEEE_interval": True})
    returned = update["returned"]
    gradient_pin = save_arrays(writer, "GRADIENTS_NEW11", gradients(returned["parameters"]), store)
    direction_pin = save_arrays(writer, "DIRECTIONS_NEW11", returned["directions"], store)
    proposal = returned["proposal"]; next_owner, next_control = proposal["actuator"], proposal["critic"]
    writer.reserve_file(2 << 20)
    after_npz = once_support.save_new11(writer.root, "NEW11_AFTER", next_owner, next_control)
    writer.adopt_existing(after_npz["file"], 2 << 20)
    store.snapshot("paired.actual_after_checkpoint_file", after_npz)
    saved_checkpoint.require_frozen(base, kernel, frozen)
    if arm == "direct": direct_support.require_frozen_controls(next_owner, next_control, control_words)

    store.set_phase(second_phase)
    after_rec = Recorder(expected, store.retain, max_calls=1600 if arm == "joint" else 800)
    if arm == "joint":
        candidate = full.run(base, next_owner, next_control, public, kernel, adapter, fees,
                             cache.binding, cache, recorder=after_rec)
        after_reference = store.returned_reference("modal.complete_endpoint_return_before_checks", candidate)
        after_hard = once_support.compact_endpoint(candidate)
    else:
        candidate = direct.run(base, next_owner, public, fees, cache, recorder=after_rec)
        after_reference = store.returned_reference("mm4.direct.complete_endpoint_return_before_checks", candidate)
        after_hard = direct_support.compact_hard(candidate)
    # Save actual hard gains/losses before any subsequent ordinary-branch gate.
    writer.save("HARD_AFTER.json", after_hard)
    writer.save("AFTER_STATIC_PAYLOADS.json", reports.static_payloads(candidate))
    payloads = (once_support if arm == "joint" else direct_support).payload_comparison(baseline, candidate)
    store.snapshot("paired.complete_hard_payload_comparison", payloads)
    writer.save("ALL_HARD_PAYLOAD_COMPARISONS.json", payloads)
    store.set_phase(arm + "_lower_after")
    if terminal.definition != definition: raise ValueError("Frozen target labels and bound definition changed")
    if arm == "joint":
        after_tape = live.forward(base, next_owner, candidate["rows"], fees, adapter, terminal.provider,
            terminal_definition_identity=terminal.identity, retain=store.live)
        preference_after = reports.hard_and_lower_preferences(candidate, after_tape, retain=store.snapshot)
        unchanged_preference = port.require_same_preferences(before_tape, after_tape, retain=store.snapshot)
        after_value = after_tape.context_value
    else:
        after_tape = direct_live.forward(base, next_owner, candidate["rows"], fees, terminal,
            retain=store.snapshot, label="hard_lower.Direct.after_mask15")
        preference_after = {"native_used": False, "static_preference_is_fixed_ETA4": True}
        unchanged_preference = {"old23_and_control_words_frozen": True, "ETA": 4}
        after_value = after_tape["returned"]["value"]
    after_lower_check = reports.lower_comparison(after_tape, candidate, arm=arm, retain=store.snapshot)
    writer.save("LOWER_AFTER.json", {"value": after_value, "terminal_definition_identity": terminal.identity,
        "pointwise_hard_comparison": after_lower_check, "preference_law": preference_after,
        "before_after_preference_guard": unchanged_preference,
        "ordinary_F64_objective_not_full_IEEE_interval": True})
    saved_checkpoint.require_frozen(base, kernel, frozen)
    if arm == "direct": direct_support.require_frozen_controls(next_owner, next_control, control_words)
    cache_record = cache.record(); store.snapshot("paired.complete_target_cache_record", cache_record)
    if cache_record["failed"] or cache_record["returned_reuses"] != 2 or cache_record["full_export_reads"] != 3:
        raise ValueError("One old target export load and two completed current-arm uses")
    store.set_phase("native_close")
    if client is not None:
        client.close()
        if client.sequence != 42 or len(client.contexts) != 32: raise ValueError("One full fresh native session")
    count_report = reports.counts(store, arm=arm)
    lower_gain = after_value - before_value
    if arm == "joint":
        hard_metrics = {"hard_recursive_NDU_gain": after_hard["recursive_NDU"] - before_hard["recursive_NDU"],
            "hard_external_CE_gain": after_hard["external_CE"] - before_hard["external_CE"],
            "after_fixed_static15": after_hard["constant_static_values"][15]}
    else:
        hard_metrics = {"hard_fixed_static15_CE_gain": after_hard["fixed_static15_value"] - before_hard["fixed_static15_value"],
                        "after_fixed_static15": after_hard["fixed_static15_value"]}
    result = {"schema": "ndu.mm4.hard-lower.arm-result.v1", "passed": True, "arm": arm,
        "source_manifest_sha256": source_sha, "lower_source_manifest_sha256": C.LOWER_SOURCE,
        "run_identity": store.run_identity, "cohort_identity": public["cohort_identity"],
        "terminal_definition_identity": terminal.identity, "fixed_Direct_training_mask": 15,
        "before_words": words, "before_owner": owner.identity, "before_control": control.identity,
        "after_owner": next_owner.identity, "after_control": next_control.identity,
        "before_lower": before_value, "after_lower": after_value, "lower_gain": lower_gain,
        "lower_improved": lower_gain > 0, "hard_metrics": hard_metrics,
        "hard_before": before_hard, "hard_after": after_hard,
        "hard_complete_return_references": (before_reference, after_reference),
        "checkpoints": {"before": before_npz, "after": after_npz, "gradients": gradient_pin, "directions": direction_pin},
        "direction_report": returned["direction_report"], "proposal_changes": proposal["changes"],
        "payload_comparison": payloads, "counts": count_report,
        "fee_contracts": project(fees), "target_cache": cache_record,
        "scope": {"execution_pass_is_not_gain_or_adoption": True, "automatic_adoption": False,
            "negative_results_retained": True, "same_before_independent_own_gradient": True,
            "same_fixed_step": "1/16", "old23_kernel_and_encoder_updates": 0,
            "new_foundation_encoder_calls": 0, "original_public_decode_calls_this_arm": 8,
            "old_authorized_development_only": True, "N7_or_future_holdout_access": False,
            "new_private_target_source_reads": 0, "original_export_body_reads": 3,
            "original_hard_score_recomputed_on_all_new_payloads": True,
            "all640_payloads_not_called_pre_target_or_unseen": True,
            "no_extra_FD_or_terminal_qualification_in_this_normal": True,
            "fixed_utility_verified_by_actual_coefficient_and_law_words": arm == "joint",
            "Direct_control_blocks_functionally_inactive_and_frozen": arm == "direct"}}
    store.snapshot("paired.complete_arm_result_before_final_gates", result, compare=True)
    writer.save("RESULT.json", result)
    return result
