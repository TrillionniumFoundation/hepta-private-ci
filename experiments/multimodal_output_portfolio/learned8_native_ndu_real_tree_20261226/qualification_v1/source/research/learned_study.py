"""One explicit learned8 full-NDU qualification, not hard-codec optimization."""
import math
import numpy as np
import qvi_batch as q
import ndu_weighted_driver as driver
import hcsn_weighted_adapter as old_adapter
import natural400_walsh_readout_core as core
import natural400_walsh_readout_adjoint as adjoint
import natural400_objective_walsh_readout_native as objective
import walsh_readout_parameters as parameters
from natural400_common import owned
from native_walsh_readout_entry import NativeWalshReadoutScope
from learned_meter import Patch, bind
from learned_contract import (COUNTS, CALLS, MEASURED, READOUT_WORK, NATIVE_COMMANDS,
    NATIVE_CALLBACKS, C0_CALLBACKS, SCHEMA)
from learned_tree_plan import H, EXTRA_INITIAL_FEE
from learned_tree_checks import fixed_readout_words, zero_endpoint_compatibility, same_owner_static_root, static_moment_translation
from walsh_tree_inputs import load
from learned_baseline import restore_projection
from walsh_readout_math import (directions, shifted_owner, make_extension, extension,
    attach_leaf_bars, pair_gradient, finite_difference, references, once_chain_check, fee_check)

def check(meter, name, row):
    meter.keep(name + "_return_before_assert", row)
    if row.get("passed") is not True: raise AssertionError("Fixed full-NDU check: " + name)

def count_summary(meter):
    # Synchronize outstanding pure returns before claiming durable completion.
    meter.store.flush("before_complete_matrix_count_check")
    actual = meter.record(); totals = {}
    for key, row in actual["calls"].items():
        name = key.split(":", 1)[1]
        target = totals.setdefault(name, {k: 0 for k in row})
        for k, v in row.items(): target[k] += v
    errors = []
    if set(totals) != set(COUNTS): errors.append("Actual role membership")
    for name, number in COUNTS.items():
        row = totals.get(name, {})
        if (any(row.get(k) != number for k in ("requested", "attempted", "returned"))
            or row.get("failed") != 0 or row.get("refused_before_call") != 0):
            errors.append({"role": name, "expected": number, "actual": row})
    for key, row in actual["calls"].items():
        if (actual["recorded_by_role"].get(key) != row["returned"]
            or actual["retained_by_role"].get(key) != row["returned"]):
            errors.append({"incomplete_return_frontier": key})
    for key in ("actual_returned_calls", "recorded_return_calls", "durable_return_calls"):
        if actual[key] != CALLS: errors.append({key: actual[key], "expected": CALLS})
    if any(actual[k] for k in ("pending_return_ids", "actual_returned_without_complete_capture_ids",
                               "logging_errors", "open_call_ids")):
        errors.append("Actual ledger or return frontier incomplete")
    if meter.measured != MEASURED: errors.append({"measured": meter.measured})
    commands = {}
    for row in meter.native_rows:
        if row.get("operation") == "native_numeric" and row.get("phase") == "request":
            commands[row["command"]] = commands.get(row["command"], 0) + 1
    terminal = [r for r in meter.native_rows if r.get("operation") == "native_worker_terminal"]
    if (commands != NATIVE_COMMANDS or len(meter.native_rows) != NATIVE_CALLBACKS
        or len(meter.c0_rows) != C0_CALLBACKS or len(terminal) != 1
        or terminal[0].get("exit_code") != 0 or terminal[0].get("failed")
        or terminal[0].get("stdout_tail_hex") or terminal[0].get("stderr_hex")):
        errors.append({"native_commands": commands, "native_callbacks": len(meter.native_rows),
                       "c0_callbacks": len(meter.c0_rows), "terminal": terminal})
    work = {k: sum(row[k] for row in meter.tree_work) for k in READOUT_WORK}
    if work != READOUT_WORK: errors.append({"additional_readout_work": work})
    if ([x["static"] for x in meter.tree_names] != [False] * 6 + [True]
        or [x["nodes"] for x in meter.tree_names] != [21] * 6 + [1]):
        errors.append({"trees": meter.tree_names})
    return {"passed": not errors, "mismatch": errors, "actual_totals": totals,
        "expected_totals": COUNTS, "actual_counts": actual, "named_calls": CALLS,
        "native_commands": commands, "native_callback_count": len(meter.native_rows),
        "c0_callback_count": len(meter.c0_rows), "measured": dict(meter.measured),
        "tree_work": tuple(meter.tree_work), "readout_work": work,
        "tree_identities": tuple(meter.tree_names), "forbidden_calls": 0}

