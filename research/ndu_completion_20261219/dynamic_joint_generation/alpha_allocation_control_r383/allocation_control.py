"""Exact two-modal mask-law projection and conditional continuous-cover bounds.

Declared rational real target only. No Torch, risk/H, model, filesystem,
network, sampling, parameter mutation, or automatic evaluator calls.
"""
from fractions import Fraction as Q

EXTERNAL_BITS = 2048
WORK_BITS = 16384
MAX_SAMPLES = 129
MAX_LEAVES = 128
MASKS = ((0, 0), (1, 0), (0, 1), (1, 1))
BINDING_KEYS = frozenset(("context_id", "state_id", "parameter_generation",
                          "profile_target", "clock_contract", "cost_contract",
                          "continuation_generation", "setup_reference"))


class AllocationRefusal(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise AllocationRefusal(message)


def rational(value, external=True):
    need(type(value) is Q, "explicit exact Fraction")
    bits = EXTERNAL_BITS if external else WORK_BITS
    need(max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= bits,
         "external rational cap" if external else "working rational cap")
    return value


def work(value):
    return rational(value, external=False)


def binding(value):
    need(type(value) is dict and len(value) == len(BINDING_KEYS)
         and set(value) == BINDING_KEYS, "complete target binding")
    need(all(type(x) is str and 0 < len(x) <= 256 and "\n" not in x
             for x in value.values()), "bounded exact binding identifiers")
    return dict(value)


def begin(journal, operation):
    need(type(journal) is dict and not journal, "fresh caller-retained journal")
    journal.update(status="STARTED", operation=operation, first_error=None,
                   risk_calls=0, H_calls=0, model_calls=0, provider_calls=0,
                   parameter_writes=0)


def failed(journal, error):
    journal.update(status="FAILED_OR_REFUSED",
                   first_error={"type": type(error).__name__, "message": str(error)})


def mask_law(weights, rates, state, x, target_binding, journal):
    """One original two-latent law, lifted to an explicit exact real target."""
    begin(journal, "exact_mask_law")
    try:
        target = binding(target_binding)
        need(type(state) is tuple and len(state) == 4
             and all(type(v) is int and 0 <= v <= 2 for v in state),
             "original four-coordinate state")
        i, s, budget, ticks = state
        need(i + s + budget == 2 and max(i, s) <= 2 - ticks,
             "original physical state conservation")
        need(target["state_id"] == ":".join(map(str, state)), "state binding")
        x = rational(x)
        need(0 <= x <= 1, "real allocation interval")
        journal.update(state=state, allocation=(x, 1-x), binding=target)
        if budget == 0 or ticks == 0:
            journal["status"] = "DIRECT_STOP_REQUIRED"
            return {"status": "DIRECT_STOP_REQUIRED", "state": state,
                    "binding": target, "continue_evaluations": 0}
        need(type(weights) is tuple and len(weights) == 2, "two original latent weights")
        weights = tuple(rational(v) for v in weights)
        need(all(v >= 0 for v in weights) and sum(weights) == 1,
             "declared exact normalized weights; no implicit renormalization")
        need(type(rates) is tuple and len(rates) == 2
             and all(type(row) is tuple and len(row) == 2 for row in rates),
             "two by two fixed rates")
        rates = tuple(tuple(rational(v) for v in row) for row in rates)
        need(all(0 <= v <= 1 for row in rates for v in row), "unit rates")
        active = (i < 2, s < 2)
        effective = tuple(tuple(row[j] if active[j] else Q(0) for j in range(2))
                          for row in rates)
        a = work(sum(work(w * row[0]) for w, row in zip(weights, effective)))
        b = work(sum(work(w * row[1]) for w, row in zip(weights, effective)))
        c = work(sum(work(work(w * row[0]) * row[1])
                     for w, row in zip(weights, effective)))
        need(max(Q(0), a+b-1) <= c <= min(a, b), "latent cross moment bounds")
        # Coefficients are in ascending powers of x, in original MASKS order.
        coefficients = ((1-b, -a+b+c, -c), (Q(0), a-c, c),
                        (b, -b-c, c), (Q(0), c, -c))
        coefficients = tuple(tuple(work(v) for v in row) for row in coefficients)
        raw = tuple(work(row[0] + work(x * work(row[1] + work(x * row[2]))))
                    for row in coefficients)
        need(all(v >= 0 for v in raw) and sum(raw) == 1, "exact full mask law")
        legal = tuple(k for k, mask in enumerate(MASKS)
                      if sum(mask) <= budget and all(not mask[j] or active[j]
                                                     for j in range(2)))
        z = work(sum(raw[k] for k in legal))
        z_lower = Q(3, 4) if budget == 1 and all(active) else Q(1)
        need(z >= z_lower > 0, "positive hard-budget normalization")
        probabilities = tuple(work(raw[k] / z) for k in legal)
        need(sum(probabilities) == 1, "exact conditioned law")
        result = {"status": "DECLARED_REAL_MASK_LAW", "binding": target,
                  "state": state, "allocation": (x, 1-x),
                  "effective_latent_moments": (a, b, c),
                  "coefficient_order": ("constant", "linear", "quadratic"),
                  "fixed_full_mask_index": MASKS, "coefficients": coefficients,
                  "raw_probabilities": raw, "normalizer": z,
                  "normalizer_lower": z_lower,
                  "legal_masks": tuple(MASKS[k] for k in legal),
                  "probabilities": probabilities,
                  "endpoint_zero_mass_retained": True,
                  "machine_admission_or_numeric_bridge_established": False}
        journal.update(status="COMPLETE", result=result)
        return result
    except BaseException as error:
        failed(journal, error)
        raise


def cover_bounds(samples, leaves, eligible_ids, lipschitz, stop_band,
                 tolerance, target_binding, witness_scope, journal):
    """Given valid strict anchor bands and valid eligible witnesses, bound sup.

    The caller must establish those hypotheses. Admission identifiers and
    source bindings are checked for consistency, not treated as a proof of
    Torch admission or external interval truth.
    """
    begin(journal, "complete_real_interval_cover")
    try:
        target = binding(target_binding)
        need(type(witness_scope) is str and witness_scope in
             ("DECLARED_REAL_EXTENSION", "MACHINE_SUBSET"),
             "explicit witness control class")
        lipschitz, tolerance = rational(lipschitz), rational(tolerance)
        need(lipschitz >= 0 and tolerance >= 0, "nonnegative modulus and tolerance")
        need(type(samples) is tuple and 1 <= len(samples) <= MAX_SAMPLES,
             "bounded nonempty anchor table")
        anchors = {}
        journal.update(binding=target, witness_scope=witness_scope, anchors=anchors,
                       lipschitz=lipschitz, tolerance=tolerance,
                       current_anchor_index=None, anchors_completed=0)
        for anchor_index, row in enumerate(samples):
            journal["current_anchor_index"] = anchor_index
            need(type(row) is dict and len(row) == 4
                 and set(row) == {"id", "x", "band", "binding"}, "complete anchor row")
            ident = row["id"]
            need(type(ident) is str and 0 < len(ident) <= 128 and ident not in anchors,
                 "unique bounded anchor identifier")
            need(binding(row["binding"]) == target, "same target for every anchor")
            x = rational(row["x"])
            need(0 <= x <= 1 and type(row["band"]) is tuple and len(row["band"]) == 2,
                 "anchor point and exact band")
            lo, hi = (rational(v) for v in row["band"])
            need(lo <= hi, "ordered anchor band")
            anchors[ident] = {"x": x, "band": (lo, hi)}
            journal["anchors_completed"] = anchor_index + 1
        need(type(eligible_ids) is tuple and len(eligible_ids) <= MAX_SAMPLES
             and all(type(k) is str and k in anchors for k in eligible_ids)
             and len(set(eligible_ids)) == len(eligible_ids), "unique eligible anchor subset")
        if witness_scope == "DECLARED_REAL_EXTENSION":
            need(set(eligible_ids) == set(anchors), "all real anchors eligible")
        need(type(leaves) is tuple and 1 <= len(leaves) <= MAX_LEAVES,
             "bounded complete partition")
        journal.update(binding=target, witness_scope=witness_scope, anchors=anchors,
                       eligible_ids=eligible_ids, lipschitz=lipschitz,
                       stop_band=stop_band, tolerance=tolerance, leaves=[])
        boundary, leaf_ids = Q(0), set()
        for row in leaves:
            need(type(row) is dict and len(row) == 4
                 and set(row) == {"id", "left", "right", "anchor_id"}, "complete leaf row")
            ident = row["id"]
            need(type(ident) is str and 0 < len(ident) <= 128 and ident not in leaf_ids,
                 "unique bounded leaf identifier")
            left, right = rational(row["left"]), rational(row["right"])
            need(left == boundary and left < right <= 1, "sorted cover with no hole or overlap")
            need(type(row["anchor_id"]) is str and row["anchor_id"] in anchors,
                 "known leaf anchor")
            anchor = anchors[row["anchor_id"]]
            need(left <= anchor["x"] <= right, "anchor belongs to closed leaf")
            radius = work(max(anchor["x"]-left, right-anchor["x"]))
            upper = work(anchor["band"][1] + work(lipschitz*radius))
            journal["leaves"].append({"id": ident, "left": left, "right": right,
                "anchor_id": row["anchor_id"], "radius": radius, "upper": upper})
            leaf_ids.add(ident)
            boundary = right
        need(boundary == 1, "partition covers final endpoint")
        upper = max(row["upper"] for row in journal["leaves"])
        choices = []
        if stop_band is not None:
            need(type(stop_band) is tuple and len(stop_band) == 2, "direct STOP band")
            stop_lo, stop_hi = (rational(v) for v in stop_band)
            need(stop_lo <= stop_hi, "ordered STOP band")
            choices.append(("STOP", None, stop_lo))
            upper = max(upper, stop_hi)
        choices.extend(("CONTINUE", ident, anchors[ident]["band"][0])
                       for ident in eligible_ids)
        if choices:
            chosen = max(choices, key=lambda v: v[2])
            lower = chosen[2]
            need(lower <= upper, "consistent global bands")
            gap = work(upper-lower)
            for row in journal["leaves"]:
                row["resolved_at_tolerance"] = row["upper"] <= work(lower+tolerance)
            result = {"status": "CONDITIONAL_COVER_BOUNDS", "lower": lower,
                      "upper": upper, "gap": gap, "chosen_kind": chosen[0],
                      "chosen_anchor_id": chosen[1],
                      "tolerance_met": gap <= tolerance}
        else:
            for row in journal["leaves"]:
                row["resolved_at_tolerance"] = False
            result = {"status": "NO_ELIGIBLE_LOWER_WITNESS", "lower": None,
                      "upper": upper, "gap": None, "chosen_kind": None,
                      "chosen_anchor_id": None, "tolerance_met": False}
        result.update(binding=target, witness_scope=witness_scope,
                      complete_real_cover_retained=True,
                      external_bands_modulus_and_eligibility_required=True,
                      machine_domain_characterized=False,
                      machine_numeric_bridge_established=False,
                      risk_H_model_calls_performed=0,
                      leaves=journal["leaves"])
        journal.update(status="COMPLETE", result=result)
        return result
    except BaseException as error:
        failed(journal, error)
        raise
