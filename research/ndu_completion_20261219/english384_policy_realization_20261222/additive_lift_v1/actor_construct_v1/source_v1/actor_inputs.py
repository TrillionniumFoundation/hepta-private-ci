"""Admit only the fixed public table/graph. IDs remain audit metadata."""
import json
from english_pair_math import Q24, canonical, need, pin
from common_clock_reference import HISTORIES
from task_cpu600_frames import IndexedArchive

SELECTED = ("COMMON_CLOCK_GRAPH.json", "SHARED_PUBLIC_POLICY.json",
            "TASK_HEAD_left.json", "TASK_HEAD_right.json", "OUTPUT_MANIFEST.json")


def load_originals(raw, contract, tick, work):
    archive = IndexedArchive(raw, contract["logical_inventory"], 16 << 20,
                             32 << 20, tick, work)
    decoded = {}
    observed = {}
    for name in SELECTED:
        member = archive.read(name)
        observed[name] = pin(member)
        decoded[name] = json.loads(member)
    need(set(archive.reads) == set(SELECTED), "fixed five logical reads only")
    manifest = decoded["OUTPUT_MANIFEST.json"]
    need(manifest["application_passed_before_final_readback"] is True
         and manifest["incomplete_names"] == []
         and all(manifest["members"][name] == observed[name]
                 for name in SELECTED if name != "OUTPUT_MANIFEST.json"),
         "retained complete original manifest joins every selected member")
    return decoded, {"physical_archive_verified": True, "indexed_members": 25,
                     "expanded": observed, "unexpanded_members_not_recomputed": 20}


def admit(original, geometry, tick):
    graph = original["COMMON_CLOCK_GRAPH.json"]
    policy = original["SHARED_PUBLIC_POLICY.json"]
    need(graph["complete"] is True and graph["first_error"] is None
         and policy["complete"] is True and policy["first_error"] is None,
         "accepted complete originals")
    need(policy["unique_public_keys"] == 240 and len(policy["rows"]) == 240
         and len(geometry["rows"]) == 240 and geometry["complete"] is True,
         "original ordered 240-key table")
    need(geometry["unique_left_features"] == 48
         and geometry["unique_right_features"] == 48
         and len(geometry["groups"]) == 5, "fixed geometry dimensions")
    groups = {row["id"]: row for row in geometry["groups"]}
    need(set(groups) == set(range(5)), "five exact control/mask groups")
    left, right, key_seen, rows = {}, {}, set(), []
    world_p = {}
    choices = {}
    need(len(graph["nodes"]) == 3368, "fixed retained graph node count")
    for gid, node in graph["nodes"].items():
        tick()
        if node["program"] != "queried":
            continue
        state = node["state"]
        history, p = tuple(state["history"]), tuple(state["true_p"])
        need(history in HISTORIES and len(p) == 2, "retained true-P fields")
        for world in node["support"]:
            table = world_p.setdefault(world, {})
            need(history not in table or table[history] == p,
                 "one retained true-P value per world/history")
            table[history] = p
        if node["kind"] == "choice":
            choices[gid] = node
    need(set(policy["by_gid"]) == set(choices), "full admitted choice domain")
    for index, (saved, geo) in enumerate(zip(policy["rows"], geometry["rows"])):
        tick()
        key = saved["canonical_public_key"]
        x, legal = json.loads(key)
        target, gid = saved["selected_slot"], saved["audit_new_gid"]
        need(canonical([x, legal]).decode("ascii") == key and key not in key_seen,
             "exact unique complete public key")
        key_seen.add(key)
        need(len(x) == 800 and all(type(v) is int and abs(v) <= Q24 for v in x)
             and len(legal) == 4 and all(type(v) is bool for v in legal)
             and legal[3] and type(target) is int and 0 <= target < 4 and legal[target],
             "public 800 Q24, physical menu and legal target")
        node = choices[gid]
        need(node["query_input_q24"] == x and node["legal"] == legal
             and policy["by_gid"][gid] == target, "retained representative join")
        need(geo["index"] == index and geo["gid"] == gid
             and geo["selected_slot"] == target and geo["legal"] == legal
             and geo["public_key_sha256"] == pin(key.encode("ascii"))["sha256"],
             "exact geometry/table order and target")
        li, ri, ci = geo["left_id"], geo["right_id"], geo["control_group"]
        for table, identity, vector in ((left, li, x[:384]), (right, ri, x[384:768])):
            need(type(identity) is int and 0 <= identity < 48, "bounded audit index")
            need(identity not in table or table[identity] == vector,
                 "audit index denotes one complete public vector")
            table[identity] = vector
        need(ci in groups and groups[ci]["controls"] == x[768:]
             and groups[ci]["legal"] == legal and index in groups[ci]["row_indices"],
             "control group is complete public control plus mask")
        tables = [world_p[world] for world in node["support"]]
        need(tables and all(set(t) == set(HISTORIES) for t in tables)
             and all(t[tuple(node["state"]["history"])] == tuple(node["state"]["true_p"])
                     for t in tables),
             "retained P agrees at the actual selected history")
        rows.append({"x": x, "legal": legal, "target": target, "ids": [li, ri, ci],
                     "gid": gid, "key_sha256": geo["public_key_sha256"],
                     "state": node["state"], "p_table": tables[0]})
    need(set(left) == set(right) == set(range(48)), "complete side dictionaries")
    need(len({tuple(v) for v in left.values()}) == 48
         and len({tuple(v) for v in right.values()}) == 48,
         "no audit-ID feature splitting")
    need(sorted(i for group in groups.values() for i in group["row_indices"])
         == list(range(240)), "control groups partition all original rows")
    target_by_key = {r["canonical_public_key"]: r["selected_slot"] for r in policy["rows"]}
    for gid, node in choices.items():
        key = canonical([node["query_input_q24"], node["legal"]]).decode("ascii")
        need(key in target_by_key and target_by_key[key] == policy["by_gid"][gid],
             "same target for every occurrence of each shared public key")
    fields = ("encoder_digest", "tokenizer_digest", "normalizer_digest",
              "quantization_digest", "preprocessing_digest", "adapter_digest")
    heads = [original["TASK_HEAD_left.json"], original["TASK_HEAD_right.json"]]
    identity = {name: heads[0][name] for name in fields}
    need(all({name: h[name] for name in fields} == identity for h in heads)
         and all(type(v) is str and len(v) == 64 and int(v, 16) != 0
                 for v in identity.values()), "original six encoder identity fields")
    matrices = [[left[i] for i in range(48)], [right[i] for i in range(48)],
                [groups[i]["controls"] + [Q24] for i in range(5)]]
    report = {"rows": 240, "choice_occurrences": len(choices), "left": 48,
              "right": 48, "control_groups": 5, "physical_mask_unchanged": True,
              "training_ids_used_as_inference_features": False,
              "graph_rebuilds": 0, "flow_calls": 0, "teacher_calls": 0,
              "ordered_keys": [r["key_sha256"] for r in rows],
              "target_slots": [r["target"] for r in rows], "identity": identity}
    return rows, matrices, identity, report
