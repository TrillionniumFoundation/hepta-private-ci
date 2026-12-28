"""Fixed full metadata binding and future tap worker; no import-time I/O or CLI."""
from collections import Counter
from dataclasses import dataclass
import io
import json
import struct
import zipfile
from artifact_binding import Pin, digest, one_gzip, read_pinned
from exact_words import Counts, need
from semantic_taps import TAP_NAMES, parse_json, prepare_public, evaluate

EXPECTED = {"worlds": 177, "declared_states": 76984, "selected_states": 10740,
            "old_active": 13165, "root_rows": 5086, "box_rows": 294,
            "old_groups_used": 6455, "old_group_unique_states": 9441,
            "old_member_comparisons": 19036, "expanded_rows": 24416,
            "tap_values": 53700, "public_words": 1239,
            "group_feature_equalities": 14930, "world_uncompressed_bytes": 45033579}

def input_bytes(spec, name, cap):
    item = spec["inputs"][name]
    need(set(item) == {"path", "bytes", "sha256"}, "complete input descriptor")
    return read_pinned(item["path"], Pin(item["bytes"], item["sha256"]), cap)

def archive(raw, count, cap):
    z = zipfile.ZipFile(io.BytesIO(raw))
    infos = z.infolist()
    need(len(infos) == count and len(set(z.namelist())) == count
         and all(not i.is_dir() for i in infos) and sum(i.file_size for i in infos) <= cap,
         "bounded unique archive")
    return z

def checked_world(raw, case, selected, comparisons):
    """Complete length checks also exercised on small synthetic worlds."""
    Pin(case["world"]["bytes"], case["world"]["sha256"]).verify(raw)
    body = one_gzip(raw, 1 << 20)
    value = parse_json(body, numeric_tokens=True)
    n = case["states"]
    need(type(n) is int and n > 0 and type(value) is dict
         and set(value) == {"masks", "public", "raw_laws", "root", "states"}
         and type(value["states"]) is list and type(value["masks"]) is list
         and len(value["states"]) == len(value["masks"]) == n
         and value["root"] == case["root"] == 0
         and value["public"]["id"] == case["public_id"], "complete original world axis")
    need(type(selected) is tuple and selected == tuple(sorted(set(selected)))
         and all(type(i) is int and 0 <= i < n for i in selected), "selected state axis")
    need(set(comparisons) == set(selected), "complete selected comparison axis")
    for state in selected:
        mask = value["masks"][state]
        need(type(mask) is list and len(mask) == 6
             and all(type(x) is bool for x in mask) and any(mask), "complete legal mask")
        for witness, opponent in comparisons[state]:
            need(type(witness) is int and type(opponent) is int and witness != opponent
                 and 0 <= witness < 6 and 0 <= opponent < 6 and mask[witness] and mask[opponent],
                 "both original comparison actions legal")
    return value, len(body)

@dataclass(frozen=True)
class BoundInputs:
    cases: tuple
    selected: tuple
    comparisons: tuple
    active_groups: tuple
    world_archive: bytes
    summary: dict

