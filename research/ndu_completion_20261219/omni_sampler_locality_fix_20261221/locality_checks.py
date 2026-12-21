"""Check saved finite observations with stdlib, without another sampler."""
import math

from locality_common import require

TOL = 1e-12


def values(item, shape, dtype):
    require(item["shape"] == shape and item["dtype"] == "torch." + dtype
            and item["device"] == "cpu", "Observed tensor shape/dtype/device")
    return item["values"]


def check_helpers(record):
    starts = [e for e in record["events"] if e["event"] == "helper_start"]
    ends = [e for e in record["events"] if e["event"] == "helper_return"]
    require(record["helper_counts"] == dict(top_p_logits=0, top_k_logits=0,
            sample_tokens=record["spy_forwards"]), "Exactly one original helper per actual forward")
    require(len(starts) == len(ends) == record["spy_forwards"], "Every helper returned")
    maximum, proposals = 0.0, 0
    for start, end in zip(starts, ends):
        require(start["name"] == end["name"] == "sample_tokens", "Only declared helper")
        count = start["logits"]["shape"][0]
        logits = values(start["logits"], [count, 3], "float64")
        confidence = values(end["result"][0], [count], "float64")
        tokens = values(end["result"][1], [count], "int64")
        for vector, actual, token in zip(logits, confidence, tokens):
            require(vector == record["case"]["logits"], "Fixed proposal logits")
            masses = [math.exp(x - max(vector)) for x in vector]
            probabilities = [x / sum(masses) for x in masses]
            expected_token = max(range(3), key=lambda k: probabilities[k])
            expected = (sum(p * math.log(p + 1e-10) for p in probabilities)
                        if start["keyword"].get("neg_entropy") else probabilities[expected_token])
            error = abs(actual - expected)
            require(token == expected_token and math.isfinite(actual) and error <= TOL,
                    "Saved original token/confidence agrees with independent scalar formula")
            maximum, proposals = max(maximum, error), proposals + 1
    return dict(proposal_rows=proposals, max_confidence_abs_error=maximum)


def check_menus(record, forwards, after):
    case, batch, length = record["case"], record["case"]["batch"], 1 + record["case"]["new_tokens"]
    if case["algorithm"] == "origin":
        require(not record["menus"] and not record["position_draws"], "Origin menu is deliberately unchanged")
        return dict(selected_proposals=2, discarded_proposals=0, position_draws=0)
    require(len(record["menus"]) == len(forwards), "Every confidence step has one precommit observation")
    helpers = [e for e in record["events"] if e["event"] == "helper_return" and e["name"] == "sample_tokens"]
    selected_count, proposal_count, expected_draws = 0, 0, []
    for menu, forward, hook, helper in zip(record["menus"], forwards, after, helpers):
        require((menu["block"], menu["iteration"]) == (forward["block"], forward["iteration"])
                == (hook["block"], hook["iteration"]), "Same observed control state")
        before = values(forward["canvas"], [batch, length], "int64")
        positions = [[b, i] for b in range(batch) for i in range(length) if before[b][i] == 2]
        require(values(menu["positions"], [len(positions), 2], "int64") == positions, "Complete row-major masked positions")
        require(values(menu["masks"], [batch, length], "bool") == [[x == 2 for x in row] for row in before], "Actual masks")
        proposals = values(menu["proposals"], [len(positions)], "int64")
        confidence = values(menu["confidence"], [len(positions)], "float64")
        require([menu["confidence"], menu["proposals"]] == helper["result"], "Precommit observations are the unchanged helper outputs")
        require(all(math.isfinite(x) for x in confidence), "Finite fixture confidence")
        lo, hi = 1 + menu["block"] * case["block_size"], min(length, 1 + (menu["block"] + 1) * case["block_size"])
        require(hook["block_interval"] == [lo, hi], "Physical block")
        total_steps = case["steps"] if case["step_ratio"] is None else int(case["new_tokens"] * case["step_ratio"])
        steps = ((hi - lo) * total_steps) // case["new_tokens"]
        require(menu["steps"] == steps and steps in (1, 2) and 0 <= menu["iteration"] < steps,
                "Finite fixture schedule; no extrapolation to arbitrary floating schedules")
        require(0 < float.fromhex(menu["time_s"]) <= float.fromhex(menu["time_t"]) <= 1,
                "Recorded finite schedule endpoints")
        chosen, transfer_row = [], 0
        for b in range(batch):
            eligible = [k for k, (row, i) in enumerate(positions) if row == b and lo <= i < hi]
            if not eligible:
                continue
            # In these declared M<=2, steps<=2 fixtures, the first nonfinal quota is exactly one.
            require(len(eligible) <= 2, "Declared small per-row menu")
            k = len(eligible) if menu["iteration"] == steps - 1 else 1
            actual = values(menu["transfers"][transfer_row], [k], "int64")
            require(len(set(actual)) == k and all(x in eligible for x in actual), "Per-row legal unique quota")
            if case["alg_temp"] is not None:
                expected_draws.append((menu["block"], menu["iteration"], eligible, actual))
            chosen.extend(actual)
            transfer_row += 1
        require(transfer_row == len(menu["transfers"]) and chosen and len(chosen) == len(set(chosen)),
                "Empty rows do not transfer and empty blocks do not forward")
        expected = [list(row) for row in before]
        for index in chosen:
            b, i = positions[index]
            expected[b][i] = proposals[index]
        require(hook["canvas"]["values"] == expected, "Only the observed selected proposals are committed")
        proposal_count, selected_count = proposal_count + len(positions), selected_count + len(chosen)
    require(len(record["position_draws"]) == len(expected_draws), "Every actual position draw is retained")
    for draw, (block, iteration, eligible, actual) in zip(record["position_draws"], expected_draws):
        require((draw["block"], draw["iteration"]) == (block, iteration) and draw["num_samples"] == len(actual), "Draw belongs to menu")
        probabilities = values(draw["probabilities"], [len(eligible)], "float64")
        indices = values(draw["indices"], [len(actual)], "int64")
        require(all(abs(p - 1 / len(eligible)) <= TOL for p in probabilities), "Equal fixture confidence gives uniform legal weights")
        require(len(set(indices)) == len(indices) and all(0 <= i < len(eligible) for i in indices)
                and [eligible[i] for i in indices] == actual, "Saved random draw maps exactly to transfers")
    return dict(selected_proposals=selected_count, discarded_proposals=proposal_count - selected_count,
                position_draws=len(expected_draws))


