"""Fold one authenticated canonical 320-slot law using the original reward formula."""
from canonical_reward_math import (PROFILE, D, FEE_NUMERATOR, FEE_DENOMINATOR, COMMON_MAC, ROUTE_MAC,
    NETWORK_CAPS, EXP_COUNTS, Account, need, new_work, target_record,
    pixel_numerator, ratio_record, interval_record, ceil_div)

ORDER = ("initial_baseline", "mean600", "full_root600")
Q52 = 1 << 52


def leaf_spec(k):
    if k < 10:
        return "STOP", k, k, None, (k, 0)
    if k < 210:
        base, route, last = (10, "T", 0) if k < 110 else (110, "TI", 2)
        i, j = divmod(k - base, 10)
        return route, j, i, j, (i, 1, j, last)
    if k < 220:
        i = k - 210
        return "I", i, i, None, (i, 2, 0)
    i, j = divmod(k - 220, 10)
    return "IT", j, i, j, (i, 2, 1, j)


def node_spec(prefix):
    need(type(prefix) is tuple and len(prefix) <= 3
         and all(type(v) is int for v in prefix), "reward_node_prefix")
    if not prefix:
        return "p0", 10, tuple(range(10))
    i = prefix[0]
    need(0 <= i < 10, "reward_initial_token")
    if len(prefix) == 1:
        return "a0/" + str(i), 3, (0, 1, 2)
    if len(prefix) == 2 and prefix[1] == 1:
        return "pt/" + str(i), 10, tuple(range(10))
    if len(prefix) == 2 and prefix[1] == 2:
        return "ai/" + str(i), 3, (0, 1)
    if len(prefix) == 3 and prefix[1] == 1 and 0 <= prefix[2] < 10:
        return "at/" + str(i) + "/" + str(prefix[2]), 3, (0, 2)
    if len(prefix) == 3 and prefix[1:] == (2, 1):
        return "pit/" + str(i), 10, tuple(range(10))
    raise ValueError("reward_terminal_node")


def admitted(group):
    need(type(group) is dict and group.get("schema") == "hepta.canonical-single-path-law.group.v1"
         and group.get("status") == "law_complete" and group.get("error") is None
         and group.get("policy") in ORDER, "complete_canonical_group")
    law, old_work = group["law"], group["work"]
    need(type(law) is dict and law["schema"] == "hepta.canonical-single-path-law.v1"
         and law["policy"] == group["policy"] and law["denominator_hex"] == hex(D),
         "canonical_q52_law_schema")
    need(type(old_work) is dict and old_work["schema"] == "hepta.canonical-single-path-law.work.v1"
         and old_work["policy"] == group["policy"]
         and old_work["completed"] is True and old_work["first_error"] is None
         and old_work["network_attempted"] == old_work["network_returned"]
         and old_work["aux_attempted"] == old_work["aux_returned"], "canonical_work_complete")
    leaves, source_nodes, calls = law["leaves"], law["nodes"], old_work["calls"]
    need(type(leaves) is list and len(leaves) == 320
         and type(source_nodes) is list and 1 <= len(source_nodes) <= 141
         and type(calls) is list and 1 <= len(calls) <= 320, "canonical_finite_shapes")
    need(type(old_work["network_returned"]) is dict
         and len(old_work["network_returned"]) == len(NETWORK_CAPS)
         and set(old_work["network_returned"]) == set(NETWORK_CAPS)
         and all(type(old_work["network_returned"][k]) is int
                 and 0 <= old_work["network_returned"][k] <= 320 * cap
                 for k, cap in NETWORK_CAPS.items()), "canonical_total_operation_bounds")
    nodes = {}
    for row in source_nodes:
        need(type(row) is dict and type(row["prefix"]) in (tuple, list)
             and len(row["prefix"]) <= 3, "reward_node_record")
        prefix = tuple(row["prefix"])
        name, width, legal = node_spec(prefix)
        counts = row["counts"]
        need(prefix not in nodes and row["name"] == name
             and row["width"] == width and tuple(row["legal"]) == legal
             and type(counts) in (tuple, list) and len(counts) == width
             and all(type(v) is int and 0 <= v <= Q52 for v in counts)
             and sum(counts) == Q52
             and all(counts[j] == 0 for j in range(width) if j not in legal),
             "reward_count_partition")
        nodes[prefix] = tuple(counts)
    need(() in nodes, "reward_root_node")
    for prefix in nodes:
        for j, selected in enumerate(prefix):
            parent = prefix[:j]
            need(parent in nodes and 0 <= selected < len(nodes[parent])
                 and nodes[parent][selected] > 0, "positive_recorded_prefix")
    edges = sum(sum(v > 0 for v in counts) for counts in nodes.values())
    need(edges == law["positive_edges"] and edges + 1 == law["frontier_items"]
         and edges <= 460, "canonical_closed_frontier_counts")
    return law, old_work, nodes, calls


