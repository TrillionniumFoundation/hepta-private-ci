"""Enumerate the Q52 joint law with the unchanged selected-path v2 operator."""
from single_path_generate import generate, ROUTE_MAC
from at_profile_control import MODES, PROFILES, route_mac
from holdout_at_nodes import observed_fixed, call_extension
from single_path_support import CAPS, ORDER, Q32, Q52, need, new_work
from single_law_graph import (Aux, CALL_CAP, NODE_CAP, FRONTIER_CAP, NETWORK_CAPS,
    MASS_DENOMINATOR, new_law_work, remember_error, node_spec, leaf_specs,
    forced_tickets, check_words, mass_for)


def _absorb(work, child, target, tickets):
    need(type(child) is dict and len(child["events"]) <= 96
         and len(child["nodes"]) <= 4, "bounded_child_work")
    for name, cap in CAPS.items():
        attempted, returned = child["attempted"][name], child["returned"][name]
        need(type(attempted) is int and type(returned) is int
             and 0 <= returned <= attempted <= cap, "child_work_range")
        need(work["network_attempted"][name] + attempted <= NETWORK_CAPS[name]
             and work["network_returned"][name] + returned <= NETWORK_CAPS[name],
             "global_network_cap")
        work["network_attempted"][name] += attempted
        work["network_returned"][name] += returned
    work["network_events"] += len(child["events"])
    need(work["network_events"] <= CALL_CAP * 96, "network_event_cap")
    for node in child["nodes"]:
        compiler = node["compiler_work"]
        if compiler is None and node.get("network_observation") is not None:
            compiler = node["network_observation"]["compiler_work"]
        if compiler is not None:
            for name in ("integer_boundary_count", "integer_divisions", "ratio_conversions"):
                value = compiler[name]
                need(type(value) is int and 0 <= value <= 32, "compiler_counter_range")
                work["compiler_totals"][name] += value
            for name, cap in (("largest_weight_bits", 1075), ("total_weight_bits", 1079)):
                value = compiler[name]
                need(type(value) is int and 0 <= value <= cap, "compiler_bit_range")
                work["compiler_max"][name] = max(work["compiler_max"][name], value)
            work["compiler_totals"]["completed_records"] += 1
    work["calls"].append(dict(index=len(work["calls"]), forced_prefix=target,
        tickets=tickets, root=child["root"], completed=child["completed"],
        route=child["route"], leaf_index=child["leaf_index"],
        internal_tickets_consumed=child["internal_tickets_consumed"],
        attempted=dict(child["attempted"]), returned=dict(child["returned"]),
        events=len(child["events"]), first_error=child["first_error"],
        rejected_operation=child["rejected_operation"], at_control=call_extension(child)))
    if child["completed"]:
        work["calls_returned"] += 1


def _observed_node(prefix, row, feature, previous):
    name, width, legal, actor = node_spec(prefix)
    need(row["completed"] is True and row["name"] == name, "observed_node_identity")
    words = check_words(row["probability_hex"], width)
    counts = tuple(row["counts"])
    need(len(counts) == width and all(type(n) is int and 0 <= n <= Q52 for n in counts)
         and sum(counts) == Q52, "observed_count_partition")
    need(all(counts[j] == 0 for j in range(width) if j not in legal), "illegal_action_zero")
    selected, ticket = row["selected"], row["ticket"]
    need(type(selected) is int and selected in legal and counts[selected] > 0
         and type(ticket) is int and 0 <= ticket < Q52, "observed_positive_choice")
    lo = sum(counts[:selected])
    need(lo <= ticket < lo + counts[selected], "observed_ticket_cell")
    if actor is None:
        need(feature is None, "unexpected_actor_feature")
        feature_words = None
    else:
        need(type(feature) is dict and feature["name"] == actor, "actor_feature_identity")
        feature_words = check_words(feature["feature_hex"], 96)
    if previous is not None:
        need(previous["name"] == name and previous["probability_hex"] == words
             and previous["counts"] == counts
             and previous["actor_feature_hex"] == feature_words,
             "repeated_prefix_word_identity")
        previous["observations"] += 1
        return previous
    return dict(prefix=prefix, name=name, width=width, legal=legal,
        probability_hex=words, counts=counts, actor=actor,
        actor_feature_hex=feature_words, compiler_work_first=dict(row["compiler_work"]),
        observations=1)


def _image_words(output):
    words = tuple(float(v).hex() for v in output["image"].reshape(64).tolist())
    return check_words(words, 64)