def check_case(record, old=None):
    case, events = record["case"], record["events"]
    require(record["error"] is None and not record["cleanup_errors"], "No unexpected case or cleanup failure")
    require(record["trace_restored"] and record["multinomial_restored"] and record["categorical_sample_restored"], "All borrowed observation hooks restored")
    require(events[-1]["event"] == "hooks_restored" and not record["fault_injection"]
            and record["injected_failures"] == 0 and not record["real_model_forward"], "No injected or real-model execution")
    forwards = [e for e in events if e["event"] == "forward"]
    hooks = [e for e in events if e["event"] == "tokens_hook"]
    after = [e for e in hooks if e["step"] is not None]
    require(len(forwards) == len(after) == record["spy_forwards"] == case["expected_forwards"], "Actual fixed forward budget")
    initial = [[0] + [2] * case["new_tokens"] for _ in range(case["batch"])]
    for b, i, token in case["prefill"]:
        initial[b][i] = token
    require(hooks[0]["step"] is None and hooks[0]["canvas"]["values"] == initial and len(hooks) == 1 + len(after), "Only declared initialization changes")
    for forward, hook in zip(forwards, after):
        b, length = case["batch"], 1 + case["new_tokens"]
        before = values(forward["canvas"], [b, length], "int64")
        canvas = values(hook["canvas"], [b, length], "int64")
        logits = values(forward["logits"], [b, length, 3], "float64")
        require(values(forward["inputs_embeds"], [b, length, 1], "float64") ==
                [[[float(token)] for token in row] for row in before], "No-lookup embeddings encode actual canvas")
        require(all(row == case["logits"] for batch in logits for row in batch), "Fixed forward logits")
        require(forward["trainable_parameters"] == 0 and not forward["real_model_forward"], "Tiny Spy scope")
        require(hook["before"] == forward["canvas"] and all(row[0] == 0 for row in canvas), "Actual payload and prompt")
        changes = [[j, i] for j in range(b) for i in range(length) if before[j][i] != canvas[j][i]]
        require(changes == hook["changed_positions"] and all(before[j][i] == 2 for j, i in changes), "Only masked entries change")
        lo, hi = hook["block_interval"]
        require(hook["before_block_masks"] == sum(x == 2 for row in before for x in row[lo:hi]), "Actual occupancy")
    require(record["history"] == [e["canvas"] for e in after], "Complete returned history")
    final = [[0] + [1] * case["new_tokens"] for _ in range(case["batch"])]
    if case["expected_status"] == "INCOMPLETE":
        final = initial
    if case["add_boa"]:
        final[0][2] = 151684
    require(record["output"]["values"] == final and record["last_canvas"] == record["output"], "Predeclared complete/incomplete output")
    require(record["completion"]["status"] == case["expected_status"] and record["require_complete_returned"]
            == (case["expected_status"] == "COMPLETE"), "Upper-layer completion contract")
    require(record["completion"]["remaining_masks_per_row"] == [sum(x == 2 for x in row[1:]) for row in final]
            and record["completion"]["additional_generation_calls"] == 0, "Completion inspection does not generate")
    expected_error = None if case["expected_status"] == "COMPLETE" else "IncompleteCanvasError"
    require(record["require_complete_error"] == expected_error, "Exactly the declared incomplete refusal")
    if case["algorithm"] != "origin" and case["alg_temp"] is None:
        require(record["initial_rng"] == record["final_rng"], "No unrequested random draws")
    if case["algorithm"] != "origin":
        blocks = [e for e in events if e["event"] == "block_iterator"]
        require([e["block"] for e in blocks] == list(range((case["new_tokens"] + case["block_size"] - 1) // case["block_size"])), "Entire physical generation span is considered")
    common = []
    require((old is not None) == ("old_saved_case" in case), "Every declared saved baseline is present")
    if old is not None:
        for name in sorted(set(old) - {"schema", "source_filename", "case"}):
            require(name in record and old[name] == record[name], "Unchanged saved original common field: " + name)
            common.append(name)
        for name in sorted(set(old["case"]) - {"expectation"}):
            require(old["case"][name] == case[name], "Unchanged original case option: " + name)
    helper, menus = check_helpers(record), check_menus(record, forwards, after)
    require(menus["selected_proposals"] + menus["discarded_proposals"] == helper["proposal_rows"], "All generated proposals accounted")
    return dict(case_id=case["case_id"], passed=True, spy_forwards=len(forwards), status=case["expected_status"],
        old_common_fields_compared=common, rng_changed=record["initial_rng"] != record["final_rng"], **helper, **menus)