def mass(choices, nodes):
    numerator, prefix = 1, ()
    for selected in choices:
        need(prefix in nodes, "canonical_positive_child_missing")
        count = nodes[prefix][selected]
        if count == 0:
            return 0
        numerator *= count
        prefix += (selected,)
    return numerator << (52 * (4 - len(choices)))


def observed_call(call, index, k, route, choices, policy):
    need(type(call) is dict and call["index"] == index and call["completed"] is True
         and call["leaf_index"] == k and call["route"] == route
         and call["internal_tickets_consumed"] == len(choices)
         and call["first_error"] is None and call["rejected_operation"] is None,
         "observed_selected_leaf_call")
    returned = call["returned"]
    need(type(returned) is dict and len(returned) == len(NETWORK_CAPS)
         and set(returned) == set(NETWORK_CAPS)
         and call["attempted"] == returned
         and all(type(returned[name]) is int and 0 <= returned[name] <= cap
                 for name, cap in NETWORK_CAPS.items())
         and returned["linear_mac"] == ROUTE_MAC[route]
         and returned["q52_calls"] == len(choices), "observed_path_operation_counts")
    root = call["root"]
    selected = ORDER.index(policy)
    need(type(root) is dict and type(root["selected"]) is int and root["selected"] == selected
         and type(root["ticket"]) is int and root["ticket"] == 0
         and type(root["counts"]) in (tuple, list) and len(root["counts"]) == 3
         and tuple(root["counts"]) == tuple((1 << 32) if j == selected else 0 for j in range(3)),
         "enumeration_policy_identity")
    return returned


