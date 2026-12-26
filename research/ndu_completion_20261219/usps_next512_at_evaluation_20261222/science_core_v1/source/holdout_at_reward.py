"""Three actual laws; one certified exponent per union-positive leaf.

An old-zero leaf is anchored in keep_at, never invented in the old law.
No model, host exp/log, file or random call occurs here.
"""
from canonical_reward_math import (PROFILE, D, FEE_NUMERATOR, FEE_DENOMINATOR,
    COMMON_MAC, ROUTE_MAC, NETWORK_CAPS, EXP_COUNTS, Account, need, new_work,
    target_record, pixel_numerator, ratio_record, interval_record, ceil_div)
from canonical_reward_fold import admitted, leaf_spec, mass, observed_call
from canonical_reward_compare import moment
from at_profile_control import MODES, PROFILES, REMOVED, ADMISSION_SLOTS, DECISION_SLOTS
from holdout_at_nodes import check_three_nodes

ARMS = ("old_mean", "keep_at", "omit_at")
GRID = 1 << 160


def new_record():
    return dict(schema="hepta.usps-next512.at-reward-work.v1", complete=False,
        first_error=None, phase=None, admission=[new_work() for _ in ARMS],
        anchors_work=new_work(), folds=[new_work() for _ in ARMS],
        joins=None, anchors=[], scores=[], factor_products_reserved=0,
        factor_products_returned=0, positive_union=0, old_zero_anchors=0,
        new_model_calls=0, new_log_calls=0, physical_cost=None)


def new_factor():
    return dict(schema="hepta.usps-next512.omit-factor.v1", complete=False,
        first_error=None, work=new_work(), argument_numerator_hex=hex(-1440 * FEE_NUMERATOR),
        argument_denominator_hex=hex(FEE_DENOMINATOR), exponential160=None)


