"""Actual same-owner static8 and complete dynamic8; no weight update or selector."""
from fractions import Fraction as Q
from hashlib import sha256
import numpy as np
import natural400_core as core
import natural400_terminal as terminal
import natural400_objective as objective
from natural400_bank import Observations
from natural400_kernel import FrozenInnovationKernel
from nhp_contract import CInitial, INDICES, point, word, BASELINE_TOLERANCE
from nhp_owner import inventory
from nhp_evaluate import _static_checks
from nhp_result_base import plain

def preflight(owner, kernel, baseline, binding):
    if type(owner) is not core.Owner or type(kernel) is not FrozenInnovationKernel or type(baseline) is not CInitial:
        raise TypeError("Exact accepted owner, frozen kernel and original C baseline")
    owner.validate(); kernel.check(); baseline.validate()
    checks = {"selected_owner": owner.identity == binding["selected_owner"],
        "selected_all17_words": plain(inventory(owner)) == binding["selected_parameters"],
        "original_C_distinct": baseline.owner_identity == binding["original_C_owner"],
        "unchanged_input": owner.input_weights.identity == baseline.input_owner_identity,
        "unchanged_kernel": kernel.source_id == baseline.kernel_identity,
        "fixed_profile": (core.CAP, core.INIT_UNITS, core.EMIT_UNITS, core.REFINE_UNITS,
                          core.TICKS, core.FLOOR, core.INTERIOR) == (52, 7, 9, 18, 16, 1/16, 13/16)}
    return {"passed": all(checks.values()), "checks": checks, "owner": owner.identity,
        "historical_owner": baseline.owner_identity, "parameter_words": 825327,
        "new_parameter_updates": 0}

def observations(batch, restored, baseline):
    if type(batch) is not Observations or type(restored) is not Observations:
        raise TypeError("Original complete observation batches")
    batch.validate(); restored.validate(); baseline.validate()
    checks = {"fixed_train_indices": batch.split == "train" and batch.indices == INDICES,
        "same_identity": batch.identity == restored.identity == baseline.observations_identity,
        "same_packets": tuple(p.identity for p in batch.packets) == baseline.packet_identities,
        "same_embedding_words": batch.embedding.tobytes() == restored.embedding.tobytes(),
        "same_missing_words": batch.missing.tobytes() == restored.missing.tobytes()}
    return {"passed": all(checks.values()), "checks": checks, "observations_identity": batch.identity}

def generate(meter, label, owner, batch, kernel, *, static):
    if type(static) is not bool: raise TypeError("Explicit fixed mode")
    tree = core.forward(owner, batch.embedding, batch.packets, kernel, static=static)
    tree_capture = meter.keep(label + "_actual_tree", tree)
    emissions = core.emit_all(tree)
    emission_capture = meter.keep(label + "_complete_emissions", emissions)
    return {"tree": tree, "emissions": emissions,
        "tree_capture": tree_capture, "emission_capture": emission_capture}

def score(meter, label, stage, targets, adapter):
    scored = terminal.score_tree(stage["tree"], stage["emissions"], targets)
    score_capture = meter.keep(label + "_actual_hard_scores", scored)
    value = objective.evaluate_actual(stage["tree"], scored, adapter, retain_c0=meter.c0_retainer())
    objective_capture = meter.keep(label + "_actual_objective", value)
    return {**stage, "scores": scored, "objective": value,
        "score_capture": score_capture, "objective_capture": objective_capture}