def bind(spec, checkpoint=None):
    """Bind saved bytes/IDs only; no world decode, features or numeric coefficients."""
    need(type(spec) is dict and spec.get("schema") == "q147-full-tap-inputs-v81"
         and spec.get("expected") == EXPECTED, "fixed full diagnostic specification")
    need(set(spec["inputs"]) == {"preparation_archive", "preparation_retention",
         "base_input_contract", "cases", "world_archive", "original_compiler"}, "closed roles")
    raw = input_bytes(spec, "preparation_archive", 8 << 20)
    need(len(raw) == 7448981 and digest(raw) ==
         "6244df490305fd8d4dfa388a32414fcf933e9daf807191217d1f1a683b1fee54", "original preparation")
    retention = parse_json(input_bytes(spec, "preparation_retention", 1 << 20))
    base = parse_json(input_bytes(spec, "base_input_contract", 1 << 20))["base_input_contract"]
    case_obj = parse_json(input_bytes(spec, "cases", 1 << 20))
    cases = case_obj["cases"]
    need(case_obj["Fresh6_read"] is False and len(cases) == 177
         and len({c["case_id"] for c in cases}) == 177
         and [c["source_group"] for c in cases] == ["old33"]*33+["fresh5_exposed16"]*16+["exposed128"]*128
         and sum(c["states"] for c in cases) == 76984, "complete case partition")
    compiler = input_bytes(spec, "original_compiler", 1 << 16)
    need(digest(compiler) == "d3a0c50efa396369593748a1efd3e5c8fcd9c3b9250c8fa2cc75c37b52b85ce4",
         "original namespace source")
    originals = {x["name"]: x for x in retention["members"]}
    with archive(raw, 373, 35 << 20) as z:
        need(set(z.namelist()) == set(originals), "complete retained set")
        for i, name in enumerate(z.namelist()):
            if checkpoint is not None:
                checkpoint("original_input_bytes", i)
            item = originals[name]
            Pin(item["bytes"], item["sha256"]).verify(z.read(name))
        need(len(base["inputs"]) == base["file_count"] == 335 and base["bytes"] == 32821034,
             "original base contract size")
        for name, item in base["inputs"].items():
            need(all(originals["original/input/"+name][k] == item[k] for k in ("bytes", "sha256")),
                 "all335 original pins")
        with archive(z.read("original/input/common/COMMON_REST.zip"), 8, 4 << 20) as common:
            ids_raw = common.read("original/SHARED_ROW_IDENTITIES.i32le")
            gids_raw = common.read("original/SHARED_NEW_GROUP_IDS.i32le")
            with archive(common.read("original/SHARED_EXACT_CONTRACT.zip"), 7, 4 << 20) as exact:
                old = parse_json(exact.read("OLD_GROUP_CHOICES.json"))
                fresh = parse_json(one_gzip(exact.read("NEW_WITNESSES_BEFORE_LP.private.json.gz"), 8 << 20))
                meta = parse_json(exact.read("CONTRACT.json"))
                common_report = parse_json(exact.read("COMMON_COMPILE_RESULT.json"))
        joint_names = sorted(n for n in z.namelist() if n.startswith("original/input/scientific/JOINT_ROBUST_ROWS_") and n.endswith(".jsonl"))
        new_names = sorted(n for n in z.namelist() if n.startswith("original/input/scientific/NEW_COMPARISON_ROWS_") and n.endswith(".jsonl"))
        need(len(joint_names) == 72 and len(new_names) == 20, "all saved identity pages")
        joint = [parse_json(line) for name in joint_names for line in z.read(name).splitlines()]
        new = [parse_json(line) for name in new_names for line in z.read(name).splitlines()]
    need(len(ids_raw) == 263300 and digest(ids_raw) ==
         "9aa272c6d0e38e082be5684f2c5392a782eb0b64926bc47d83fbd431cf8e7487", "original packed IDs")
    ids = list(struct.iter_unpack("<5i", ids_raw))
    canonical = json.dumps([list(x) for x in ids], separators=(",", ":")).encode()
    need(digest(canonical) == common_report["identities_sha256"] ==
         "cccf1932ad2ff600c29de2f394854c437cda818089aa0db6d77e87da45dc6d78", "canonical identity binding")
    need(len(old) == 8202 and len(fresh) == 4448 and len(joint) == 18251 and len(new) == 5086,
         "all group and row counts")
    sources = [x for x in meta["source_files"] if x["name"] == "compile_same_q147_rows.py"]
    need(len(sources) == 1 and sources[0]["sha256"] == digest(compiler)
         and sources[0]["bytes"] == len(compiler), "original contract source")
    old_axis = [(i, s) for i, case in enumerate(cases[:33]) for s in range(case["states"])]
    old_members = [m for g in old for m in g["members"]]
    need(len(old_axis) == len(old_members) == 13452 and set(old_members) == set(range(13452)),
         "complete old partition")
    fg = {g["group_index"]: g for g in fresh}
    need(len(fg) == 4448 and list(struct.unpack("<4448i", gids_raw)) == [g["group_index"] for g in fresh],
         "complete fresh group axis")
    fm = [tuple(m) for g in fresh for m in g["members"]]
    expected_fm = {(i, s) for i, c in enumerate(cases[33:49]) for s in range(c["states"])}
    need(len(fm) == len(expected_fm) == 7140 and set(fm) == expected_fm, "complete fresh partition")
    groups, selected, comparisons = {}, [set() for _ in cases], [{} for _ in cases]
    def add_state(ordinal, state, w, u):
        need(type(ordinal) is int and 0 <= ordinal < 177 and type(state) is int
             and 0 <= state < cases[ordinal]["states"], "source case/state range")
        selected[ordinal].add(state)
        comparisons[ordinal].setdefault(state, []).append((w, u))
    origins, source_indices, expansion = Counter(), {0: [], 1: []}, 0
    for i, identity in enumerate(ids):
        origin, original_i, gi, w, u = identity
        need(origin in (0, 1), "two original origins")
        group = old[gi] if origin == 0 and 0 <= gi < 8202 else fg[gi] if origin == 1 else None
        need(group is not None and w != u and w in group["legal"] and u in group["legal"]
             and (w in (1, 2, 3) or u in (1, 2, 3)), "original active legal comparison")
        if origin == 1:
            need(w == group["witness"] and u in group["competitors"], "fresh frozen witness")
        need(joint[i]["family"] == "old_original" and joint[i]["source_identity"] == [i, *identity]
             and joint[i]["tau_on_new_strict"] is False, "same inherited row namespace")
        members = tuple(old_axis[m] for m in group["members"]) if origin == 0 else tuple((33+wi, s) for wi, s in group["members"])
        need(members and len(set(members)) == len(members), "all original members")
        groups[(origin, gi)] = members
        for ordinal, state in members:
            add_state(ordinal, state, w, u)
        origins[origin] += 1; source_indices[origin].append(original_i); expansion += len(members)
    need(origins == {0: 8865, 1: 4300} and expansion == 19036 and len(groups) == 6455,
         "all inherited row/member counts")
    for origin, constants, total in ((0, meta["old_constant_row_indices"], 19959),
            (1, [x["row_index"] for x in meta["new_constant_rows"]], 10322)):
        values = source_indices[origin]
        need(values == sorted(set(values)) and not set(values).intersection(constants)
             and set(values).union(constants) == set(range(total)), "complete active/constant partition")
    need(len({m for members in groups.values() for m in members}) == 9441, "all inherited states")
    root_states, strict, constant = set(), 0, 0
    for i, row in enumerate(new):
        ordinal, case, state = row["state"]
        need(type(ordinal) is int and 0 <= ordinal < 177 and cases[ordinal]["case_id"] == case,
             "root case namespace")
        w, u = row["target"], row["opponent"]
        need(type(w) is int and type(u) is int and w in range(6) and u in range(6) and w != u
             and row["strict"] is (w > u), "root action/tie identity")
        terms = 49*(int(w in (1, 2, 3))+int(u in (1, 2, 3)))
        need(row["terms"] == terms and joint[13165+i]["family"] == "new_root"
             and joint[13165+i]["source_identity"] == [i, ordinal, case, state, w, u]
             and joint[13165+i]["tau_on_new_strict"] is row["strict"], "same root identity")
        add_state(ordinal, state, w, u); root_states.add((ordinal, state))
        strict += int(row["strict"]); constant += int(terms == 0)
    need(len(root_states) == 1569 and strict == 2506 and constant == 1336,
         "complete original root roles")
    need(all(selected) and sum(map(len, selected)) == 10740
         and sum(len(m)-1 for m in groups.values())*5 == 14930, "fixed selection and equality counts")
    worlds = input_bytes(spec, "world_archive", 6 << 20)
    need(len(worlds) == 5311128 and digest(worlds) ==
         "4ee81b59db1f7fec8b48be9a5fd8046450b1a5e9561b9fe6108327ec3351db88", "original177 archive")
    with archive(worlds, 1278, 9 << 20) as z:
        for case in cases:
            value = z.read("recovered_inputs/"+case["world"]["name"])
            Pin(case["world"]["bytes"], case["world"]["sha256"]).verify(value)
    summary = dict(EXPECTED, original_base_inputs_verified=335, actual_world_decompressions=0,
                   actual_features=0, original_numeric_coefficients_decoded=0,
                   original_global_budget_evaluated=False, group_constancy_not_yet_computed=True)
    return BoundInputs(tuple(cases), tuple(tuple(sorted(x)) for x in selected),
        tuple({k: tuple(v) for k, v in d.items()} for d in comparisons),
        tuple(sorted(groups.items())), worlds, summary)

