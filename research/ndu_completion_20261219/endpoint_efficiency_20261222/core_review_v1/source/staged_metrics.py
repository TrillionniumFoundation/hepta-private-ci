"""Cheap actual endpoints: preserve physical law and score; defer every CE call."""
from fractions import Fraction as F
import numpy as np
from exact_law import DENOMINATOR, limbs, fraction_hex
from endpoint_law import history_law
from endpoint_metrics import validate, output_mass
from forward_ledger import need
from row_metrics import score_row, expectation

CHEAP_FLAGS = ("quality_decreases", "reward_decreases", "MAC_increases",
               "correctness_decreases", "pixel_error_increases")
CE_FLAGS = ("CE_upper_negative", "CE_lower_nonpositive")


def endpoint(arrays, registry, target, label, record, work, checkpoint):
    checkpoint()
    validate(arrays, registry, record, work)
    score_row(arrays, target, label, work)
    law = history_law(registry)
    arrays["qplus_numerators_u64"] = np.asarray([limbs(n) for n in law[1]], dtype=np.uint64)
    need(all(F.from_float(float(r)) <= F.from_float(float(g))
             for r, g in zip(arrays["reward"], arrays["quality"])),
         "actual_fee_does_not_raise_reward")
    means = {k: expectation(law[1], arrays[k])
             for k in ("quality", "reward", "correct", "pixel_error")}
    means["macs"] = expectation(law[1], arrays["leaf_macs"], True)
    record["metrics"] = dict(qplus_CE=None, CE_evaluation_status="not_evaluated",
        expected={k: fraction_hex(v) for k, v in means.items()},
        Pstar_history=[fraction_hex(v) for v in law[0]], qplus_denominator_power=208,
        quality_threshold=0, fee_binary64_hex=float(5e-6).hex(), readiness="cheap_ready")
    work["endpoint_laws"] = work.get("endpoint_laws", 0) + 1
    work["leaf_numerators"] = work.get("leaf_numerators", 0) + 320
    checkpoint()
    return dict(law=law, interval=None, means=means, readiness="cheap_ready")


def paired(old, new, before, after):
    need(before["readiness"] == after["readiness"] == "cheap_ready"
         and before["interval"] is None and after["interval"] is None,
         "only_actual_cheap_ready_pair")
    names = ["h", "text0_logits", "image0_logits", "feature_0", "feature_1"]
    for family in ("physical_p0", "physical_pt", "actor_0", "actor_1"):
        names += [family + "_probability", family + "_counts"]
        if family.startswith("actor_"):
            names.append(family + "_logits")
    names += ["leaf_" + k for k in ("token", "macs", "image_index", "route")]
    need(all(old[k].shape == new[k].shape and old[k].dtype == new[k].dtype
             and old[k].tobytes() == new[k].tobytes() for k in names)
         and old["images"][0].tobytes() == new["images"][0].tobytes(),
         "frozen_upstream_state_and_leaf_semantics")
    n, m = before["law"][1], after["law"][1]
    history_tv = F(sum(abs(a - b) for a, b in zip(n, m)), 2 * DENOMINATOR)
    outputs0, outputs1 = output_mass(old, n), output_mass(new, m)
    output_tv = F(sum(abs(outputs0.get(k, 0) - outputs1.get(k, 0))
                      for k in outputs0.keys() | outputs1.keys()), 2 * DENOMINATOR)
    delta = {k: after["means"][k] - before["means"][k] for k in before["means"]}
    flags = dict(CE_upper_negative=None, CE_lower_nonpositive=None,
        quality_decreases=delta["quality"] < 0, reward_decreases=delta["reward"] < 0,
        MAC_increases=delta["macs"] > 0, correctness_decreases=delta["correct"] < 0,
        pixel_error_increases=delta["pixel_error"] > 0)
    record = dict(paired_CE_gain=None, CE_evaluation_status="not_evaluated",
        expected_deltas={k: fraction_hex(v) for k, v in delta.items()},
        history_qplus_TV=fraction_hex(history_tv), output_bytes_qplus_TV=fraction_hex(output_tv),
        output_key="token,image_f64_le_bytes,path_spent",
        output_TV_is_not_a_pixel_metric_or_acceptance_threshold=True,
        changed_image_slots=int((old["images"].view(np.uint64)
                                 != new["images"].view(np.uint64)).any(axis=1).sum()),
        negative_or_unresolved=flags)
    return dict(record=record, gain=None, delta=delta,
                before=before["means"], after=after["means"])