def make_factor(record, deadline):
    need(type(record) is dict and record == new_factor(), "fresh_common_factor")
    try:
        account = Account(record["work"], deadline)
        value = account.exponential(-1440 * FEE_NUMERATOR, FEE_DENOMINATOR)
        need(0 < value.lo <= value.hi < GRID, "negative_omit_cost_shift")
        record["exponential160"] = interval_record(value.lo, value.hi)
        record["work"]["completed"], record["complete"] = True, True
        return record
    except BaseException as error:
        record["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        record["work"]["first_error"] = dict(record["first_error"])
        raise


def factor_bounds(record):
    need(type(record) is dict and record["schema"] == "hepta.usps-next512.omit-factor.v1"
         and record["complete"] is True and record["first_error"] is None
         and record["argument_numerator_hex"] == hex(-1440 * FEE_NUMERATOR)
         and record["argument_denominator_hex"] == hex(FEE_DENOMINATOR), "fixed_common_factor")
    work = record["work"]
    need(work["completed"] is True and work["first_error"] is None
         and work["attempted"] == work["returned"]
         and work["reward_moment_exp_started"] == work["reward_moment_exp_returned"] == 1
         and work["interval_observed"] == EXP_COUNTS, "one_authenticated_factor_exp")
    lo, hi = moment(record["exponential160"])
    need(0 < lo <= hi < GRID, "fixed_factor_unit_interval")
    return lo, hi


def path_counts(call, index, k, arm):
    route, _, _, _, choices = leaf_spec(k)
    if arm == "old_mean":
        need(call.get("at_control") is None, "old_mean_no_fixed_control")
        return observed_call(call, index, k, route, choices, "mean600")
    need(arm in MODES and type(call) is dict and call["index"] == index
         and call["completed"] is True and call["leaf_index"] == k and call["route"] == route
         and call["internal_tickets_consumed"] == len(choices)
         and call["first_error"] is None and call["rejected_operation"] is None,
         "candidate_actual_positive_leaf")
    values, control, root = call["returned"], call["at_control"], call["root"]
    cut = arm == "omit_at" and route in ("T", "TI")
    need(type(values) is dict and set(values) == set(NETWORK_CAPS)
         and call["attempted"] == values
         and all(type(v) is int and 0 <= v <= NETWORK_CAPS[n] for n, v in values.items())
         and values["linear_mac"] == ROUTE_MAC[route] - 288 * int(cut)
         and values["q52_calls"] == len(choices) - int(cut), "candidate_actual_route_cost")
    need(type(root) is dict and root["selected"] == 1 and root["ticket"] == 0
         and tuple(root["counts"]) == (0, 1 << 32, 0), "candidate_same_complete_mean_model")
    need(type(control) is dict and control["requested_mode"] == arm
         and control["profile"] == PROFILES[arm] and control["admitted"] is True
         and control["completed"] is True and control["reached"] == (route in ("T", "TI"))
         and control["admission_slots"] == ADMISSION_SLOTS
         and control["decision_slots"] == (DECISION_SLOTS if route in ("T", "TI") else 0)
         and control["selector_physical_cost"] is None and control["external_ticket_cost"] is None
         and control["original_costs_buffer_unchanged"] is True
         and control["old_q52_receipt_reused"] is False, "candidate_fixed_control_receipt")
    return values


def admit_arm(group, arm, account):
    law, work, nodes, calls = account.block("admit_actual_law",
        dict(record_units=20000, integer_expression_units_reserved=131072), lambda: admitted(group))
    mode = None if arm == "old_mean" else arm
    need(group["policy"] == "mean600" and group["arm"] == arm
         and work["at_mode"] == law["at_mode"] == mode
         and law["generation_profile"] == (None if mode is None else PROFILES[mode]),
         "explicit_actual_generation_profile")
    result, used, total = [], set(), 0
    actual = {k: 0 for k in NETWORK_CAPS}
    for k, leaf in enumerate(law["leaves"]):
        def one():
            route, token, initial, refined, choices = leaf_spec(k)
            need(leaf["leaf_index"] == k
                 and (leaf["route"], leaf["token"], leaf["initial_token"], leaf["refined_token"])
                     == (route, token, initial, refined) and tuple(leaf["choices"]) == choices,
                 "actual_fixed_leaf_layout")
            n = mass(choices, nodes)
            need(leaf["numerator_hex"] == hex(n), "actual_leaf_count_join")
            if not n:
                need(leaf["output_evaluated"] is False and leaf["image_hex"] is None
                     and leaf["call_index"] is None, "zero_support_not_executed")
                return n, None
            index = leaf["call_index"]
            need(leaf["output_evaluated"] is True and type(index) is int
                 and 0 <= index < len(calls) and index not in used, "unique_positive_leaf_call")
            values = path_counts(calls[index], index, k, arm)
            used.add(index)
            return n, values
        n, values = account.block("admit_leaf/" + str(k),
            dict(record_units=32, integer_expression_units_reserved=512), one)
        total += n
        if values is not None:
            for key, value in values.items():
                actual[key] += value
        result.append((n, values))
    need(total == D and used == set(range(len(calls))) and actual == work["network_returned"]
         and work["calls_started"] == work["calls_returned"] == work["positive_mass_leaves"] == len(calls)
         and work["zero_mass_leaves"] == 320 - len(calls)
         and len(calls) <= (320 if mode is None else 270), "actual_law_complete")
    return result


def anchor_choice(k, groups, rows):
    masses = tuple(r[k][0] for r in rows)
    need(masses[1] == masses[2], "keep_omit_same_mass")
    candidates = [j for j, n in enumerate(masses) if n > 0]
    if not candidates:
        return None
    chosen = 0 if masses[0] else 1
    images = [tuple(groups[j]["law"]["leaves"][k]["image_hex"]) for j in candidates]
    need(all(words == images[0] for words in images), "strict_actual_leaf_output_word_equality")
    route, token, _, _, _ = leaf_spec(k)
    if masses[0] and masses[1]:
        before, keep = rows[0][k][1], rows[1][k][1]
        for name in NETWORK_CAPS:
            extra = (ADMISSION_SLOTS + (DECISION_SLOTS if route in ("T", "TI") else 0)
                     if name == "predicates" else 3 if name == "copy" and route in ("T", "TI") else 0)
            need(keep[name] == before[name] + extra, "actual_old_keep_operation_delta:" + name)
    if masses[1]:
        keep, omit = rows[1][k][1], rows[2][k][1]
        for name in NETWORK_CAPS:
            cut = REMOVED.get(name, 0) if route in ("T", "TI") else 0
            need(omit[name] == keep[name] - cut, "actual_keep_omit_operation_delta:" + name)
    return dict(leaf_index=k, token=token, anchor_arm=ARMS[chosen],
                anchor_call_index=groups[chosen]["law"]["leaves"][k]["call_index"],
                image_hex=images[0], anchor_linear_mac=ROUTE_MAC[route],
                anchor_executed=True, old_positive=(masses[0] > 0), positive_arms=[ARMS[j] for j in candidates])


def evaluate(groups, target_hex, label, bindings, factor, *, record, deadline):
    accounts = []
    try:
        need(type(record) is dict and record == new_record() and len(groups) == len(bindings) == 3,
             "fresh_three_actual_rewards")
        flo, fhi = factor_bounds(factor)
        record["phase"] = "admission_and_all_word_joins"
        admission = [Account(w, deadline) for w in record["admission"]]
        accounts.extend(admission)
        rows = [admit_arm(group, arm, account) for group, arm, account in zip(groups, ARMS, admission)]
        record["joins"] = admission[0].block("three_complete_prefix_word_join",
            dict(record_units=8192, integer_expression_units_reserved=131072),
            lambda: check_three_nodes(groups))
        for k in range(320):
            anchor = admission[0].block("three_leaf_word_and_work_join/" + str(k),
                dict(record_units=16, integer_expression_units_reserved=2048),
                lambda j=k: anchor_choice(j, groups, rows))
            record["anchors"].append(anchor)
        need(all(groups[j]["index"] == groups[0]["index"] and groups[j]["identity"] == groups[0]["identity"]
                 for j in (1, 2)), "same_three_actual_context")
        keys = set(bindings[0]) - {"law_sha256"}
        need(all(set(b) == set(bindings[0]) and all(b[k] == bindings[0][k] for k in keys)
                 for b in bindings), "same_three_reward_inputs")
        record["phase"] = "one_exponent_per_union_leaf"
        anchor_account = Account(record["anchors_work"], deadline)
        accounts.append(anchor_account)
        clean, weights, pixel_den = anchor_account.block("bind_one_actual_target",
            dict(word_decodes=64, input_hash_bytes=520, integer_expression_units_reserved=4096),
            lambda: target_record(target_hex, label, bindings[0], groups[0], anchor_account))
        argument_den = anchor_account.integer(FEE_DENOMINATOR * pixel_den)
        for k, anchor in enumerate(record["anchors"]):
            if anchor is None:
                continue
            def score():
                p = pixel_numerator(anchor["image_hex"], clean, weights, pixel_den, anchor_account)
                q = pixel_den - p if anchor["token"] == label else 0
                argument = anchor_account.integer(-5 * (FEE_DENOMINATOR * q
                    - FEE_NUMERATOR * anchor["anchor_linear_mac"] * pixel_den))
                return p, q, argument
            p, q, argument = anchor_account.block("anchor_exact_reward/" + str(k),
                dict(word_decodes=64, pixel_terms=64, integer_expression_units_reserved=8192), score)
            value = anchor_account.exponential(argument, argument_den)
            anchor.update(pixel_numerator_hex=hex(p), quality_numerator_hex=hex(q),
                argument_numerator_hex=hex(argument), exponential160=interval_record(value.lo, value.hi))
            record["positive_union"] += 1
            record["old_zero_anchors"] += int(not anchor["old_positive"])
            anchor_account.work["positive_leaves"] += 1
        n = record["positive_union"]
        need(1 <= n <= 320 and anchor_account.work["reward_moment_exp_started"]
             == anchor_account.work["reward_moment_exp_returned"] == n
             and anchor_account.work["interval_observed"] == {k: v * n for k, v in EXP_COUNTS.items()},
             "one_union_exponent_graph")
        record["phase"] = "three_weighted_folds"
        for j, arm in enumerate(ARMS):
            account = Account(record["folds"][j], deadline)
            accounts.append(account)
            def fold():
                sums, weighted = [0] * 6, {k: 0 for k in NETWORK_CAPS}
                positive, path_max = 0, 0
                for k, (n, operations) in enumerate(rows[j]):
                    if not n:
                        continue
                    anchor = record["anchors"][k]
                    p, q = int(anchor["pixel_numerator_hex"], 16), int(anchor["quality_numerator_hex"], 16)
                    cost, cut = operations["linear_mac"], arm == "omit_at" and leaf_spec(k)[0] in ("T", "TI")
                    need(cost == anchor["anchor_linear_mac"] - 288 * int(cut),
                         "fold_actual_cost_and_shared_output")
                    lo, hi = moment(anchor["exponential160"])
                    if cut:
                        need(record["factor_products_reserved"] < 150, "one_context_omit_product_cap")
                        record["factor_products_reserved"] += 1
                        lo, hi = account.integer(lo * flo) // GRID, ceil_div(account.integer(hi * fhi), GRID)
                        record["factor_products_returned"] += 1
                    for column, value in enumerate((1, p, q, cost, lo, hi)):
                        sums[column] = account.integer(sums[column] + n * value)
                    for name, value in operations.items():
                        weighted[name] = account.integer(weighted[name] + n * value)
                    positive += 1
                    path_max = max(path_max, cost)
                need(sums[0] == D, "fold_complete_mass")
                denominator = account.integer(D * pixel_den)
                return dict(schema="hepta.canonical-reward.context.v1", profile=PROFILE,
                    policy=arm, generation_profile=groups[j]["law"]["generation_profile"],
                    index=groups[j]["index"], identity=groups[j]["identity"], label=label,
                    binding=dict(bindings[j]), positive_leaves=positive, anchor_catalog="context.anchors",
                    pixel_denominator_hex=hex(pixel_den), argument_denominator_hex=hex(argument_den),
                    mass_denominator_hex=hex(D), probability_normalized=True,
                    expectations=dict(pixel=ratio_record(sums[1], denominator),
                        quality=ratio_record(sums[2], denominator), negative_quality=ratio_record(-sums[2], denominator),
                        raw_linear_mac=ratio_record(sums[3], D),
                        normalized_linear_mac=ratio_record(sums[3], 18000 * D),
                        net_linear_reward=ratio_record(FEE_DENOMINATOR * sums[2]
                            - FEE_NUMERATOR * pixel_den * sums[3], FEE_DENOMINATOR * denominator)),
                    reward_moment160=interval_record(sums[4] // D, ceil_div(sums[5], D)),
                    expected_observed_operation_counts={k: ratio_record(v, D) for k, v in weighted.items()},
                    inherited_enumeration_operation_totals=groups[j]["work"]["network_returned"],
                    common_linear_mac=COMMON_MAC, maximum_observed_path_linear_mac=path_max,
                    known_linear_path_budget_pass=(path_max <= 18000),
                    known_linear_expected_budget_pass=(sums[3] <= 18000 * D),
                    actual_reward_exp_calls=0, shared_union_exp_source="context.anchors",
                    total_physical_cost=None, physical_budget_pass=None, decoder_cost=None,
                    missing_physical_costs=["selector/ticket", "loading/residency", "nonlinear/scalar pricing", "delivery"],
                    optimality_claim=None, population_generalization_certified=False)
            record["scores"].append(account.block("fold_actual_" + arm,
                dict(record_units=320, integer_expression_units_reserved=655360), fold))
        need(record["factor_products_reserved"] == record["factor_products_returned"]
             and all(a.work["attempted"] == a.work["returned"] for a in accounts),
             "complete_three_reward_accounts")
        for account in accounts:
            account.work["completed"] = True
        record["phase"], record["complete"] = "complete", True
        return record
    except BaseException as error:
        if record.get("first_error") is None:
            record["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        for account in accounts:
            if account.work["active"] is not None and account.work["first_error"] is None:
                account.work["first_error"] = dict(record["first_error"])
        raise