def run_full_taps(spec, emit, checkpoint=None):
    """Future authorized science only: fixed input table, no coefficient selection."""
    need(callable(emit), "owned output sink")
    bound = bind(spec, checkpoint)
    count, features, uncompressed = Counts(150000, checkpoint), {}, 0
    with archive(bound.world_archive, 1278, 9 << 20) as z:
        for ordinal, case in enumerate(bound.cases):
            if checkpoint is not None:
                checkpoint("world", ordinal)
            raw = z.read("recovered_inputs/"+case["world"]["name"])
            world, size = checked_world(raw, case, bound.selected[ordinal], bound.comparisons[ordinal])
            uncompressed += size
            need(uncompressed <= 45033579, "fixed cumulative world extent")
            clock, output = prepare_public(world["public"], count), []
            for state in bound.selected[ordinal]:
                values = evaluate(clock, world["states"][state], count)
                features[(ordinal, state)] = values
                output.append({"state": state, "features_exact": [str(x) for x in values]})
            emit("WORLD_%03d_TAPS.json" % ordinal, {"ordinal": ordinal, "case_id": case["case_id"],
                "world_sha256": case["world"]["sha256"],
                "public_words": [format(w, "016x") for w in clock.original_words], "rows": output,
                "features_exclude_raw_laws_and_targets": True})
            count.event("worlds"); del world
    constant = [0]*5
    for key, members in bound.active_groups:
        flags, first = [True]*5, features[members[0]]
        for member in members[1:]:
            for j in range(5):
                flags[j] = (features[member][j] == first[j]) and flags[j]
                count.event("group_feature_equalities")
        for j in range(5):
            constant[j] += int(flags[j])
    need(count.values.get("worlds") == 177 and count.values.get("states") == 10740
         and count.values.get("tap_values") == 53700 and count.values.get("public_words") == 1239
         and count.values.get("group_feature_equalities") == 14930 and uncompressed == 45033579,
         "complete fixed full-table counts")
    need(count.values["exact_operations"] <= 130119
         and count.values.get("history_records", 0) <= 64440
         and count.values.get("schedule_additions", 0) <= 64440, "source-derived operation bounds")
    result = {"counts": dict(count.values), "world_uncompressed_bytes": uncompressed,
              "constant_group_counts": dict(zip(TAP_NAMES, constant)), "inherited_groups": 6455,
              "new_coefficients_or_candidates": 0, "model_or_rank_or_LP": 0,
              "original_global_budget_evaluated": False, "model_quality_or_NDU_qualified": False}
    emit("FULL_TAP_SUMMARY.json", result)
    return result