def compare(static, dynamic, reference, original_C, owner, binding):
    baseline = original_C["baseline"]
    st, dt = static["tree"], dynamic["tree"]
    sv, dv = static["objective"], dynamic["objective"]
    for tree, value in ((st, sv), (dt, dv)):
        tree.validate(); objective._admit_objective(tree, value)
    sr, dr = st.nodes[()], dt.nodes[()]
    checks = {"static_" + key: value for key, value in _static_checks(static).items()}
    checks.update({
        "same_exact_owner_object": st.owner is owner and dt.owner is owner,
        "same_full17_words": plain(inventory(owner)) == binding["selected_parameters"],
        "same_input_identity": st.input_tape.identity == dt.input_tape.identity,
        "same_frozen_kernel": st.kernel is dt.kernel and st.kernel.source_id == baseline.kernel_identity,
        "same_ordered_packets": tuple(p.identity for p in st.packets)
            == tuple(p.identity for p in dt.packets) == baseline.packet_identities,
        "dynamic21": not dt.static and len(dt.nodes) == 21 and set(dynamic["emissions"]) == set(dt.nodes)
            and all(len(rows) == 8 for rows in dynamic["emissions"].values()),
        "same_initial_state_words": all(a.tobytes() == b.tobytes() for a,b in zip(sr.state.arrays(),dr.state.arrays())),
        "same_root_readout_words": sr.readout_tape.output.tobytes() == dr.readout_tape.output.tobytes(),
        "same_root_head_words": all(a.tobytes() == b.tobytes() for a,b in zip(sr.head_tape.outputs,dr.head_tape.outputs)),
        "dynamic_actual_scope": dv.scope == objective.ACTUAL,
        "actual_full_c0": dv.metrics["c0_forward_batch_calls"] == 10
            and dv.metrics["c0_scalar_forward_calls"] == 80 and len(dv.implicit_steps) == 10,
        "dynamic_physics": dt.ledger["qvi_tick_examples"] == 2560
            and dt.ledger["physical_edges"] == 160 and dt.ledger["innovation_kernel_examples"] == 80,
        "dynamic_tariffs": dv.metrics["base_init_units"] == 7 and dv.metrics["maximum_path_units"] == 52,
        "unchanged_original_C_B": baseline.external_ce_f64le == reference["historical_B_word"],
        "original_static_CE_tolerance": abs(point(word(sv.external_ce))-point(reference["ce_word"])) <= BASELINE_TOLERANCE,
        "original_static_NDU_tolerance": abs(point(word(sv.recursive_ndu))-point(reference["ndu_word"])) <= BASELINE_TOLERANCE})
    per_row = []
    for i, packet in enumerate(st.packets):
        emitted = static["emissions"][()][i]
        old = reference["emissions"][()][i]
        actual = static["scores"]["exact_hard_scores"][()][i]
        prior = reference["scores"]["exact_hard_scores"][()][i]
        root = dynamic["scores"]["exact_hard_scores"][()][i]
        checks["row_%d_original_hard_payloads" % i] = emitted["payloads"] == old["payloads"]
        checks["row_%d_original_quality_fee_target" % i] = all(actual[key] == prior[key]
            for key in ("quality", "gross_quality", "fees", "external_net_reward", "target_identity"))
        checks["row_%d_dynamic_root_same_payload" % i] = (
            dynamic["emissions"][()][i]["payloads"] == emitted["payloads"])
        checks["row_%d_dynamic_root_fee" % i] = (
            root["gross_quality"] == actual["gross_quality"]
            and root["fees"]["external_total_fee"] - actual["fees"]["external_total_fee"] == terminal.UNIT_PRICE)
        for path in dv.paths:
            row = dynamic["scores"]["exact_hard_scores"][path][i]
            if (row["observation_identity"] != packet.identity
                    or row["target_identity"] != actual["target_identity"]
                    or row["fees"]["abstract_path_units"] != 16 + 18*len(path)
                    or row["fees"]["depth"] != len(path) or row["fees"]["mode"] != "dynamic"):
                checks["all_dynamic_paths_same_target_and_tariff"] = False
        per_row.append({"row": i, "bank_index": INDICES[i], "packet": packet.identity,
            "static_gross": actual["gross_quality"], "static_net": actual["external_net_reward"],
            "historical_C_net": original_C["C_original_net_rewards"][i],
            "dynamic_root_gross": root["gross_quality"], "dynamic_root_net": root["external_net_reward"],
            "static_payload_sha256": tuple(sha256(raw).hexdigest() for raw in emitted["payloads"]),
            "dynamic_context_ndu_word": word(float(dv.context_values[i]))})
    checks.setdefault("all_dynamic_paths_same_target_and_tariff", True)
    mass = dv.physical_path_mass.sum(axis=1)
    checks["same_declared_F64_mass_tolerance"] = bool(np.all(np.abs(mass-1.0) <= 3e-14))
    words = {"historical_C_CE": baseline.external_ce_f64le,
        "original_accepted_static_CE": reference["ce_word"], "original_accepted_static_NDU": reference["ndu_word"],
        "new_static_CE": word(sv.external_ce), "new_static_NDU": word(sv.recursive_ndu),
        "new_dynamic_CE": word(dv.external_ce), "new_dynamic_NDU": word(dv.recursive_ndu)}
    differences = {"dynamic_CE_minus_same_owner_static": point(words["new_dynamic_CE"])-point(words["new_static_CE"]),
        "dynamic_NDU_minus_same_owner_static": point(words["new_dynamic_NDU"])-point(words["new_static_NDU"]),
        "static_CE_minus_historical_B": point(words["new_static_CE"])-point(words["historical_C_CE"]),
        "dynamic_CE_minus_historical_B": point(words["new_dynamic_CE"])-point(words["historical_C_CE"])}
    return {"passed": all(checks.values()), "checks": checks, "words": words, "differences": differences,
        "dynamic_at_least_historical_B": differences["dynamic_CE_minus_historical_B"] >= 0,
        "dynamic_CE_above_same_owner_static": differences["dynamic_CE_minus_same_owner_static"] > 0,
        "dynamic_NDU_above_same_owner_static": differences["dynamic_NDU_minus_same_owner_static"] > 0,
        "static_CE_word_equal_original": words["new_static_CE"] == reference["ce_word"],
        "static_NDU_word_equal_original": words["new_static_NDU"] == reference["ndu_word"],
        "static_tolerance_exact": BASELINE_TOLERANCE, "per_row": tuple(per_row),
        "static_metrics": sv.metrics, "dynamic_metrics": dv.metrics,
        "no_deployment_selection": True, "all_differences_are_saved_F64_word_rationals": True,
        "new_interval_or_true_population_claim": False, "fixed_same_owner": owner.identity}
