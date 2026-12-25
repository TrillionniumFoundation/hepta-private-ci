"""Standard-library checks of the saved finite payloads, not a second sampler."""
import math
import sys

from common import require

TOL = 1e-12


def filtered_probabilities(logits, temperature, top_p, top_k):
    values = [x / temperature for x in logits] if temperature > 0 else list(logits)
    if top_p is not None and top_p < 1:
        order = sorted(range(len(values)), key=lambda i: values[i], reverse=True)
        masses = [math.exp(values[i] - max(values)) for i in order]
        total, cumulative, keep = sum(masses), 0.0, []
        for i, mass in zip(order, masses):
            keep.append(i)
            cumulative += mass / total
            if cumulative > top_p:
                break
        values = [x if i in keep else -sys.float_info.max for i, x in enumerate(values)]
    if top_k is not None:
        threshold = sorted(values, reverse=True)[min(top_k, len(values)) - 1]
        values = [x if x >= threshold else -sys.float_info.max for x in values]
    masses = [math.exp(x - max(values)) for x in values]
    total = sum(masses)
    return [x / total for x in masses]


def check_helpers(record):
    starts = [e for e in record["events"] if e["event"] == "helper_start" and e["name"] == "sample_tokens"]
    returns = [e for e in record["events"] if e["event"] == "helper_return" and e["name"] == "sample_tokens"]
    require(len(starts) == len(returns) == record["helper_counts"]["sample_tokens"], "Every sample call returned")
    maximum_error, rows = 0.0, 0
    for start, end in zip(starts, returns):
        options = start["keyword"]
        temp = start["positional"][0] if start["positional"] else options.get("temperature", 0.0)
        logits = start["logits"]["values"]
        confidence, tokens = end["result"]
        require(start["logits"]["dtype"] == "torch.float64" and start["logits"]["device"] == "cpu",
                "Declared actual logits dtype and device")
        require(len(logits) == len(confidence["values"]) == len(tokens["values"]), "Complete per-position output")
        for vector, actual_c, actual_token in zip(logits, confidence["values"], tokens["values"]):
            probs = filtered_probabilities(vector, temp, options.get("top_p"), options.get("top_k"))
            token = max(range(len(probs)), key=lambda i: probs[i])
            expected = sum(p * math.log(p + 1e-10) for p in probs) if options.get("neg_entropy") else probs[token]
            error = abs(actual_c - expected)
            require(actual_token == token and error <= TOL and math.isfinite(actual_c), "Actual original helper payload")
            maximum_error, rows = max(maximum_error, error), rows + 1
    expected_filters = 1 if record["case"]["case_id"] == 8 else 0
    require(record["helper_counts"]["top_p_logits"] == record["helper_counts"]["top_k_logits"]
            == expected_filters, "Only declared original filter calls")
    return dict(sample_token_calls=len(starts), sampled_position_rows=rows, max_confidence_abs_error=maximum_error)


