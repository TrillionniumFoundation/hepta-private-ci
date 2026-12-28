"""Actual HIA-actor owner lifecycle. Labels and graph IDs stay in the executor."""
from fractions import Fraction
import common_clock_reference as phase
from english_pair_math import Q24, canonical, controls, head, legal, need, pin
from english_pair_fit import critic_projections, critic_scores

VIEW_KEYS = ("t", "history", "true_p", "p_hat", "p_hat_at", "used", "held",
    "remaining", "counts", "paid_mask", "completed_mask", "outputs",
    "program", "queue", "end", "status", "reason", "first_error")
NAMES = ("emit", "left", "right", "abstain")

def view(state):
    return {key: state[key] for key in VIEW_KEYS}

def packed(value):
    return canonical(value).decode("ascii")

def public_budget(state):
    return {"limit": dict(zip(phase.DIMENSIONS, phase.LIMIT)),
        **{name: dict(zip(phase.DIMENSIONS, state[name]))
           for name in ("used", "held", "remaining")}}

def actor(native_actor, public_x, physical_legal):
    """Inference receives only fixed parameters and current public words/mask."""
    need(len(public_x) == 800, "public actor input dimension")
    return native_actor(public_x, physical_legal)

def check_heads(model, exports, task_heads):
    identity_keys = ("encoder_digest", "tokenizer_digest", "normalizer_digest",
        "quantization_digest", "preprocessing_digest", "adapter_digest")
    identity = {k: task_heads[0][k] for k in identity_keys}
    need(model["utility_scale"] == 64 and
         model["normalized_value_clip_q24"] == [-Q24//16, Q24//16], "original score conversion")
    for a, name in enumerate(NAMES):
        for side, side_name in enumerate(("left", "right")):
            typed = exports["CRITIC_"+name+"_"+side_name+"_HEAD.json"]
            need(typed["schema"] == "hepta.sequence-reader.head.v1" and
                 typed["value_q24"] == typed["local_q24"] == model["heads_q24"][a][side] and
                 typed["query_q24"] == typed["key_q24"] == [0]*384 and typed["bias_q24"] == 0 and
                 {k: typed[k] for k in identity_keys} == identity, "original exported actor bytes")
    for typed in task_heads:
        need(typed["schema"] == "hepta.sequence-reader.head.v1" and
             typed["value_q24"] == typed["local_q24"] and
             typed["query_q24"] == typed["key_q24"] == [0]*384 and
             {k: typed[k] for k in identity_keys} == identity, "original task reader profile")
    return identity

def run(model, exports, originals, labels, retained_readout, tick, record, native_actor):
    graph, policy = originals["COMMON_CLOCK_GRAPH.json"], originals["SHARED_PUBLIC_POLICY.json"]
    task_heads = [originals["TASK_HEAD_left.json"], originals["TASK_HEAD_right.json"]]
    need(graph["complete"] and graph["first_error"] is None and
         policy["complete"] and len(graph["nodes"]) == 3368, "complete fixed graph")
    identity = check_heads(model, exports, task_heads)
    reference, events = graph["nodes"], graph["events"]
    roots, ids = graph["roots"]["queried"], []
    for gid, count in roots:
        need(count == len(reference[gid]["support"]), "root mass")
        ids.extend(reference[gid]["support"])
    need(len(ids) == len(set(ids)) == 64 and set(ids) == set(labels), "same FIT64 law")
    p_tables = {e: {} for e in ids}
    for row in reference.values():
        tick()
        if row["program"] != "queried": continue
        history, p = tuple(row["state"]["history"]), tuple(row["state"]["true_p"])
        for e in row["support"]:
            need(history not in p_tables[e] or p_tables[e][history] == p, "one P transition law")
            p_tables[e][history] = p
    need(all(set(t) == set(phase.HISTORIES) and t == p_tables[ids[0]]
             for t in p_tables.values()), "registered shared paid P table")
    readouts = {row["public_key_sha256"]: row for row in retained_readout["rows"]}
    need(len(readouts) == 240 and retained_readout["complete"] and
         retained_readout["matches"] + retained_readout["mismatches"] == 240,
         "complete updated Reader joins including changed selections")
    work, arithmetic = phase.meter(), {}
    need(type(record) is dict and not record, "fresh lifecycle result")
    record.update({"schema": "hepta.hia-owner-lifecycle.fit64.v1", "complete": False,
        "nodes": {}, "roots": roots, "worlds": [], "identity": identity,
        "primitive_work": work, "arithmetic_work": arithmetic,
        "encoder_forwards": 0, "saved_encoder_returns": 0, "actor_queries": 0,
        "actual_task_head_calls": 0, "actual_paid_P_returns": 0,
        "actual_critic_HEAD_calls": 0, "actual_native_calls": 0,
        "HIA_actor_at_actual_query_boundary": True,
        "oracle_selection_calls": 0, "restored_operational_states": 0,
        "parameter_updates": 0, "changed_selection_world_visits": 0,
        "natural_multimodal_execution_claimed": False})
    for root_gid, _ in roots:
        for world in reference[root_gid]["support"]:
            tick()
            state = phase.new_state(work, p_tables[world], "queried")
            gid, seen_events = root_gid, list(reference[root_gid]["events"])
            need(len(seen_events) == 3 and events[seen_events[0]][0] == "I0_prefix_texts",
                 "original prefix ordering")
            visible = []
            for side in (0, 1):
                event = events[seen_events[side+1]]
                need(event[:3] == ["encoder_return", side, 0], "saved prefix return")
                visible.append(list(event[4]))
                record["saved_encoder_returns"] += 1
            steps, path, last_native = 0, [], None
            while True:
                tick()
                steps += 1
                need(steps <= 16, "finite single-world lifecycle")
                original = reference[gid]
                need(world in original["support"] and original["program"] == "queried",
                     "same execution world conditional support")
                need(packed(view(state)) == packed(original["state"]) and
                     seen_events == original["events"], "constructed state equals score-erased reference")
                phase.check_state(work, state)
                node = record["nodes"].setdefault(gid, {"id": gid, "kind": original["kind"],
                    "state": view(state), "events": list(seen_events), "support": [],
                    "transitions": {}, "terminal_assessments": []})
                need(world not in node["support"] and packed(node["state"]) == packed(view(state)),
                     "no repeated world or mismatched public state")
                node["support"].append(world)
                path.append(gid)
                if state["status"] == "terminal":
                    need(last_native is None, "no unconsumed native selection at terminal")
                    errors = tuple(int(state["outputs"][j] != labels[world][j])
                        if state["completed_mask"] & (1 << j) else None for j in (0, 1))
                    assessed = phase.terminal_reference(work, state, errors)
                    node["terminal_assessments"].append({"world": world,
                        "utility": [str(assessed["utility"].numerator), str(assessed["utility"].denominator)],
                        "risk": list(assessed["risk"]),
                        "cost": [str(assessed["cost"].numerator), str(assessed["cost"].denominator)]})
                    record["worlds"].append({"world": world, "path": path, "terminal_gid": gid,
                        "outputs": list(state["outputs"]), "counts": dict(state["counts"]),
                        "clock": state["t"], "held": list(state["held"]), "risk": list(assessed["risk"])})
                    break
                if state["status"] == "select":
                    selected = phase.selected_action(work, state)
                    need(last_native is not None and selected == last_native["selected"],
                         "actual owner consumes the actual native selection")
                    node.setdefault("native_selection_calls", []).append(last_native["index"])
                    last_native = None
                    target = policy["by_gid"][gid]
                    node["reference_target"] = target
                    node["matches_reference_target"] = selected == target
                    record["changed_selection_world_visits"] += int(selected != target)
                    after = phase.commit_selection(work, state)
                    child = original["actions"][str(selected)]
                    event = ["selected_action", "root" if not state["history"] else "child", selected]
                    node["selected"], node["scores_q32"] = selected, list(state["scores"])
                else:
                    need(state["status"] == "ready" and original["kind"] == "service", "live scheduled service")
                    kind, side = state["queue"][0]
                    public_x = None
                    if kind in ("router", "critic"):
                        history, n = tuple(state["history"]), len(state["history"])
                        need(state["t"] == 3*n and not any(state["held"]) and
                             state["counts"]["router"] + state["counts"]["critic"] == n,
                             "actual pre-reservation query boundary")
                        public_x = list(visible[0]) + list(visible[1]) + controls(
                            history, list(state["p_hat"]), public_budget(state), n)
                    pending = phase.start_next(work, state)
                    need(packed(view(pending)) == packed(original["started_state"]), "actual whole reservation")
                    node.update(service=kind, side=side, duration=1,
                        held_p=list(pending["pending"]["held_p"]), started_state=view(pending))
                    children = [c for c, _ in original["edges"] if world in reference[c]["support"]]
                    need(len(children) == 1, "one environment return for the same world")
                    child = children[0]
                    returned = events[reference[child]["events"][-1]]
                    if kind in ("router", "critic"):
                        need(last_native is None, "preceding native selection consumed")
                        physical_legal = legal(tuple(state["history"]))
                        result, last_native = actor(native_actor, public_x, physical_legal)
                        event = ["query_return_function", kind, public_x]
                        key = pin(canonical([public_x, legal(tuple(state["history"]))]))["sha256"]
                        need(key == last_native["public_key_sha256"] and key in readouts and
                             list(result) == readouts[key]["scores_q32"],
                             "actual native four scores equal retained original Reader output")
                        node.update(query_public_key_sha256=key, scores_q32=list(result))
                        node.setdefault("native_query_calls", []).append(last_native["index"])
                        record["actor_queries"] += 1
                        record["actual_native_calls"] += 1
                    elif kind == "head":
                        typed = task_heads[side]
                        score = head(typed["value_q24"], typed["bias_q24"], visible[side], arithmetic)
                        result, event = int(score > 0), ["paid_head_return", side, score, int(score > 0)]
                        record["actual_task_head_calls"] += 1
                    elif kind == "refine":
                        need(returned[:3] == ["encoder_return", side, 1], "only requested saved refine return")
                        event, result = returned, None
                        visible[side] = list(returned[4])
                        record["saved_encoder_returns"] += 1
                    else:
                        need(kind == "preference", "registered paid P service")
                        result, event = None, ["paid_P_return", list(state["true_p"])]
                        record["actual_paid_P_returns"] += 1
                    need(packed(event) == packed(returned), "actual service return payload")
                    after = phase.finish_success(work, pending, result)
                next_events = reference[child]["events"]
                need(next_events[:-1] == seen_events and
                     packed(events[next_events[-1]]) == packed(event), "one observed event extension")
                node["transitions"][child] = node["transitions"].get(child, 0) + 1
                state, gid, seen_events = after, child, list(next_events)
    for gid, node in record["nodes"].items():
        need(sorted(node["support"]) == sorted(reference[gid]["support"]), "entire reached conditional support")
        if node["kind"] != "terminal":
            need(sum(node["transitions"].values()) == len(node["support"]), "one actual successor per world")
    queries, heads = record["actor_queries"], record["actual_task_head_calls"]
    expected = {"head_attempts": heads, "head_returns": heads,
        "projection_multiplies": 1536*heads, "attention_pairs": heads,
        "control_multiplies": 0, "control_returns": 0, "critic_value_clips": 0}
    need(all(arithmetic.get(k, 0) == v for k,v in expected.items()), "actual Python task arithmetic only")
    need(queries == record["actual_native_calls"] == 112 and heads == 128 and
         record["actual_critic_HEAD_calls"] == 0, "fixed actual native/task call census")
    record["logical_registered_actor_budget"] = {
        "query_services": queries, "critic_HEAD_equivalents": 8*queries,
        "original_reader_projection_multiplies": 1536*8*queries,
        "original_control_multiplies": 128*queries,
        "logical_only_not_actual_HEAD_calls": True,
        "registered_service_fees_and_clock_unchanged": True,
        "new_physical_fee_or_speed_claim": False}
    need(work["selectors"] == 2*queries and work["flow_calls"] == 0,
         "one audited selection plus original commit selector, with no utility solve in actor")
    need(len(record["worlds"]) == 64 and all(not any(w["held"]) for w in record["worlds"]),
         "all reservations settled")
    work["complete"] = True
    record.update(complete=True, queried_public_nodes=sum(n["kind"] == "choice" for n in record["nodes"].values()),
        reached_nodes=len(record["nodes"]), expected_arithmetic=expected,
        changed_selection_nodes=sum(n["kind"] == "choice" and not n["matches_reference_target"]
                                    for n in record["nodes"].values()))
    return record
