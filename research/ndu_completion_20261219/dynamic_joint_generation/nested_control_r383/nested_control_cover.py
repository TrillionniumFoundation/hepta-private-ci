"""Conditional gate/allocation/inner-stage bounds for one fixed real target.

Consumes externally justified strict bands, inner value gaps and moduli.
No probability, risk, H, model, filesystem or provider evaluation occurs.
"""
from fractions import Fraction as Q
from allocation_control import binding, rational, work, cover_bounds
from gate_vertex_law import vertices
from gate_symmetry import symbolic_latent_classes


class PortfolioCoverRefusal(ValueError):
    pass


def need(value, message):
    if not value:
        raise PortfolioCoverRefusal(message)


def allocation_value_modulus(state, span, beta, inverse_slope):
    """Uniform modulus under the fixed-event theorem; premises are external."""
    need(type(state) is tuple and len(state) == 4
         and all(type(v) is int and 0 <= v <= 2 for v in state),
         "original physical state")
    i, s, budget, ticks = state
    need(i+s+budget == 2 and max(i, s) <= 2-ticks
         and budget > 0 and ticks > 0, "nonforced original state")
    span, beta, inverse_slope = (rational(v) for v in (span, beta, inverse_slope))
    need(span >= 0 and beta >= 0 and inverse_slope > 0,
         "nonnegative span and beta; positive inverse slope")
    kappa = Q(8, 3) if budget == 1 else Q(2)
    return work(work(kappa*work(span+work(beta*work(span*span)/2)))/inverse_slope)