def check_case(record, provenance):
    case, events = record["case"], record["events"]
    cid = case["case_id"]
    forwards = [e for e in events if e["event"] == "forward"]
    hooks = [e for e in events if e["event"] == "tokens_hook"]
    after = [e for e in hooks if e["step"] is not None]
    require(record["spy_forwards"] == len(forwards) == case["expected_forwards"], "Actual per-case forward count")
    require(record["categorical_sample_restored"], "Fault injection cannot escape its exact call")
    require(events[-1]["event"] == "hooks_restored", "Original helpers and iterator restored")
    if cid == 6:
        error = record["error"]
        source = provenance["functions"]["_sample"]
        locations = [source["first_line"] + i for i, line in enumerate(source["source_segment"].splitlines())
                     if "confidence = confidence + torch.where(block_mask_1" in line]
        require(len(locations) == 1 and error is not None and error["type"] == "RuntimeError",
                "Predeclared original batch broadcast failure")
        require(any(f["filename"] == record["source_filename"] and f["lineno"] == locations[0]
                    and f["name"] == "_sample" for f in error["frames"]), "Failure is at the exact original statement")
        require(record["output"] is None and record["history"] is None and len(after) == 0,
                "No invented return for original failed batch call")
    else:
        require(record["error"] is None, "No other case is permitted to fail")
    helper = check_helpers(record)
    require(record["initial_rng"] != record["final_rng"] if cid == 3 else
            record["initial_rng"] == record["final_rng"], "Declared origin draw or no random draw")
    for event in forwards:
        canvas, logits = event["canvas"], event["logits"]
        require(canvas["shape"] == [case["batch"], 1 + case["new_tokens"]]
                and logits["shape"] == [case["batch"], 1 + case["new_tokens"], 3], "Tiny actual dimensions")
        require(all(row == case["logits"] for batch in logits["values"] for row in batch), "Fixed logits unchanged")
        require(event["trainable_parameters"] == 0 and not event["real_model_forward"], "Spy scope")
    escapes = []
    if cid == 8:
        require(not hooks and not forwards and record["fault_injection"] and record["injected_failures"] == 1,
                "One explicit direct-helper fault, zero Spy calls")
        require(record["output"]["tokens"]["values"] == [1, 0], "Original exception fallback argmax")
        require(len([e for e in events if e["event"] == "fault_injected"]) == 1, "Injected exception evidence")
    else:
        require(not record["fault_injection"] and record["injected_failures"] == 0, "No unrequested faults")
        require(len(hooks) >= 1 and hooks[0]["step"] is None
                and hooks[0]["canvas"]["values"] == [[0] + [2] * case["new_tokens"]] * case["batch"],
                "Actual padded initial canvas")
        for event in after:
            before, canvas = event["before"]["values"], event["canvas"]["values"]
            changed = [[b, i] for b in range(len(canvas)) for i in range(len(canvas[b])) if canvas[b][i] != before[b][i]]
            require(changed == event["changed_positions"] and all(before[b][i] == 2 and canvas[b][i] == 1
                    for b, i in changed), "Only actually masked positions become the fixed selected token")
            require(all(row[0] == 0 for row in canvas), "Prompt is never rewritten")
            lo, hi = event["block_interval"]
            require(event["before_block_masks"] == sum(x == 2 for row in before for x in row[lo:hi]), "Actual current block occupancy")
            outside = [[b, i] for b, i in changed if not lo <= i < hi]
            if event["before_block_masks"] == 0 and changed:
                require(changed == outside, "Empty current block can only select outside it")
                escapes.append(dict(block=event["block"], iteration=event["iteration"], changed=changed))
            elif cid != 3:
                require(not outside, "A nonempty finite-confidence block wins over its masked-out positions")
        if cid != 6:
            require(record["history"] == [e["canvas"] for e in after], "Returned original history equals recorded steps")
            expected = [[0, 2, 2]] if cid in (5, 9) else [[0, 1, 151684, 1, 1, 1]] if cid == 7 else [[0, 1, 1]]
            require(record["output"]["values"] == expected, "Predeclared final payload, including incomplete results")
            require(len(after) == case["expected_forwards"], "Each successful original step has one posthook")
        if cid == 3:
            require(after[0]["changed_positions"] == [[0, 1], [0, 2]], "Origin fills globally in its first block")
        if cid == 7:
            require(escapes and all(len(e["changed_positions"]) == 1 for e in after), "At least one empty-block escape; tie position unspecified")
            require(all(e["canvas"]["values"][0][2] == 151684 for e in forwards + after), "Explicit BOA payload persists")
        if cid == 9:
            require(not forwards and not after and record["history"] == [], "Zero steps is genuinely zero forward")
    return dict(case_id=cid, passed=True, expected_negative_case=cid in (5, 6, 7, 8, 9),
        spy_forwards=len(forwards), original_broadcast_error=cid == 6,
        empty_block_escapes=escapes, rng_changed=record["initial_rng"] != record["final_rng"], **helper)