def score_group(group, target_hex, label, binding, *, work, deadline):
    """Caller authenticates law/source/input bytes; this core verifies their numeric joins."""
    rows, totals = [], [0, 0, 0, 0, 0, 0]
    weighted = {k: 0 for k in NETWORK_CAPS}
    unweighted = {k: 0 for k in NETWORK_CAPS}
    used_calls, account = set(), None
    try:
        account = Account(work, deadline)
        law, old_work, nodes, calls = account.block("admit_frozen_canonical_law",
            dict(record_units=20000, integer_expression_units_reserved=131072),
            lambda: admitted(group))
        def bind_target():
            clean, weights, denominator = target_record(target_hex, label, binding, group, account)
            return clean, weights, denominator, account.integer(FEE_DENOMINATOR * denominator)
        clean, weights, pixel_den, argument_den = account.block("bind_target_and_label",
            dict(word_decodes=64, input_hash_bytes=520, integer_expression_units_reserved=4096),
            bind_target)
        for k, leaf in enumerate(law["leaves"]):
            route, token, initial, refined, choices = leaf_spec(k)
            def admit_leaf():
                need(type(leaf) is dict and leaf["leaf_index"] == k
                     and (leaf["route"], leaf["token"], leaf["initial_token"], leaf["refined_token"])
                         == (route, token, initial, refined)
                     and type(leaf["choices"]) in (tuple, list) and len(leaf["choices"]) == len(choices)
                     and tuple(leaf["choices"]) == choices, "reward_leaf_layout")
                n = mass(choices, nodes)
                word = leaf["numerator_hex"]
                need(type(word) is str and 0 < len(word) <= 55
                     and int(word, 16) == n and hex(n) == word, "reward_leaf_mass")
                if n == 0:
                    need(leaf["image_hex"] is None and leaf["call_index"] is None
                         and leaf["output_evaluated"] is False, "zero_mass_has_no_output")
                    return n, None
                index = leaf["call_index"]
                need(leaf["output_evaluated"] is True and type(index) is int
                     and 0 <= index < len(calls) and index not in used_calls,
                     "positive_leaf_unique_output")
                returned = observed_call(calls[index], index, k, route, choices, group["policy"])
                used_calls.add(index)
                return n, returned
            n, call_counts = account.block("admit_leaf/" + str(k),
                dict(record_units=32, integer_expression_units_reserved=512), admit_leaf)
            if n == 0:
                rows.append(dict(leaf_index=k, numerator_hex="0x0", score_evaluated=False,
                    pixel_numerator_hex=None, quality_numerator_hex=None,
                    observed_linear_mac=None, argument_numerator_hex=None, exponential160=None))
                continue
            def exact_leaf_score():
                p = pixel_numerator(leaf["image_hex"], clean, weights, pixel_den, account)
                q = pixel_den - p if token == label else 0
                cost = call_counts["linear_mac"]
                argument = account.integer(-5 * (FEE_DENOMINATOR * q - FEE_NUMERATOR * cost * pixel_den))
                return p, q, cost, argument
            p, q, cost, argument = account.block("exact_pixel_quality_argument/" + str(k),
                dict(word_decodes=64, pixel_terms=64, integer_expression_units_reserved=8192),
                exact_leaf_score)
            exponential = account.exponential(argument, argument_den)
            def accumulate():
                for j, value in enumerate((1, p, q, cost, exponential.lo, exponential.hi)):
                    totals[j] = account.integer(totals[j] + n * value)
                for name, value in call_counts.items():
                    weighted[name] = account.integer(weighted[name] + n * value)
                    unweighted[name] += value
                rows.append(dict(leaf_index=k, numerator_hex=hex(n), score_evaluated=True,
                    pixel_numerator_hex=hex(p), quality_numerator_hex=hex(q),
                    correct=(token == label), observed_linear_mac=cost,
                    common_linear_mac=COMMON_MAC, branch_linear_mac=cost - COMMON_MAC,
                    argument_numerator_hex=hex(argument),
                    exponential160=interval_record(exponential.lo, exponential.hi)))
                work["positive_leaves"] += 1
            account.block("fold_leaf/" + str(k),
                dict(integer_expression_units_reserved=1024), accumulate)

        def finish():
            need(totals[0] == D and used_calls == set(range(len(calls)))
                 and work["positive_leaves"] == len(calls) == old_work["positive_mass_leaves"]
                 and old_work["zero_mass_leaves"] == 320 - len(calls)
                 and old_work["calls_started"] == old_work["calls_returned"] == len(calls)
                 and unweighted == old_work["network_returned"], "reward_complete_law_join")
            need(work["reward_moment_exp_started"] == work["reward_moment_exp_returned"] == len(calls)
                 and work["interval_observed"] == {k: v * len(calls) for k, v in EXP_COUNTS.items()},
                 "complete_reward_exp_graph")
            denominator = account.integer(D * pixel_den)
            lo, hi = totals[4] // D, ceil_div(totals[5], D)
            need(0 < lo <= hi, "positive_reward_moment")
            budget = max(c["returned"]["linear_mac"] for c in calls)
            return dict(schema="hepta.canonical-reward.context.v1", profile=PROFILE,
                policy=group["policy"], index=group["index"], identity=group["identity"],
                binding=dict(binding), label=label, positive_leaves=len(calls), leaves=rows,
                pixel_denominator_hex=hex(pixel_den), argument_denominator_hex=hex(argument_den),
                mass_denominator_hex=hex(D), probability_normalized=True,
                expectations=dict(
                    pixel=ratio_record(totals[1], denominator),
                    quality=ratio_record(totals[2], denominator),
                    negative_quality=ratio_record(-totals[2], denominator),
                    raw_linear_mac=ratio_record(totals[3], D),
                    normalized_linear_mac=ratio_record(totals[3], D * 18000),
                    net_linear_reward=ratio_record(
                        FEE_DENOMINATOR * totals[2] - FEE_NUMERATOR * pixel_den * totals[3],
                        FEE_DENOMINATOR * denominator)),
                reward_moment160=interval_record(lo, hi),
                expected_observed_operation_counts={k: ratio_record(v, D) for k, v in weighted.items()},
                inherited_enumeration_operation_totals=unweighted,
                common_linear_mac=COMMON_MAC, maximum_observed_path_linear_mac=budget,
                known_linear_path_budget_pass=(budget <= 18000),
                known_linear_expected_budget_pass=(totals[3] <= 18000 * D),
                fee=dict(numerator=FEE_NUMERATOR, denominator=FEE_DENOMINATOR,
                         source_literal="5e-6", intermediate_rounding=False),
                eta=5, mathematical_conditional_CE_log=None,
                original_binary64_scorer_equivalence=None, torch_exp_word_equivalence=None,
                original_3234_gate_transfer=None, complete_P1078_or_C512_certificate=None,
                total_physical_cost=None, physical_budget_pass=None, decoder_cost=None,
                root_ticket_uniformity=None,
                missing_physical_costs=["root ticket source/selection", "Q52 sampler pricing",
                    "nonlinear and scalar operation pricing", "output decoder", "delivery overhead"],
                scope="Exact original formula on saved output/target words; linear-MAC cost profile only.")
        result = account.block("close_reward_law",
            dict(integer_expression_units_reserved=8192), finish)
        need(work["attempted"] == work["returned"], "reward_complete_work")
        work["completed"] = True
        return result
    except BaseException as error:
        if type(work) is dict and work.get("schema") == new_work()["schema"]:
            if work.get("first_error") is None:
                work["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
            work["partial_leaf_scores"] = rows
            work["partial_accumulators_hex"] = [hex(v) for v in totals]
            work["partial_observed_operation_counts_hex"] = {k: hex(v) for k, v in weighted.items()}
            work["normalization_and_final_bounds_proven"] = False
        raise