def run(meter, retained_input, baseline_admission, build_binding, output, source_sha):
    meter.phase = "retained_input"; meter.case = "original428_and_compact_N2"
    fixture = meter.call("restore_compact_input", lambda b, o: load(
        b, o, lambda row: meter.snapshot("original_input_read", row)), retained_input, str(output))
    saved = meter.call("restore_saved_baseline", restore_projection, baseline_admission, fixture)
    words = meter.call("fixed_readout_words", fixed_readout_words)
    fee = owned(np.array(EXTRA_INITIAL_FEE, dtype="<f8"))
    meter.phase = "learned8_native_ndu"
    adapter = old_adapter.HcsnWeightedAdapter(q, driver)
    with Patch(meter, adapter) as patch:
        bind(patch)
        zero_owner = meter.call("extend_original_owner", parameters.extend_owner,
            fixture["owner"], words["potentials"], words["zero_mix"])
        owner = meter.call("extend_original_owner", parameters.extend_owner,
            fixture["owner"], words["potentials"], words["interior_mix"])
        fixture = dict(fixture, owner=owner)
        meter.case = "zero_mix_compatibility"
        zero = core.forward(zero_owner, fixture["embedding"], fixture["packets"], fixture["kernel"],
            source_manifest_sha256=source_sha, qualification_initial_fee=fee)
        zero_check = meter.call("zero_mix_old_words_check", zero_endpoint_compatibility, zero, saved)
        check(meter, "zero_endpoint_original_words", zero_check)
        del zero, zero_owner, saved
        direction = meter.call("fixed_joint_direction", directions, fixture)
        with NativeWalshReadoutScope(meter, patch, build_binding,
                                    before_compute=meter.store.gate) as native:
            meter.case = "nonzero_base"
            base = core.forward(owner, fixture["embedding"], fixture["packets"], fixture["kernel"],
                source_manifest_sha256=source_sha, qualification_initial_fee=fee)
            # One anchor and one coefficient construction. Never rebuild them
            # for either perturbation; both FD scales use this exact base.
            coefficients = meter.call("fixed_continuous_extension", make_extension, base)
            obj = objective.evaluate_independent_inputs(base, fixture["gross"], fixture["moments"],
                native.adapter, retain_c0=meter.c0_retainer(), native_profile=True)
            bars = native.recursive_cotangents(base, obj)
            bars = meter.call("attach_continuous_leaf_bars", attach_leaf_bars, bars, coefficients)
            gradient, upstream, reverse = adjoint.proposal_pullback(base, bars["head_bars"],
                bars["actor_logit_bars"], bars["signal_probability_bars"], bars["state_bars"])
            flat = meter.call("flatten_twenty_two_block_gradient", parameters.flatten_gradient, gradient)
            pairing = meter.call("full_direction_pairing", pair_gradient, flat, upstream, direction)
            exact = meter.call("new_saved_word_native_reference", references, obj, tuple(meter.native_rows))
            check(meter, "new_base_native_exact_reference", exact)
            if meter.first_bar is None or meter.bridge_bar is None:
                raise ValueError("Both actual initial and input-bridge returned bars required")
            chain = meter.call("single_root_chain", once_chain_check,
                upstream, meter.first_bar, meter.bridge_bar)
            check(meter, "one_direct_plus_one_encoded_input_chain", chain)
            reverse_ok = (reverse["complete_edge_reverse_sweeps"] == 20
                and reverse["initial_reverse_sweeps"] == 1
                and reverse["input_bridge_reverse_sweeps"] == 1
                and reverse["legacy_initial_reverse_sweeps"] == 0
                and reverse["learned_readout_reverse_examples"] == 42
                and reverse["learned_readout_parameter_blocks"] == 2)
            check(meter, "complete_physical_reverse_counts", {"passed": reverse_ok, "actual": reverse})
            cost = meter.call("declared_root_cost_check", fee_check, obj, base, bars)
            check(meter, "declared_dynamic_fee_once", cost)
            trials = []
            for h in (H, H / 2):
                values = []
                for sign in (1, -1):
                    meter.case = ("joint_h" if h == H else "joint_half") + ("_plus" if sign == 1 else "_minus")
                    trial_owner = meter.call("shifted_twenty_two_block_owner", shifted_owner, fixture, direction, sign * h)
                    embedding = owned(fixture["embedding"] + sign * h * direction["embedding"])
                    tree = core.forward(trial_owner, embedding, fixture["packets"], fixture["kernel"],
                        source_manifest_sha256=source_sha, qualification_initial_fee=fee)
                    gross = meter.call("continuous_leaf_extension", extension, tree, base, fixture, coefficients)
                    trial = objective.evaluate_independent_inputs(tree, gross, fixture["moments"],
                        native.adapter, retain_c0=meter.c0_retainer(), native_profile=True)
                    row = {"case": meter.case, "h": h, "sign": sign, "tree_identity": tree.identity,
                        "objective_identity": trial.identity, "recursive_ndu": float(trial.recursive_ndu),
                        "external_ce_fixed_M_diagnostic": float(trial.external_ce),
                        "gross": gross, "moments": fixture["moments"], "extra_initial_fee": EXTRA_INITIAL_FEE}
                    meter.keep("joint_scalar", row); values.append(row)
                    del trial, tree, trial_owner
                fd = meter.call("new_full_NDU_central_difference", finite_difference,
                    values[0]["recursive_ndu"], values[1]["recursive_ndu"], pairing["analytic"], h)
                trials.append(fd); check(meter, "joint_fd_" + str(len(trials)), fd)
            meter.case = "same_owner_static"
            static = core.forward(owner, fixture["embedding"], fixture["packets"], fixture["kernel"],
                source_manifest_sha256=source_sha, qualification_initial_fee=fee, static=True)
            static_check = meter.call("same_owner_static_root_check", same_owner_static_root, base, static)
            check(meter, "same_owner_static_root_words", static_check)
            translated = meter.call("static_moment_translation", static_moment_translation,
                                    fixture["packets"], fixture["moments"][()])
            # Extension is zero at the identical anchor root. This single-path
            # map does not call the old21-path extension or attach helper.
            static_obj = objective.evaluate_independent_inputs(static, {(): fixture["gross"][()]},
                {(): translated["moment"]}, native.adapter,
                retain_c0=meter.c0_retainer(), native_profile=True)
            # Analytic scalar root-fee identity, not an additional reverse call.
            static_fee_seed = {"fee_bars": {"extra_initial": owned(-static_obj.context_posterior)}}
            static_cost = meter.call("declared_root_cost_check", fee_check, static_obj, static, static_fee_seed)
            check(meter, "declared_static_fee_once_diagnostic", static_cost)
            static_report = {"tree": static.identity, "objective": static_obj.identity,
                "recursive_ndu": float(static_obj.recursive_ndu),
                "external_ce_diagnostic": float(static_obj.external_ce),
                "moment_translation": {k: v for k, v in translated.items() if k != "moment"},
                "fee_seed_source": "explicit scalar identity; no second cotangent or physical reverse"}
            scope = {"source_manifest_sha256": source_sha, "native_binding": native.adapter.native_binding,
                "original_owner": fixture["original_owner"].identity,
                "expanded_owner": owner.identity, "original_inputs": fixture["provenance"],
                "original_array_words": fixture["original_words"],
                "base_tree": base.identity, "base_objective": obj.identity,
                "base_recursive_ndu": float(obj.recursive_ndu),
                "base_external_ce_fixed_M_diagnostic": float(obj.external_ce),
                "parameter_names": parameters.NAMES, "parameter_words": 829263,
                "readout_words": 3144, "walsh_initial_words": 792,
                "original_parameter_words": 825327, "physical_reverse_counts": reverse,
                "embedding_bar_shape": upstream["embedding"].shape,
                "missing_bar_shape": upstream["missing"].shape,
                "external_CE_gradient_qualified": False, "cost_calibrated": False,
                "saved_G_is_new_hard_quality": False, "hard_codec_gradient_claimed": False,
                "training_or_adoption": False, "authority": "DENY_ALL"}
    counts = count_summary(meter); check(meter, "complete_fixed_work_matrix", counts)
    result = {"schema": SCHEMA, "passed": True, "scope": scope,
        "zero_endpoint": zero_check, "exact_reference": exact, "single_chain": chain,
        "root_cost": cost, "static_root": static_check, "static_cost": static_cost,
        "static": static_report, "direction_pairing": pairing, "full_NDU_fd": tuple(trials),
        "complete_counts": counts, "old_baseline_recomputed": False,
        "remaining_scope": "One fixed continuous leaf extension on retained N2. No new hard-score, policy adoption, or calibrated tariff claim."}
    meter.keep("complete_result_return_before_assert", result)
    return result
