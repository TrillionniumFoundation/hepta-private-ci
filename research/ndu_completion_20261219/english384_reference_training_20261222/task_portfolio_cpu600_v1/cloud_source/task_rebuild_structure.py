"""Independent structural checks for the fixed shared task-head rebuild.
No model, fitting, I/O, flow, oracle or hidden identifier enters the actor input.
"""
from fractions import Fraction
from english_pair_math import canonical
from common_clock_graph import PhaseGraph, PROFILE, need, pair
import common_clock_reference as phase


def _state_without_task_values(state):
    result = dict(state)
    result["outputs"] = ["returned" if state["completed_mask"] & (1 << side)
                         else None for side in (0, 1)]
    return result


def _public_event_without_task_values(payload):
    if payload[0] == "paid_head_return":
        need(len(payload) == 4 and payload[1] in (0, 1)
             and type(payload[2]) is int and payload[3] in (0, 1),
             "actual public task return shape")
        return ["paid_head_return", payload[1], "new-score", "new-bit"]
    return payload


def _operational_key(record, row):
    events = [_public_event_without_task_values(record["events"][eid])
              for eid in row["events"]]
    return canonical([row["program"], events,
                      _state_without_task_values(row["state"]),
                      row.get("query_input_q24")])


def verify_same_graph_structure(original, graph, tick, out):
    """Use public semantic keys, never assume two graph GIDs are equal."""
    need(type(graph) is PhaseGraph and graph.record["complete"] is True,
         "fresh constructor-owned rebuilt graph")
    need(type(out) is dict and not out, "fresh structural comparison prefix")
    out.update(schema="hepta.FIT64.shared-task-graph-isomorphism.v1",
               complete=False, first_error=None, node_pairs=[], checks=0,
               erased_fields=["paid_head_return.score", "paid_head_return.bit",
                              "state.outputs values"],
               task_assessment_or_value_equality_claimed=False)
    def check(ok, rule):
        out["checks"] += 1
        need(ok, rule)
    try:
        new = graph.record
        for obj in (original, new):
            check(obj["schema"] == "hepta.english384.common-clock-phase-graph.v1"
                  and obj["profile"] == PROFILE and obj["complete"] is True
                  and obj["root_denominator"] == 64, "same accepted original graph schema")
        old_keys, new_keys = {}, {}
        for obj, table in ((original, old_keys), (new, new_keys)):
            for gid, row in obj["nodes"].items():
                tick()
                key = _operational_key(obj, row)
                check(key not in table and row["id"] == gid and row["complete"] is True,
                      "unique complete operational-history node")
                table[key] = gid
        check(set(old_keys) == set(new_keys), "unchanged public operational topology")
        mapping = {old_keys[key]: new_keys[key] for key in old_keys}
        ignored = {"id", "events", "state", "support", "edges", "actions",
                   "started_state", "value", "risk", "terminal_cost",
                   "mean_terminal_utility"}
        for old_gid, new_gid in mapping.items():
            tick()
            old, fresh = original["nodes"][old_gid], new["nodes"][new_gid]
            check(old["support"] == fresh["support"],
                  "same audit support under the matched public history")
            check({k: v for k, v in old.items() if k not in ignored}
                  == {k: v for k, v in fresh.items() if k not in ignored},
                  "same kind, service, clock, legal menu and query words")
            if "started_state" in old or "started_state" in fresh:
                check("started_state" in old and "started_state" in fresh
                      and canonical(_state_without_task_values(old["started_state"]))
                      == canonical(_state_without_task_values(fresh["started_state"])),
                      "same original pre-reservation and pending operational state")
            check(sorted((mapping[c], n) for c, n in old["edges"])
                  == sorted((c, n) for c, n in fresh["edges"]),
                  "same service conditional multiplicities")
            check({a: mapping[c] for a, c in old["actions"].items()} == fresh["actions"],
                  "same legal physical action successor")
            if old["kind"] == "terminal":
                check(old["terminal_cost"] == fresh["terminal_cost"],
                      "unchanged exact terminal service fee")
            out["node_pairs"].append([old_gid, new_gid])
        check(set(original["roots"]) == set(new["roots"]), "same11 precommitted programs")
        for name, roots in original["roots"].items():
            check(sorted((mapping[g], n) for g, n in roots)
                  == sorted((g, n) for g, n in new["roots"][name]),
                  "same root partition and64-world law:" + name)
        check(set(original["choice_joins"]) == set(new["choice_joins"]),
              "same audit join domain")
        joins = 0
        for episode, table in original["choice_joins"].items():
            check({h: mapping[g] for h, g in table.items()} == new["choice_joins"][episode],
                  "all ordered-history query joins are preserved")
            joins += len(table)
        check(joins == 320 and len(mapping) == 3368
              and new["graph_totals"]["edges"] == original["graph_totals"]["edges"] == 3016,
              "registered full graph cardinalities")
        out.update(nodes=len(mapping), edges=3016, query_world_history_joins=joins,
                   complete=True)
        return mapping
    except BaseException as exc:
        out["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
        raise


def verify_zero_risk_continuations(graph, tick, out):
    """All choice states, not just an observed or currently selected rollout."""
    need(type(graph) is PhaseGraph and graph.record["complete"] is True,
         "complete new constructor-owned graph")
    need(type(out) is dict and not out, "fresh zero-risk continuation prefix")
    out.update(schema="hepta.FIT64.shared-task-zero-risk-continuations.v1",
        complete=False, first_error=None, checks=0, choice_rows=[],
        root_cells=[], terminal_cells_checked=[], flow_calls=0,
        theorem_cost_cap=["525", "4096"], episode_exponent_cap=["31", "32"],
        strict_value_lower=["-1575", "4096"],
        erroneous_emit_upper=["-1", "2"], strict_separation=["473", "4096"],
        single_endpoint_error_bound=["66", str(1 << 96)],
        scalar_shared_parameterized_head_claimed=False)
    def check(ok, rule):
        out["checks"] += 1
        need(ok, rule)
    try:
        nodes, events = graph.nodes, graph.events
        initial = {}
        for name, roots in graph.record["roots"].items():
            coverage = []
            check(len(roots) == 32, "every program retains32 original I0 cells")
            for gid, count in roots:
                row = nodes[gid]
                first = events[row["events"][0]]
                check(first[0] == "I0_prefix_texts" and len(row["events"]) == 3
                      and count == len(row["support"]) == 2,
                      "positive two-world I0 support before any choice")
                key = canonical(first)
                support = frozenset(row["support"])
                check(key not in initial or initial[key] == support,
                      "I0 same public texts induce one common conditional support")
                initial[key] = support
                coverage += row["support"]
            check(len(coverage) == len(set(coverage)) == 64
                  and set(coverage) == set(graph.ids), "one complete same-law program root")
        check(len(initial) == 32, "exact32 raw-I0 cells")
        out["root_cells"] = [{"public_I0_event": key.decode("ascii"),
                              "audit_support": sorted(support), "mass": 2}
                             for key, support in initial.items()]
        choice_policy = {}
        for gid, row in nodes.items():
            tick()
            support = row["support"]
            first_key = canonical(events[row["events"][0]])
            check(first_key in initial and 1 <= len(support) <= 2
                  and len(set(support)) == len(support)
                  and set(support) <= initial[first_key],
                  "every graph support refines a two-world observable I0 cell")
            if row["kind"] == "service":
                seen = []
                for child, count in row["edges"]:
                    check(type(count) is int and count == len(nodes[child]["support"]) > 0,
                          "positive service mass is actual child support")
                    seen += nodes[child]["support"]
                check(len(seen) == len(set(seen)) == len(support)
                      and set(seen) == set(support), "service children partition parent support")
                check(row["duration"] == 1
                      and all(type(p) is int and abs(p) <= phase.Q32 for p in row["held_p"]),
                      "original one-unit bounded-P service")
            elif row["kind"] == "choice":
                state, history = row["state"], tuple(row["state"]["history"])
                n = len(history)
                check(history in phase.HISTORIES and n <= 2
                      and state["t"] == 1 + 3*n
                      and state["paid_mask"] == state["completed_mask"] == 0
                      and state["counts"] == {"encoder": 2+n, "head": 0, "router": 1,
                                              "critic": n, "preference": n}
                      and not any(state["held"]), "all original paid choice boundaries")
                action = 0 if n in (0, 2) else 2 - history[0]
                check(row["legal"][action] is True and str(action) in row["actions"],
                      "full-refine continuation is an original legal action")
                check(row["action_map"][action] ==
                      ("charged_compiled_LR" if n == 0 else
                       "EmitPair" if n == 2 else
                       "RefineRight" if history[0] == 0 else "RefineLeft"),
                      "root charged successor is not the free fixed-LR comparator")
                for child in row["actions"].values():
                    check(nodes[child]["support"] == support,
                          "choice cannot select a hidden-world subset")
                choice_policy[gid] = action
        check(len(choice_policy) == 240, "all240 choices audited")

        memo, visiting, checked_terminals = {}, set(), set()
        def visit(gid):
            if gid in memo:
                return memo[gid]
            tick()
            check(gid not in visiting, "acyclic original service graph")
            visiting.add(gid)
            row, state = nodes[gid], nodes[gid]["state"]
            if row["kind"] == "terminal":
                risks = tuple(Fraction(int(r[0]), int(r[1])) for r in row["risk"])
                cost = Fraction(int(row["terminal_cost"][0]), int(row["terminal_cost"][1]))
                c = state["counts"]
                exact_cost = Fraction(c["encoder"], 32) + Fraction(c["head"], 1024) + Fraction(
                    c["router"] + c["critic"] + c["preference"], 4096)
                check(risks == (0, 0) and len(state["history"]) == 2
                      and state["completed_mask"] == state["paid_mask"] == 3
                      and state["reason"] == "delivered_pair",
                      "both full task outputs are correct on every terminal atom")
                check(cost == exact_cost <= Fraction(525, 4096)
                      and c["encoder"] <= 4 and c["head"] <= 2
                      and c["router"] + c["critic"] <= 3 and c["preference"] <= 2
                      and state["t"] <= 9, "all previous and future fees counted once within caps")
                checked_terminals.add(gid)
                result = (0, cost, state["t"])
            elif row["kind"] == "choice":
                result = visit(row["actions"][str(choice_policy[gid])])
            else:
                children = [visit(c) for c, _ in row["edges"]]
                result = (1 + max(x[0] for x in children),
                          max(x[1] for x in children), max(x[2] for x in children))
            visiting.remove(gid)
            memo[gid] = result
            return result
        for gid, action in choice_policy.items():
            row = nodes[gid]
            n, t = len(row["state"]["history"]), row["state"]["t"]
            remaining, cost, end_t = visit(gid)
            check(remaining == {0: 4, 1: 5, 2: 2}[n]
                  and end_t == t + remaining <= 9,
                  "each full-refine continuation fits its remaining common deadline")
            out["choice_rows"].append({"audit_gid": gid, "history": row["state"]["history"],
                "support_mass": len(row["support"]), "start_t": t,
                "selected_continuation_slot": action, "remaining_services": remaining,
                "end_t": end_t, "maximum_total_terminal_cost": pair(cost)})
        check(Fraction(2, 16) + Fraction(9*3, 32) == Fraction(31, 32) < 1,
              "prefix P0 plus every possible postprefix service")
        check(Fraction(66, 1 << 96) < Fraction(473, 4096),
              "exact outward error bound cannot erase the strict utility separation")
        out["terminal_cells_checked"] = sorted(checked_terminals, key=int)
        out["all_nodes_support_at_most_two"] = len(nodes)
        out["choice_count"] = len(choice_policy)
        out["complete"] = True
        return out
    except BaseException as exc:
        out["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
        raise
