"""Original fixed namespaces, transported as separately pinned raw members.
This is a new binder; the old whole-archive binder is not claimed to run here.
"""
from collections import Counter
from dataclasses import dataclass
import gzip
import hashlib
import json
import struct
from fkeep_core import need

@dataclass(frozen=True)
class Bound:
    cases: tuple
    selected: tuple
    comparisons: tuple
    active_groups: tuple
    summary: dict

def bind(z):
    def obj(name): return json.loads(z.read(name))
    case_obj = obj("compact/CASES_FROZEN.json")
    cases = case_obj["cases"]
    need(case_obj["Fresh6_read"] is False and len(cases) == 177
         and len({c["case_id"] for c in cases}) == 177
         and [c["source_group"] for c in cases] == ["old33"]*33+["fresh5_exposed16"]*16+["exposed128"]*128
         and sum(c["states"] for c in cases) == 76984, "same exposed177 partition; no Fresh6")
    meta, common = obj("compact/CONTRACT.json"), obj("compact/COMMON_COMPILE_RESULT.json")
    raw, gids = z.read("compact/SHARED_ROW_IDENTITIES.i32le"), z.read("compact/SHARED_NEW_GROUP_IDS.i32le")
    need(len(raw) == 263300 and hashlib.sha256(raw).hexdigest() ==
         "9aa272c6d0e38e082be5684f2c5392a782eb0b64926bc47d83fbd431cf8e7487", "same original packed IDs")
    ids = list(struct.iter_unpack("<5i", raw))
    need(hashlib.sha256(json.dumps([list(x) for x in ids], separators=(",", ":")).encode()).hexdigest() ==
         common["identities_sha256"] == "cccf1932ad2ff600c29de2f394854c437cda818089aa0db6d77e87da45dc6d78", "same canonical IDs")
    old = obj("compact/OLD_GROUP_CHOICES.json")
    fresh = json.loads(gzip.decompress(z.read("compact/NEW_WITNESSES_BEFORE_LP.private.json.gz")))
    need(len(old) == 8202 and len(fresh) == 4448, "all original groups")
    old_axis = [(i, s) for i, c in enumerate(cases[:33]) for s in range(c["states"])]
    om = [m for g in old for m in g["members"]]
    need(len(old_axis) == len(om) == 13452 and set(om) == set(range(13452)), "complete old partition")
    fg = {g["group_index"]: g for g in fresh}
    need(len(fg) == 4448 and list(struct.unpack("<4448i", gids)) == [g["group_index"] for g in fresh], "same fresh group order")
    fm = [tuple(m) for g in fresh for m in g["members"]]
    need(len(fm) == 7140 and set(fm) == {(i, s) for i, c in enumerate(cases[33:49]) for s in range(c["states"])}, "complete fresh partition")
    prefix = "original/input/scientific/"
    jn = sorted(n for n in z.namelist() if n.startswith(prefix+"JOINT_ROBUST_ROWS_") and n.endswith(".jsonl"))
    nn = sorted(n for n in z.namelist() if n.startswith(prefix+"NEW_COMPARISON_ROWS_") and n.endswith(".jsonl"))
    need(len(jn) == 72 and len(nn) == 20, "all original metadata pages")
    joint = [json.loads(v) for n in jn for v in z.read(n).splitlines()]
    new = [json.loads(v) for n in nn for v in z.read(n).splitlines()]
    need(len(joint) == 18251 and len(new) == 5086, "complete original row counts")
    groups, selected, comparisons = {}, [set() for _ in cases], [{} for _ in cases]
    def add(ordinal, state, w, u):
        need(type(ordinal) is int and 0 <= ordinal < 177 and type(state) is int and 0 <= state < cases[ordinal]["states"], "source world/state axis")
        selected[ordinal].add(state)
        comparisons[ordinal].setdefault(state, []).append((w, u))
    origins, source_indices, expanded = Counter(), {0: [], 1: []}, 0
    for i, identity in enumerate(ids):
        origin, source_i, gi, w, u = identity
        need(origin in (0, 1), "two original origins")
        group = old[gi] if origin == 0 and 0 <= gi < 8202 else fg.get(gi) if origin == 1 else None
        need(group is not None and w != u and w in group["legal"] and u in group["legal"]
             and (w in (1, 2, 3) or u in (1, 2, 3)), "original active actions")
        if origin == 1: need(w == group["witness"] and u in group["competitors"], "same frozen fresh witness")
        need(joint[i]["family"] == "old_original" and joint[i]["source_identity"] == [i, *identity]
             and joint[i]["tau_on_new_strict"] is False, "same inherited namespace")
        members = tuple(old_axis[m] for m in group["members"]) if origin == 0 else tuple((33+wi, s) for wi, s in group["members"])
        need(members and len(set(members)) == len(members), "all original members")
        groups[(origin, gi)] = members
        for ordinal, state in members: add(ordinal, state, w, u)
        origins[origin] += 1; source_indices[origin].append(source_i); expanded += len(members)
    need(origins == {0: 8865, 1: 4300} and expanded == 19036 and len(groups) == 6455, "all inherited groups and comparisons")
    for origin, constants, total in ((0, meta["old_constant_row_indices"], 19959), (1, [x["row_index"] for x in meta["new_constant_rows"]], 10322)):
        values = source_indices[origin]
        need(values == sorted(set(values)) and not set(values).intersection(constants)
             and set(values).union(constants) == set(range(total)), "original active/constant partition")
    need(len({m for members in groups.values() for m in members}) == 9441, "all inherited unique states")
    roots, strict, constant = set(), 0, 0
    for i, row in enumerate(new):
        ordinal, case, state = row["state"]
        need(type(ordinal) is int and 0 <= ordinal < 177 and cases[ordinal]["case_id"] == case, "root namespace")
        w, u = row["target"], row["opponent"]
        need(type(w) is int and type(u) is int and 0 <= w < 6 and 0 <= u < 6 and w != u
             and row["strict"] is (w > u), "original root tie direction")
        terms = 49*(int(w in (1, 2, 3))+int(u in (1, 2, 3)))
        need(row["terms"] == terms and joint[13165+i]["family"] == "new_root"
             and joint[13165+i]["source_identity"] == [i, ordinal, case, state, w, u]
             and joint[13165+i]["tau_on_new_strict"] is row["strict"], "same root identity")
        add(ordinal, state, w, u); roots.add((ordinal, state)); strict += int(row["strict"]); constant += int(terms == 0)
    need(len(roots) == 1569 and strict == 2506 and constant == 1336 and all(selected)
         and sum(map(len, selected)) == 10740, "same full root and selected axes")
    return Bound(tuple(cases), tuple(tuple(sorted(v)) for v in selected),
        tuple({k: tuple(v) for k, v in d.items()} for d in comparisons), tuple(sorted(groups.items())),
        {"worlds": 177, "selected_states": 10740, "declared_states": 76984,
         "new_world_feature_or_model_calls": 0, "legal_pairs_inherited_from_actual_V82": True})