def combine_real_control_covers(box, class_mode, covers, stop_band, tolerance,
                                target_binding, witness_scope, journal):
    """Compose complete per-vertex covers; all bounds concern one real target."""
    need(type(journal) is dict and not journal, "fresh caller-retained journal")
    journal.update(status="STARTED", first_error=None, covers=[],
                   cover_calls_started=0, cover_calls_completed=0,
                   risk_calls=0, H_calls=0, model_calls=0, provider_calls=0)
    try:
        target = binding(target_binding)
        tolerance = rational(tolerance)
        need(tolerance >= 0, "nonnegative global tolerance")
        need(witness_scope in ("DECLARED_REAL_EXTENSION", "MACHINE_SUBSET"),
             "explicit real witness subset scope")
        all_vertices = vertices(box)
        journal.update(binding=target, all_vertices=all_vertices,
                       class_mode=class_mode, witness_scope=witness_scope)
        if class_mode == "ALL_VERTICES":
            expected = tuple(v["id"] for v in all_vertices)
        elif class_mode == "SYMBOLIC_LATENT_CLASSES":
            sjournal = {}
            journal["symmetry_journal"] = sjournal
            symmetry = symbolic_latent_classes(box, sjournal)
            expected = tuple(g["representative"] for g in symmetry["groups"])
        else:
            raise PortfolioCoverRefusal("explicit full-vertex or symbolic-class mode")
        journal["expected_cover_ids"] = expected
        need(type(covers) is tuple and len(covers) == len(expected),
             "every required vertex or class has one cover")
        choices, uppers = [], []
        if stop_band is not None:
            need(type(stop_band) is tuple and len(stop_band) == 2, "direct STOP band")
            sl, su = (rational(v) for v in stop_band)
            need(sl <= su, "ordered direct STOP band")
            choices.append(("STOP", None, None, sl))
            uppers.append(su)
        for index, (cover, expected_id) in enumerate(zip(covers, expected)):
            row = {"index": index, "status": "STARTED", "prepared_samples": [],
                   "cover_journal": {}}
            journal["covers"].append(row)
            need(type(cover) is dict and set(cover) ==
                 {"vertex_id", "samples", "leaves", "eligible_ids", "lipschitz"},
                 "complete per-vertex cover input")
            need(cover["vertex_id"] == expected_id,
                 "canonical complete vertex or class order")
            row["vertex_id"] = expected_id
            need(type(cover["samples"]) is tuple and 1 <= len(cover["samples"]) <= 129,
                 "bounded nonempty inner-stage anchors")
            row.update(selected_records=[], current_sample_index=None, samples_completed=0)
            for sample_index, sample in enumerate(cover["samples"]):
                row["current_sample_index"] = sample_index
                need(type(sample) is dict and set(sample) ==
                     {"id", "x", "band", "inner_value_gap", "binding", "control_id"},
                     "complete selected-action and inner-gap record")
                need(binding(sample["binding"]) == target, "same complete target")
                cid = sample["control_id"]
                need(type(cid) is str and 0 < len(cid) <= 256 and "\n" not in cid,
                     "bounded retained control witness identifier")
                need(type(sample["band"]) is tuple and len(sample["band"]) == 2,
                     "selected-action strict value band")
                lo, hi = (rational(v) for v in sample["band"])
                gap = rational(sample["inner_value_gap"])
                need(lo <= hi and gap >= 0, "ordered selected band and nonnegative inner gap")
                ident, x = sample["id"], rational(sample["x"])
                need(type(ident) is str and 0 < len(ident) <= 128 and 0 <= x <= 1,
                     "bounded anchor identifier and unit allocation")
                row["selected_records"].append({
                    "id": ident, "x": x, "band": (lo, hi), "inner_value_gap": gap,
                    "binding": target, "control_id": cid})
                row["prepared_samples"].append({
                    "id": ident, "x": x,
                    "band": (lo, work(hi+gap)), "binding": target})
                row["samples_completed"] = sample_index + 1
            journal["cover_calls_started"] += 1
            result = cover_bounds(tuple(row["prepared_samples"]), cover["leaves"],
                                  cover["eligible_ids"], cover["lipschitz"], None,
                                  tolerance, target, witness_scope, row["cover_journal"])
            journal["cover_calls_completed"] += 1
            row.update(status="COMPLETE", result=result)
            uppers.append(result["upper"])
            if result["lower"] is not None:
                choices.append(("CONTINUE", expected_id, result["chosen_anchor_id"],
                                result["lower"]))
        upper = max(uppers)
        chosen = max(choices, key=lambda r: r[3]) if choices else None
        lower = chosen[3] if chosen else None
        need(lower is None or lower <= upper, "consistent complete global bounds")
        gap = None if lower is None else work(upper-lower)
        control_id = None
        if chosen and chosen[0] == "CONTINUE":
            selected_cover = next(r for r in journal["covers"]
                                  if r["vertex_id"] == chosen[1])
            control_id = next(r["control_id"] for r in selected_cover["selected_records"]
                              if r["id"] == chosen[2])
        result = {
            "status": "CONDITIONAL_GLOBAL_REAL_BOUNDS" if chosen
                      else "NO_ELIGIBLE_REAL_LOWER_WITNESS",
            "binding": target, "class_mode": class_mode,
            "witness_scope": witness_scope, "lower": lower, "upper": upper,
            "gap": gap, "tolerance_met": gap is not None and gap <= tolerance,
            "chosen_kind": chosen[0] if chosen else None,
            "chosen_vertex_id": chosen[1] if chosen else None,
            "chosen_anchor_id": chosen[2] if chosen else None,
            "chosen_control_id": control_id,
            "all_original_vertex_ids": tuple(v["id"] for v in all_vertices),
            "all_required_cover_ids": expected,
            "complete_real_covers_retained": True,
            "external_value_bands_inner_gaps_moduli_and_feasibility_required": True,
            "symbolic_classes_require_full_event_payoff_cost_invariance":
                class_mode == "SYMBOLIC_LATENT_CLASSES",
            "machine_subset_means_real_target_at_admitted_controls_only": True,
            "machine_numeric_bridge_established": False,
            "shared_neural_realizability_established": False,
            "full_policy_setup_or_recursive_regret_established": False,
            "risk_H_model_provider_evaluations": 0,
        }
        journal.update(status="COMPLETE", result=result)
        return result
    except BaseException as error:
        journal.update(status="FAILED_OR_REFUSED",
                       first_error={"type": type(error).__name__, "message": str(error)})
        raise
