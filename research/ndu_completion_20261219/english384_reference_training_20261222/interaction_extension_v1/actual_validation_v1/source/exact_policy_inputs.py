"""Join the accepted unrestricted old policy to original inputs and Root88 fixture."""
import json
import math

from english_pair_math import Q24, canonical, need, pin

PROFILE = "hepta.english384.common-clock-compiled-root.v1"
KEY_SCHEMA = "hepta.fit64.queried-native-slot-table.v1"
ROOT_ACTIONS = ("charged_compiled_LR", "RefineLeft", "RefineRight", "Abstain")
CHILD_ACTIONS = ("EmitPair", "RefineLeft", "RefineRight", "Abstain")
CAPS = {"graph_nodes": 3368, "support_words": 262144, "feature_words": 518400, "fixture_rows": 88,
        "registry_keys": 240, "canonical_key_bytes": 4 << 20,
        "structural_nodes": 3368, "structural_edges": 3016,
        "selected_nodes": 3368, "selected_edges": 3016, "witness_nodes": 4096}


def charge(work, name, amount=1):
    need(type(amount) is int and amount >= 0, "bounded source-join increment")
    proposed = work.get(name, 0) + amount
    need(proposed <= CAPS[name], "fixed source-join cap:" + name)
    work[name] = proposed


def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate original public-key field")
        result[key] = value
    return result


def fraction(raw):
    need(type(raw) is list and len(raw) == 2 and all(
        type(x) is str and 1 <= len(x) <= 2500 for x in raw), "bounded saved rational")
    n, d = map(int, raw)
    need(d > 0 and math.gcd(n, d) == 1 and str(n) == raw[0] and str(d) == raw[1]
         and max(abs(n).bit_length(), d.bit_length()) <= 8192,
         "canonical saved rational")
    return n, d


def public_key(x, mask, work):
    need(type(x) is list and len(x) == 800
         and all(type(v) is int and abs(v) <= Q24 for v in x),
         "all original800 bounded Q24 words")
    charge(work, "feature_words", 800)
    need(type(mask) is list and len(mask) == 4 and all(type(v) is bool for v in mask)
         and mask[3], "same original four-slot mask and abstain")
    return canonical({"schema": KEY_SCHEMA, "query_input_q24": x, "legal": mask}).decode("ascii")


