"""Direct actual endpoint quality and CE; no transported old V3 lower bound."""
from fractions import Fraction as F
import math
import numpy as np
from forward_ledger import need
from exact_law import DENOMINATOR, Q, limbs, fraction_hex
from endpoint_law import SHAPES, history_law
from row_metrics import score_row, expectation, interval_score
from row_evidence import validate_tables


def validate(arrays, registry, record, work):
    need(set(registry) == set(SHAPES), "complete_endpoint_registry")
    for name, shape in SHAPES.items():
        pv, cv = arrays[name + "_probability"], arrays[name + "_counts"]
        need(pv.dtype == np.float64 and cv.dtype == np.int64
             and pv.shape == cv.shape == shape and np.isfinite(pv).all()
             and ((pv >= 0) & (pv <= 1)).all() and ((cv >= 0) & (cv <= Q)).all(),
             "typed_endpoint_node")
        nodes = registry[name]
        need(len(nodes) == math.prod(shape[:-1]), "actual_node_family_count")
        for values, counts, node in zip(pv.reshape(-1, shape[-1]), cv.reshape(-1, shape[-1]), nodes):
            raw = tuple(F.from_float(float(v)) for v in values)
            mass = sum(raw, F(0))
            need(mass > 0 and tuple(p / mass for p in raw) == node.p
                 and tuple(int(n) for n in counts) == node.counts, "actual_array_reference_binding")
            work["array_node_bindings"] = work.get("array_node_bindings", 0) + 1
    for family, slot in (("actor_1", 1), ("actor_2", 2)):
        need((arrays[family + "_counts"][..., slot] == 0).all()
             and (arrays[family + "_probability"][..., slot] == 0).all(), "used_action_zero")
    for key in ("token", "macs", "image_index", "route"):
        v = arrays["leaf_" + key]
        need(v.dtype == np.int64 and v.shape == (320,) and (v >= 0).all(), "typed_leaf_semantics")
    need((arrays["leaf_image_index"] < 111).all() and arrays["images"].shape == (111, 64)
         and arrays["images"].dtype == np.float64 and np.isfinite(arrays["images"]).all()
         and ((arrays["images"] >= 0) & (arrays["images"] <= 1)).all(), "complete_actual_images")
    count = validate_tables(record["nodes"])
    need(count == 141 and record["complete"], "all_endpoint_tables")
    work["table_consistency_checks"] = work.get("table_consistency_checks", 0) + count


def endpoint(arrays, registry, target, label, record, cache, work, checkpoint):
    checkpoint()
    validate(arrays, registry, record, work)
    score_row(arrays, target, label, work)
    law = history_law(registry)
    arrays["qplus_numerators_u64"] = np.asarray([limbs(n) for n in law[1]], dtype=np.uint64)
    values = tuple(F.from_float(float(r)) for r in arrays["reward"])
    need(all(r <= F.from_float(float(g)) for r, g in zip(values, arrays["quality"])),
         "actual_fee_does_not_raise_reward")
    interval = interval_score(law[1], values, cache, work)
    means = {k: expectation(law[1], arrays[k]) for k in ("quality", "reward", "correct", "pixel_error")}
    means["macs"] = expectation(law[1], arrays["leaf_macs"], True)
    record["metrics"] = dict(qplus_CE=interval.record(),
        expected={k: fraction_hex(v) for k, v in means.items()},
        Pstar_history=[fraction_hex(v) for v in law[0]], qplus_denominator_power=208,
        quality_threshold=0, fee_binary64_hex=float(5e-6).hex())
    work["endpoint_laws"] = work.get("endpoint_laws", 0) + 1
    work["leaf_numerators"] = work.get("leaf_numerators", 0) + 320
    checkpoint()
    return dict(law=law, interval=interval, means=means)


def output_mass(arrays, numerators):
    result = {}
    for i, n in enumerate(numerators):
        image = arrays["images"][int(arrays["leaf_image_index"][i])]
        key = (int(arrays["leaf_token"][i]), image.astype("<f8", copy=False).tobytes(),
               int(arrays["leaf_macs"][i]))
        result[key] = result.get(key, 0) + n
    need(sum(result.values()) == DENOMINATOR, "output_mass_total")
    return result


def paired(old, new, before, after):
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
    p, n = before["law"]
    q, m = after["law"]
    history_tv = F(sum(abs(a - b) for a, b in zip(n, m)), 2 * DENOMINATOR)
    outputs0, outputs1 = output_mass(old, n), output_mass(new, m)
    output_tv = F(sum(abs(outputs0.get(k, 0) - outputs1.get(k, 0))
                      for k in outputs0.keys() | outputs1.keys()), 2 * DENOMINATOR)
    gain = after["interval"] - before["interval"]
    delta = {k: after["means"][k] - before["means"][k] for k in before["means"]}
    record = dict(paired_CE_gain=gain.record(),
        expected_deltas={k: fraction_hex(v) for k, v in delta.items()},
        history_qplus_TV=fraction_hex(history_tv), output_bytes_qplus_TV=fraction_hex(output_tv),
        output_key="token,image_f64_le_bytes,path_spent",
        output_TV_is_not_a_pixel_metric_or_acceptance_threshold=True,
        changed_image_slots=int((old["images"].view(np.uint64) != new["images"].view(np.uint64)).any(axis=1).sum()),
        negative_or_unresolved=dict(CE_upper_negative=gain.hi < 0, CE_lower_nonpositive=gain.lo <= 0,
            quality_decreases=delta["quality"] < 0, reward_decreases=delta["reward"] < 0,
            MAC_increases=delta["macs"] > 0, correctness_decreases=delta["correct"] < 0,
            pixel_error_increases=delta["pixel_error"] > 0))
    return dict(record=record, gain=gain, delta=delta, before=before["means"], after=after["means"])
