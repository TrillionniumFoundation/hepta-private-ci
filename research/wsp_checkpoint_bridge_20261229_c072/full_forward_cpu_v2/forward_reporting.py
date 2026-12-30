"""Nonidentifying reports from the fixed native CPU outputs; no model calls."""
from forward_support import need


def evaluate(sample, order_index, order, config, logits, act_logits, cache,
             torch, F, tensor_hash, historical, save_private, maxdiff):
    need(list(logits.shape) == [1, 7] and list(act_logits.shape) == [1, 2],
         "EXACT_PRICE_ACT_SHAPE")
    need(bool(torch.isfinite(logits).all()) and bool(torch.isfinite(act_logits).all())
         and all(bool(torch.isfinite(cache[k]).all()) for k in ("m", "h1", "h3", "act_input")),
         "FINITE_FULL_FORWARD")
    index, label = sample["measurement_index"], sample["target_class"]
    aligned = torch.empty_like(logits)
    aligned[:, order] = logits
    p_slot = torch.softmax(logits.double(), -1)
    p_aligned = torch.empty_like(p_slot)
    p_aligned[:, order] = p_slot
    slot = int(logits.argmax(-1)[0])
    semantic = order[slot]
    hot = F.one_hot(torch.tensor([label]), 7).double()
    result = {"measurement_index": index, "order_index": order_index, "configuration": config["id"],
              "native_original_full_child_path": config["id"] == "child",
              "target_semantic_class": label, "slot_to_semantic": order,
              "selected_slot": slot, "selected_semantic_class": semantic,
              "argmax_tie_count": int((logits == logits.max()).sum()),
              "correct": semantic == label,
              "raw_slot_logits": logits.tolist()[0],
              "semantic_aligned_logits": aligned.tolist()[0],
              "semantic_aligned_probabilities_float64": p_aligned.tolist()[0],
              "raw_ce_float64": float(F.cross_entropy(aligned.double(), torch.tensor([label]))),
              "raw_brier_float64": float(((p_aligned-hot)**2).sum()),
              "act_logits": act_logits.tolist()[0],
              "act_probabilities_float64": torch.softmax(act_logits.double(), -1).tolist()[0],
              "act_selected_index": int(act_logits.argmax(-1)[0]),
              "actual_native_ACT_scalars": cache["act_input"][0, -4:].tolist(),
              "m_sha256": tensor_hash(cache["m"]), "h1_sha256": tensor_hash(cache["h1"]),
              "h3_sha256": tensor_hash(cache["h3"]), "pooled_sha256": tensor_hash(cache["act_input"][:, :768]),
              "act_input_sha256": tensor_hash(cache["act_input"]),
              "logits_sha256": tensor_hash(logits), "act_logits_sha256": tensor_hash(act_logits)}
    if order_index == 0 and config["id"] in ("parent", "child"):
        which = config["id"]
        result["historical_diagnostic"] = {
            "post_LayerNorm_h1_max_abs_error": maxdiff(cache["h1"], historical(index, "scorer_1_input_after_frozen_layernorm")),
            "h3_max_abs_error": maxdiff(cache["h3"], historical(index, which+"_scorer_3_input")),
            "logit_max_abs_error": maxdiff(logits, historical(index, which+"_logits")),
            "argmax_matches": int(logits.argmax(-1)[0]) == int(historical(index, which+"_logits").argmax(-1)[0]),
            "gate_or_bit_identity_claim": False,
            "historical_GPU_token_bytes_available": False}
    prefix = "r%02d_o%d_%s_" % (index, order_index, config["id"])
    save_private(prefix+"logits", logits)
    save_private(prefix+"act_logits", act_logits)
    save_private(prefix+"act_input", cache["act_input"])
    if config["id"] in ("child", "parent"):
        save_private(prefix+"h3", cache["h3"])
    if config["id"] == "child":
        save_private(prefix+"m", cache["m"])
        save_private(prefix+"h1", cache["h1"])
    return result


def summaries(records, configurations, samples):
    aggregate = []
    for config in configurations:
        for order_index in range(2):
            rr = [r for r in records if r["configuration"] == config["id"] and r["order_index"] == order_index]
            need(len(rr) == 3, "ALL_THREE_ROWS_PER_CONFIGURATION_ORDER")
            aggregate.append({"configuration": config["id"], "order_index": order_index, "rows": 3,
                              "correct": sum(r["correct"] for r in rr),
                              "mean_raw_ce_float64": sum(r["raw_ce_float64"] for r in rr)/3,
                              "mean_raw_brier_float64": sum(r["raw_brier_float64"] for r in rr)/3,
                              "selected_slots": [r["selected_slot"] for r in rr],
                              "selected_semantic_classes": [r["selected_semantic_class"] for r in rr],
                              "ACT_choices": [r["act_selected_index"] for r in rr]})
    order_diagnostics = []
    for sample in samples:
        for config in configurations:
            pair = [next(r for r in records if r["measurement_index"] == sample["measurement_index"]
                         and r["configuration"] == config["id"] and r["order_index"] == oi) for oi in range(2)]
            order_diagnostics.append({"measurement_index": sample["measurement_index"], "configuration": config["id"],
                                      "semantic_argmax_preserved": pair[0]["selected_semantic_class"] == pair[1]["selected_semantic_class"],
                                      "positional_argmax_preserved": pair[0]["selected_slot"] == pair[1]["selected_slot"],
                                      "semantic_logit_linf": max(abs(x-y) for x, y in zip(pair[0]["semantic_aligned_logits"], pair[1]["semantic_aligned_logits"])),
                                      "pooled_bits_changed": pair[0]["pooled_sha256"] != pair[1]["pooled_sha256"],
                                      "ACT_logit_linf": max(abs(x-y) for x, y in zip(pair[0]["act_logits"], pair[1]["act_logits"]))})
    return aggregate, order_diagnostics