def enumerate_law(policies, inputs, policy, *, work, deadline, at_control=None):
    """One frozen policy/context only. Root mixture and physical pricing remain separate."""
    nodes, outputs, specs, queue, cursor = {}, {}, None, [], 0
    try:
        aux = Aux(work, deadline)
        need(type(policy) is str and policy in ORDER, "fixed_policy_name")
        need(at_control is None or (at_control in MODES and policy == "mean600"),
             "explicit_mean_at_mode")
        work["policy"], work["at_mode"] = policy, at_control
        selected = ORDER.index(policy)
        root_counts = tuple(Q32 if j == selected else 0 for j in range(3))
        specs = leaf_specs()
        traversed, queued = set(), set()

        def enqueue(prefix):
            need(prefix not in queued and len(queue) < FRONTIER_CAP, "unique_bounded_frontier")
            queued.add(prefix)
            queue.append(prefix)

        aux.run("enqueue_root", dict(frontier_enqueues=1, integer_ops_reserved=16),
                lambda: enqueue(()))
        while cursor < len(queue):
            target = aux.run("frontier_pop", dict(frontier_pops=1, integer_ops_reserved=16),
                             lambda: queue[cursor])
            cursor += 1
            if target and target in traversed:
                continue
            need(work["calls_started"] < CALL_CAP, "positive_leaf_call_cap")
            tickets = aux.run("forced_tickets",
                dict(prefix_steps_reserved=4, integer_ops_reserved=256),
                lambda: forced_tickets(target, nodes))
            for name, cap in CAPS.items():
                need(work["network_reserved"][name] + cap <= NETWORK_CAPS[name],
                     "network_reservation_cap")
                work["network_reserved"][name] += cap
            child = new_work()
            work["calls_started"] += 1
            work["active_call"] = dict(index=work["calls_started"] - 1,
                forced_prefix=target, tickets=tickets, work=child)
            primary = None
            try:
                output = generate(policies, inputs, root_counts, 0, tickets,
                                  work=child, deadline=deadline, at_control=at_control)
            except BaseException as error:
                primary = error
                remember_error(work, error)
            try:
                aux.run("collect_child_work", dict(integer_ops_reserved=256),
                        lambda: _absorb(work, child, target, tickets))
            except BaseException as error:
                if primary is None:
                    raise
                remember_error(work, error)
            if primary is not None:
                raise primary
            need(child["completed"] is True and child["first_error"] is None
                 and child["attempted"] == child["returned"], "complete_child_required")
            choices = tuple(row["selected"] for row in child["nodes"])
            need(choices[:len(target)] == target and len(choices) in (2, 3, 4),
                 "forced_prefix_respected")
            leaf = output["leaf_index"]
            need(type(leaf) is int and 0 <= leaf < 320 and leaf not in outputs,
                 "new_positive_leaf")
            spec = specs[leaf]
            need(choices == spec["choices"] and output["policy"] == policy
                 and all(output[k] == spec[k] for k in
                         ("route", "token", "initial_token", "refined_token"))
                 and output["unused_internal_tickets"] == 4 - len(choices)
                 and child["returned"]["linear_mac"] == (ROUTE_MAC[spec["route"]] if at_control is None
                      else route_mac(at_control, spec["route"], ROUTE_MAC)),
                 "selected_leaf_layout_and_cost")
            context_words = None
            if at_control is not None and spec["route"] in ("T", "TI"):
                context_words = aux.run("export_actual_ctx_t",
                    dict(context_exports=90, word_checks_reserved=90, integer_ops_reserved=90),
                    lambda: check_words(tuple(float(v).hex() for v in
                        output["at_prefix_context"].reshape(90).tolist()), 90))
            prefix, feature_cursor = (), 0
            for row in child["nodes"]:
                name, width, legal, actor = node_spec(prefix)
                feature = None
                if actor is not None and not (actor == "at" and at_control == "omit_at"):
                    need(feature_cursor < len(child["actor_features"]), "actor_feature_missing")
                    feature = child["actor_features"][feature_cursor]
                    feature_cursor += 1
                previous = nodes.get(prefix)
                if previous is None:
                    need(len(nodes) < NODE_CAP, "node_record_cap")
                fixed_node = actor == "at" and at_control is not None
                record = aux.run("observe_node",
                    dict(node_observations=1, node_records=int(previous is None),
                         prefix_steps_reserved=1, word_checks_reserved=2 * (width + (96 if actor else 0)),
                         fixed_at_word_checks_reserved=360 if fixed_node else 0,
                         integer_ops_reserved=256),
                    lambda p=prefix, r=row, f=feature, old=previous, fixed=fixed_node:
                        observed_fixed(p, r, f, context_words, old, at_control) if fixed
                        else _observed_node(p, r, f, old))
                nodes[prefix] = record
                if previous is None:
                    for branch, count in enumerate(record["counts"]):
                        if count > 0:
                            edge = prefix + (branch,)
                            aux.run("enqueue_positive_edge",
                                dict(frontier_enqueues=1, integer_ops_reserved=16),
                                lambda e=edge: enqueue(e))
                prefix += (row["selected"],)
                traversed.add(prefix)
            need(feature_cursor == len(child["actor_features"]), "actor_feature_exhausted")
            image = aux.run("export_selected_image",
                dict(image_exports=64, word_checks_reserved=64, integer_ops_reserved=64),
                lambda: _image_words(output))
            outputs[leaf] = dict(image_hex=image, call_index=work["calls_started"] - 1)
            work["active_call"] = None

        def close_frontier():
            positive_edges = {prefix + (j,) for prefix, row in nodes.items()
                              for j, count in enumerate(row["counts"]) if count > 0}
            need(cursor == len(queue) and queued == positive_edges | {()}
                 and traversed == positive_edges, "all_positive_edges_traversed")
            need(len(nodes) <= NODE_CAP and len(positive_edges) < FRONTIER_CAP,
                 "closed_graph_bounds")
        aux.run("close_complete_positive_frontier", dict(integer_ops_reserved=8192),
                close_frontier)
        leaves, total, positive = [], 0, 0
        for spec in specs:
            numerator = aux.run("resolve_leaf_mass",
                dict(result_leaves=1, prefix_steps_reserved=4,
                     mass_multiplications_reserved=4, mass_shifts_reserved=1,
                     integer_ops_reserved=128),
                lambda row=spec: mass_for(row, nodes))
            leaf = spec["leaf_index"]
            need((numerator > 0) == (leaf in outputs), "mass_output_support_identity")
            observed = outputs.get(leaf)
            leaves.append(dict(**spec, numerator_hex=hex(numerator),
                image_hex=None if observed is None else observed["image_hex"],
                call_index=None if observed is None else observed["call_index"],
                output_evaluated=observed is not None))
            total += numerator
            positive += int(numerator > 0)
        need(total == MASS_DENOMINATOR and positive == len(outputs)
             and positive == work["calls_started"] == work["calls_returned"]
             and work["network_attempted"] == work["network_returned"]
             and work["aux_attempted"] == work["aux_returned"], "complete_law_account")
        need(work["network_returned"]["linear_mac"]
             == sum(ROUTE_MAC[specs[k]["route"]] if at_control is None else
                    route_mac(at_control, specs[k]["route"], ROUTE_MAC) for k in outputs), "exact_unique_leaf_MAC")
        work["positive_mass_leaves"], work["zero_mass_leaves"] = positive, 320 - positive
        need(at_control is None or positive <= 270, "fixed_at_positive_support_cap")
        result = dict(schema="hepta.canonical-single-path-law.v1", policy=policy,
            at_mode=at_control, generation_profile=None if at_control is None else PROFILES[at_control],
            denominator_hex=hex(MASS_DENOMINATOR), leaves=leaves,
            nodes=[nodes[prefix] for prefix in sorted(nodes)],
            positive_edges=len(traversed), frontier_items=len(queue),
            old_full_tree_equivalence=None, original_hard_gates=None,
            deterministic_frozen_operator_required=True,
            conditional_ticket_uniformity="external_precondition_not_certified",
            linear_MAC_units_only=True, total_physical_cost=None,
            decoder_cost=None, prefix_network_caching=False)
        aux.run("final_deadline", dict(integer_ops_reserved=1), lambda: None)
        work["completed"] = True
        return result
    except BaseException as error:
        if type(work) is dict and work.get("schema") == new_law_work()["schema"]:
            if work.get("first_error") is None:
                remember_error(work, error)
            work["partial_law"] = dict(nodes=[nodes[k] for k in sorted(nodes)],
                evaluated_leaves=[dict(**specs[k], **outputs[k]) for k in sorted(outputs)]
                    if specs is not None else [],
                frontier_processed=cursor, frontier_size=len(queue),
                probability_normalization_proven=False)
            work["failure_snapshot_work"] = dict(node_records=len(nodes),
                leaf_records=len(outputs), integer_ops_reserved=4096,
                new_network_calls=0, new_image_exports=0)
        raise
