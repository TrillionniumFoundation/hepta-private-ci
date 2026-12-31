"""Saved-prefix and same-event joins; no new model/risk/H evaluation."""
from fractions import Fraction
from training_models import tensor_identity
from frozen_actor_controls import need


def capture_prefix_identities(table):
    need(table.journal["status"] == "COMPLETE", "capture before backward consumption")
    result = {"contexts": {}, "nodes": {}}
    for kind in ("image", "speech"):
        need(len(table.nodes[kind]) == 3, "all three actual offline prefix nodes")
        result["contexts"][kind] = tensor_identity(table.streams[kind].context)
        result["nodes"][kind] = tuple({
            "reconstruction": tensor_identity(node["reconstruction"]),
            "states": tuple(tuple(tensor_identity(v) for v in pair)
                            for pair in node["states"]),
        } for node in table.nodes[kind])
    return result


def join_live_prefix(evaluation, live):
    saved = evaluation["prefix_identities"]
    joined = {}
    for kind, index in (("image", live.state.image_steps),
                        ("speech", live.state.speech_steps)):
        stream = live.streams[kind]
        context = tensor_identity(stream.context)
        output = tensor_identity(live.current_outputs[kind])
        states = tuple(tuple(tensor_identity(v) for v in pair) for pair in stream.states)
        need(context == saved["contexts"][kind], "same original encoder context bytes")
        need(output == saved["nodes"][kind][index]["reconstruction"],
             "live output equals the already generated same-modality prefix")
        need(states == saved["nodes"][kind][index]["states"],
             "live fast-state bytes equal the same saved prefix")
        joined[kind] = {"prefix": index, "context": context,
                        "reconstruction": output, "states": states}
    return joined


def _normalized_words(tensor):
    words = tuple(Fraction.from_float(float(v)) for v in tensor.detach())
    need(1 <= len(words) <= 4 and all(v > 0 for v in words),
         "positive finite saved binary64 law words")
    total = sum(words)
    return words, total, tuple(v / total for v in words)


def join_realized_event(evaluation, before_state, tick, costs, uniform_word):
    rows = [row for row in evaluation["graph"]["law_rows"]
            if row["state"] == before_state]
    need(len(rows) == 1, "one saved backup for the actual visited state")
    row = rows[0]
    masks = row["masks"]
    need(tick["mask"] in masks
         and tick["gate_completed"] == row["gate_evaluated"],
         "same executed mask and gate mode as the valued action")
    expected_costs = tuple(costs.mask_cost(mask, row["gate_evaluated"])
                           for mask in masks)
    need(expected_costs == row["mask_costs"], "same entire conditional cost vector")
    need(tick["same_event_fee"] == expected_costs[masks.index(tick["mask"])],
         "same-event charged fee")
    result = {"state": before_state, "masks": masks,
              "mask": tick["mask"], "mask_costs": expected_costs,
              "machine_risk_equals_exact_normalized_word_law": False}
    if not row["gate_evaluated"]:
        need(len(masks) == 1 and uniform_word is None,
             "fixed mask has neither gate nor draw")
        return result
    raw, raw_total, nominal = _normalized_words(row["probabilities"])
    kernel_raw, kernel_total, kernel_nominal = _normalized_words(row["backup_probabilities"])
    need(tuple(tick["normalized_binary64_law"]) == nominal,
         "live generated law agrees with the same-point saved law")
    counts, denominator = tick["sampler_counts"], tick["sampler_denominator"]
    need(type(denominator) is int and denominator == 1 << 32
         and len(counts) == len(masks)
         and all(type(n) is int and n >= 0 for n in counts)
         and sum(counts) == denominator,
         "complete exact finite sampler partition")
    sampled = tuple(Fraction(n, denominator) for n in counts)
    cumulative = 0
    selected = None
    for index, n in enumerate(counts):
        cumulative += n
        if uniform_word < cumulative:
            selected = index
            break
    need(selected is not None and masks[selected] == tick["mask"],
         "same word selects the same event in the frozen mask order")
    tv = sum(abs(p - q) for p, q in zip(nominal, sampled)) / 2
    need(tv == tick["sampler_tv"], "original saved apportionment distance")
    result.update(
        original_gate_words=raw, original_gate_word_sum=raw_total,
        normalized_gate_word_law=nominal,
        kernel_softmax_words=kernel_raw, kernel_word_sum=kernel_total,
        normalized_kernel_word_law=kernel_nominal, exact_sampler_law=sampled,
        gate_to_sampler_tv=tv,
        kernel_normalized_to_sampler_tv=sum(
            abs(p - q) for p, q in zip(kernel_nominal, sampled)) / 2,
        saved_probabilities_are_not_a_machine_risk_error_bound=True,
    )
    return result