def derive_rows(graph, policy, fixture, *, original_input_pins, expected_keys, tick, out):
    """Read saved adjacency only: no state transition, head, flow or rollout call."""
    need(type(out) is dict and not out, "fresh source-join evidence")
    out.update(schema="hepta.fit64.single-cross-input-join.v1", complete=False,
               stage="admission", work={}, first_error=None)
    work = out["work"]
    try:
        tick()
        need(graph.get("schema") == "hepta.english384.common-clock-phase-graph.v1"
             and graph.get("complete") is True and graph.get("profile") == PROFILE
             and graph.get("root_denominator") == 64, "original complete uniform FIT64 graph")
        need(policy.get("schema") == "hepta.fit64.ep11.single-law-risk-oracle-adapter.v1"
             and policy.get("scope") == "EP11" and policy.get("program") == "queried"
             and policy.get("complete") is True and policy.get("stage") == "returned"
             and policy.get("first_error") is None
             and policy.get("oracle_complete") is True
             and policy.get("oracle_status") == "optimal_value_enclosed"
             and policy.get("budget_error_mass") == [10, 11]
             and policy.get("original_world_mass") == 64
             and policy.get("deterministic_only") is True
             and policy.get("multi_law_solver") is False,
             "accepted complete unrestricted old single-law policy")
        need(type(fixture) is dict and fixture.get("schema") ==
             "hepta.fit64.old-policy-cross-validation-inputs.v1"
             and fixture.get("primary_keys") == 88
             and fixture["original_graph"]["pin"] ==
                 original_input_pins["COMMON_CLOCK_GRAPH.json"]
             and fixture["original_policy"]["schema"] == policy["schema"],
             "whole-pinned Root old-policy fixture and original graph")
        oracle, selected = policy["oracle_result"], policy["oracle_result"]["selected_policy"]
        need(oracle["complete"] is True and oracle["scope"] == "EP11"
             and oracle["status"] == policy["oracle_status"]
             and oracle["deterministic_only"] is True and oracle["multi_law_solver"] is False
             and type(selected) is dict, "saved deterministic EP11 policy")
        law = json.loads(oracle["law_identity"], object_pairs_hook=unique)
        need(law == {"scope": "EP11", "law": "original_uniform_FIT64",
            "graph": original_input_pins["COMMON_CLOCK_GRAPH.json"]["sha256"],
            "teacher": original_input_pins["COMMON_CLOCK_TEACHER.json"]["sha256"],
            "public_key": "exact800Q24+legal4"}, "same original source-bound law")
        mass = selected["root_error_mass"]
        need(type(mass) is list and len(mass) == 2 and all(
            type(mass[j]) is int and 0 <= mass[j] <= (10, 11)[j] for j in (0, 1)),
             "saved exact two-risk masses")
        for j in (0, 1):
            n, d = fraction(selected["root_conditional_risk"][j])
            need(n * 64 == mass[j] * d, "saved risk mass /64")
        gain = policy["gain_vs_free_cheap_EP11"]
        need(policy["strict_positive_lift_witness"] is True and fraction(gain[0])[0] > 0,
             "prior accepted finite-law table lower is positive")
        nodes = graph["nodes"]
        need(type(nodes) is dict and len(nodes) == 3368
             and graph["graph_totals"]["nodes"] == 3368
             and graph["graph_totals"]["edges"] == 3016, "original fixed graph inventory")
        keys, edges_total = {}, 0
        for index, (gid, row) in enumerate(nodes.items()):
            if index % 64 == 0:
                tick()
            charge(work, "graph_nodes")
            support = row["support"]
            need(type(gid) is str and row["id"] == gid and row["complete"] is True
                 and type(support) is list and 0 < len(support) <= 64
                 and all(type(e) is str and 0 < len(e) <= 128 for e in support)
                 and len(set(support)) == len(support), "original bounded node identity/support")
            charge(work, "support_words", len(support))
            edges_total += len(row["actions"]) if row["kind"] == "choice" else len(row["edges"])
            if row["kind"] != "choice":
                continue
            raw = public_key(row["query_input_q24"], row["legal"], work)
            need(row["program"] == "queried" and type(row["state"]["history"]) is list
                 and tuple(row["action_map"]) ==
                     (ROOT_ACTIONS if not row["state"]["history"] else CHILD_ACTIONS)
                 and set(row["actions"]) == {str(a) for a in range(4) if row["legal"][a]},
                 "original semantic slot map and full native menu")
            keys[gid] = raw
        need(edges_total == 3016 and len(set(keys.values())) == 240,
             "complete original edges and public-key domain")
        roots = graph["roots"]["queried"]
        need(type(roots) is list and 0 < len(roots) <= 64, "original positive root partition")
        root_worlds, root_gids = set(), []
        for gid, count in roots:
            support = set(nodes[gid]["support"])
            need(gid not in root_gids and nodes[gid]["program"] == "queried"
                 and type(count) is int and count == len(support) and count > 0
                 and not root_worlds.intersection(support), "same-law root count/partition")
            root_worlds.update(support)
            root_gids.append(gid)
        need(len(root_worlds) == 64, "all64 original root atoms")
        structural, choice_gids, todo = set(), set(), list(root_gids)
        while todo:
            gid = todo.pop()
            if gid in structural:
                continue
            charge(work, "structural_nodes")
            structural.add(gid)
            if len(structural) % 64 == 0:
                tick()
            row = nodes[gid]
            need(row["program"] == "queried", "original structural graph stays in queried")
            if row["kind"] == "choice":
                choice_gids.add(gid)
                children = list(row["actions"].values())
            else:
                need(row["kind"] in ("service", "terminal"), "saved service or terminal node")
                children = [child for child, _ in row["edges"]]
            charge(work, "structural_edges", len(children))
            need(all(child in nodes for child in children), "original structural edges")
            todo.extend(children)
        registry, canonical_ids, by_id = oracle["policy_key_registry"], {}, {}
        need(type(registry) is list and len(registry) ==
             fixture["context"]["policy_registry_public_keys"] == 240,
             "complete old original240 public-key registry")
        for item in registry:
            charge(work, "registry_keys")
            key_id, raw = item["key_id"], item["canonical_public_key"]
            need(type(key_id) is int and 0 <= key_id < len(registry) and key_id not in by_id
                 and type(raw) is str and 0 < len(raw) <= 16384 and raw not in canonical_ids,
                 "distinct exact original key identity")
            charge(work, "canonical_key_bytes", len(raw.encode("ascii")))
            public = json.loads(raw, object_pairs_hook=unique)
            need(type(public) is dict and set(public) == {"schema", "query_input_q24", "legal"}
                 and public["schema"] == KEY_SCHEMA
                 and public_key(public["query_input_q24"], public["legal"], work) == raw,
                 "full canonical native input; audit number is never a feature")
            allowed = [str(a) for a in range(4) if public["legal"][a]]
            need(item["globally_legal_actions"] == allowed,
                 "unrestricted native menu equals original physical mask")
            canonical_ids[raw], by_id[key_id] = key_id, public
        need(set(by_id) == set(range(len(registry)))
             and set(canonical_ids) == {keys[g] for g in choice_gids},
             "registry is the complete original structural key set")
        table = {}
        for key_id, action in selected["by_key_id"]:
            need(type(key_id) is int and key_id in by_id and key_id not in table
                 and type(action) is str and action in ("0", "1", "2", "3")
                 and by_id[key_id]["legal"][int(action)], "one legal slot for each original key")
            table[key_id] = action
        by_gid = selected["by_choice_gid"]
        need(set(table) == set(by_id) and type(by_gid) is dict and set(by_gid) == choice_gids,
             "complete returned keyed and occurrence tables")
        for gid in choice_gids:
            action = table[canonical_ids[keys[gid]]]
            need(by_gid[gid] == action and action in nodes[gid]["actions"],
                 "native slot shared at each identical public key")
        out["stage"] = "saved_selected_adjacency"
        witness, seen, terminal_worlds = selected["nodes"], set(), set()
        need(type(witness) is dict and len(witness) ==
             fixture["context"]["full_accepted_witness_nodes"] == 485,
             "same complete accepted old policy witness")
        todo = list(root_gids)
        while todo:
            gid = todo.pop()
            if gid in seen:
                continue
            charge(work, "selected_nodes")
            seen.add(gid)
            if len(seen) % 64 == 0:
                tick()
            row, observed = nodes[gid], witness[gid]
            support = set(row["support"])
            need(observed["active"] is True and observed["mass"] == len(support)
                 and observed["kind"] == row["kind"] and observed["node"] == gid,
                 "same positive-mass saved witness node")
            if row["kind"] == "choice":
                action = by_gid[gid]
                need(observed["selected_action"] == action, "witness/table selected slot")
                children = [row["actions"][action]]
                need(set(nodes[children[0]]["support"]) == support,
                     "choice preserves the complete current cell")
            else:
                children, covered = [], set()
                for child, count in row["edges"]:
                    members = set(nodes[child]["support"])
                    need(type(count) is int and count == len(members) and count > 0
                         and not covered.intersection(members), "service child support/count partition")
                    covered.update(members)
                    children.append(child)
                if row["kind"] == "service":
                    need(covered == support, "same complete saved service partition")
                else:
                    need(row["kind"] == "terminal" and not children
                         and not terminal_worlds.intersection(support), "one terminal per world")
                    terminal_worlds.update(support)
            charge(work, "selected_edges", len(children))
            need(all(c in nodes for c in children), "existing selected edges only")
            todo.extend(children)
        supplied = set()
        for gid, row in witness.items():
            charge(work, "witness_nodes")
            if gid in nodes and row["active"] is True:
                supplied.add(gid)
        need(supplied == seen and terminal_worlds == root_worlds,
             "saved witness is the entire selected closure and all64 terminal worlds")
        primary, active_gids = {}, {}
        for gid in sorted(seen):
            if gid not in keys:
                continue
            raw, action = keys[gid], int(by_gid[gid])
            key_id = canonical_ids[raw]
            public = by_id[key_id]
            need(raw not in primary or primary[raw]["target_native_slot"] == action,
                 "same active input has one native target")
            primary[raw] = {"canonical_public_key": raw,
                "query_input_q24": public["query_input_q24"], "legal": public["legal"],
                "target_native_slot": action, "audit_key_id": key_id}
            active_gids.setdefault(str(key_id), []).append(gid)
        need(type(expected_keys) is int and len(primary) == expected_keys == 88,
             "source-bound exact88 active public keys")
        need(fixture["prior_risk_mass"] == mass == [10, 11]
             and fixture["prior_value"] == selected["value_enclosure"]
             and fixture["prior_gain"] == gain,
             "same accepted old risk/value/gain evidence")
        fixed_rows = fixture["rows"]
        need(type(fixed_rows) is list and len(fixed_rows) == 88,
             "complete Root88 source-bound fixture")
        fixture_ids, fixture_gids = set(), set()
        for fixed in fixed_rows:
            charge(work, "fixture_rows")
            need(type(fixed) is dict and set(fixed) == {
                "key_id", "query_input_q24", "legal", "desired_slot",
                "audit_original_choice_gid", "audit_action_map", "audit_selected_meaning"},
                "exact Root public fixture row")
            key_id, gid, action = (fixed["key_id"], fixed["audit_original_choice_gid"],
                                   fixed["desired_slot"])
            need(type(key_id) is int and key_id in by_id and key_id not in fixture_ids
                 and type(gid) is str and gid in seen and gid in keys
                 and gid not in fixture_gids and type(action) is int
                 and 0 <= action < 4, "distinct Root fixture audit bindings")
            raw = public_key(fixed["query_input_q24"], fixed["legal"], work)
            need(raw == keys[gid] and raw in primary
                 and canonical_ids[raw] == key_id
                 and primary[raw]["target_native_slot"] == action
                 and int(by_gid[gid]) == action
                 and fixed["audit_action_map"] == nodes[gid]["action_map"]
                 and fixed["audit_selected_meaning"] ==
                     nodes[gid]["action_map"][action],
                 "Root fixture equals actual original selected input/mask/slot")
            fixture_ids.add(key_id)
            fixture_gids.add(gid)
        need(fixture_gids == {gid for gid in seen if gid in keys}
             and fixture_ids == {row["audit_key_id"] for row in primary.values()},
             "fixture covers the entire old reachable choice closure")
        result = sorted(primary.values(), key=lambda row: row["audit_key_id"])
        out.update(complete=True, stage="complete", primary_keys=88,
            active_choice_gids=active_gids, structural_choice_nodes=len(choice_gids),
            selected_original_nodes=len(seen), terminal_world_mass=64,
            root_risk_mass=mass, prior_gain_vs_free_cheap_EP11=gain,
            prior_value_enclosure=selected["value_enclosure"],
            prior_exact_optimal_policy_proved=oracle["exact_optimal_policy_proved"],
            accepted_policy_kind="unrestricted_single_law",
            fixture_rows_verified=88, fixture_join_complete=True,
            new_policy_evaluations=0,
            new_transition_executions=0, new_flows=0, new_teacher_calls=0,
            full_key_order_sha256=pin(canonical(
                [row["canonical_public_key"] for row in result]))["sha256"],
            original_audit_gid_not_a_runtime_feature=True,
            private_labels_not_runtime_features=True)
        return result
    except BaseException as exc:
        out["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000],
                              "stage": out["stage"]}
        raise
