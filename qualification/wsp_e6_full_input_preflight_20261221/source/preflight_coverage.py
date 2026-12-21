"""Phase A: actual saved target/contract coverage, without same-call H48 inference."""
import gzip
import hashlib
import io
import json
import struct
import time
import zipfile
from collections import Counter
from fractions import Fraction
from pathlib import Path, PurePosixPath
from decision_groups import require


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def checked(path, expected):
    raw = Path(path).read_bytes()
    require(len(raw) == expected["bytes"] and digest(raw) == expected["sha256"], "complete input pin: " + str(path))
    return raw


def save(output, name, obj):
    raw = encode(obj)
    if name.endswith(".gz"):
        raw = gzip.compress(raw, mtime=0)
    with (output / name).open("xb") as stream:
        stream.write(raw)
    return {"name": name, "bytes": len(raw), "sha256": digest(raw)}


def run(protocol, output):
    started, cpu = time.monotonic(), time.process_time()
    count = Counter()
    pins = protocol["local_inputs"]
    rawinputs = {name: checked(p["path"], p) for name, p in pins.items()}
    frozen = zipfile.ZipFile(io.BytesIO(rawinputs["frozen_worlds"]))
    binding = json.loads(rawinputs["original_preparation_binding"])
    inventory = {r["name"]: r for r in binding["inventory"]}
    require(len(inventory) == len(frozen.namelist()) == 414 and set(inventory) == set(frozen.namelist()), "all original414 member identities")
    require(binding["bundle"]["sha256"] == pins["frozen_worlds"]["sha256"], "same original bundle despite venue path relocation")
    for name, pin in inventory.items():
        pp = PurePosixPath(name)
        require(not pp.is_absolute() and ".." not in pp.parts and "fresh6" not in name.lower(), "fixed already exposed support only")
        raw = frozen.read(name)
        require(len(raw) == pin["bytes"] and digest(raw) == pin["sha256"], "original full member " + name)
        count["original_members_byte_verified"] += 1
    def obj(name):
        raw = frozen.read(name)
        return json.loads(gzip.decompress(raw) if name.endswith(".gz") else raw)
    cases = obj("CASES_FROZEN.json")["cases"]
    require(len(cases) == 177 and sum(c["states"] for c in cases) == 76984, "fixed177 extent")
    oldgroups = obj("retained_gates/OLD_GROUP_CHOICES.json")
    oldselected = obj("retained_gates/OLD_SELECTED_TARGET.json")["selected"]
    newgroups = obj("retained_gates/NEW_WITNESSES_BEFORE_LP.private.json.gz")
    newselected = obj("retained_gates/NEW_FIXED_TARGET.private.json")["selected"]
    oldmap, newmap, forced, required = {}, {}, {}, {}
    for g in oldgroups:
        for i in g["members"]:
            require(i not in oldmap, "old membership unique")
            oldmap[i] = g
    for g in newgroups:
        for wi, state in g["members"]:
            require((wi, state) not in newmap, "new membership unique")
            newmap[wi, state] = g
    require(len(oldgroups) == 8202 and len(oldmap) == 13452 and len(newgroups) == 4448 and len(newmap) == 7140, "original group extents")
    protected = {int(g): int(a) for g, a in oldselected["protected_group_winners"]}
    for group in newselected["required_groups"]:
        require(len(group["required_actions"]) == 1, "single original forced action")
        forced[group["group_index"]] = group["required_actions"][0]
    require(len(forced) == 5 and (oldselected["group"], oldselected["action"]) == (136, 5), "same original strict goals")
    repair = json.loads(gzip.decompress(rawinputs["repair_rows"]))
    unsafe = {(r["case_id"], r["state"]): r for r in repair}
    require(len(repair) == len(unsafe) == 227, "frozen227 requirements")
    science = Path(protocol["occupancy_root"])
    occupancy_result = json.loads(rawinputs["occupancy_result"])
    require(occupancy_result["scientific_completed"] and occupancy_result["exact_Bellman_local_flow_and_root_identities_passed"], "completed exact attribution")
    artpins = {x["path"]: x for x in occupancy_result["completed_artifacts"]}
    allrows, case_reports, readpins = [], [], []
    offset, negatives, seenunsafe = 0, Counter(), set()
    for ordinal, case in enumerate(cases):
        prefix = "cases/%03d_%s/" % (ordinal, case["case_id"])
        laws = []
        for law in ("independent", "learned"):
            name = prefix + law + "_ALL_STATE_ATTRIBUTION.json.gz"
            pin = artpins[name]
            raw = checked(science / name, pin)
            readpins.append(dict(pin, path=str(science / name), original_path=name))
            x = json.loads(gzip.decompress(raw))
            require(len(x["rows"]) == case["states"] and x["summary"]["case_id"] == case["case_id"], "same attribution axis")
            laws.append(x["rows"])
        world = obj(case["world"]["name"])
        require(len(world["masks"]) == len(world["states"]) == case["states"], "same world axis")
        cc = Counter()
        for state, (a, b, mask) in enumerate(zip(*laws, world["masks"], strict=True)):
            require(a["state"] == b["state"] == state and a["old_action"] == b["old_action"] and a["new_action"] == b["new_action"], "saved actions independent of law")
            require(len(mask) == 6 and all(type(v) is bool for v in mask), "original legal mask")
            old, current = a["old_action"], a["new_action"]
            require(mask[old] and mask[current], "both original saved actions legal")
            badlaws = [law for law, r in zip(("independent", "learned"), (a, b)) if Fraction(r["advantage_exact"]) < 0]
            count["saved_advantage_fraction_parses"] += 2
            key = case["case_id"], state
            require(bool(badlaws) == (key in unsafe), "complete227 union from all saved advantages")
            if badlaws:
                r = unsafe[key]
                require(r["negative_laws"] == badlaws and r["old_action"] == old and r["current_e6_action"] == current, "exact frozen bad-action binding")
                seenunsafe.add(key)
            negatives.update(badlaws)
            target = old if badlaws else current
            allowed, forced_action, groupid = [i for i, flag in enumerate(mask) if flag], None, None
            if ordinal < 33:
                g = oldmap[offset + state]; groupid = g["group"]
                allowed = g["safe"]
                if groupid == oldselected["group"]:
                    forced_action = oldselected["action"]
                if groupid in protected:
                    require(forced_action is None or forced_action == protected[groupid], "compatible old required labels")
                    forced_action = protected[groupid]
            elif ordinal < 49:
                g = newmap[case["world_index"], state]; groupid = g["group_index"]
                allowed = g["safe_intersection"]
                forced_action = forced.get(groupid)
            if forced_action is not None:
                require(forced_action in allowed, "original forced action is safe")
                allowed = [forced_action]
            require(target in allowed, "target preserves original safety/protected/forced contract")
            if ordinal < 49:
                require(not badlaws and target == current, "all old49 abstract actions unchanged")
            comparisons = [i for i, flag in enumerate(mask) if flag and i != target]
            cc["target_comparisons"] += len(comparisons)
            cc["strict_comparisons"] += sum(i < target for i in comparisons)
            cc["target_action_reversions"] += target != current
            cc["retained_e6_changes"] += target == current and current != old
            if badlaws:
                cc["unsafe_pairwise_comparisons"] += len(comparisons)
                cc["unsafe_strict_comparisons"] += sum(i < target for i in comparisons)
            allrows.append(dict(case_id=case["case_id"], state=state, ordinal=ordinal, old_action=old,
                                e6_action=current, target=target, unsafe=bool(badlaws), legal_mask=mask,
                                required_allowed=allowed, original_group=groupid,
                                original49=ordinal < 49, original_forced_action=forced_action))
        if ordinal < 33:
            offset += case["states"]
        case_reports.append(dict(case_id=case["case_id"], ordinal=ordinal, states=case["states"], counts=dict(cc)))
        count.update(cc)
        count["saved_action_rows_bound"] += case["states"]
    require(seenunsafe == set(unsafe) and dict(negatives) == {"independent": 225, "learned": 225}, "all frozen unsafe requirements covered")
    bykey = {(r["case_id"], r["state"]): r for r in allrows}
    paths = []
    for edge in oldselected["path"]:
        cid = cases[oldselected["first_entry_witness"]["world"]]["case_id"]
        require(Fraction(edge["probability"]) > 0 and bykey[cid, edge["state"]]["target"] == edge["action"], "old positive path preserved")
        paths.append(dict(edge, case_id=cid, law=oldselected["first_entry_witness"]["law"]))
    targets = obj("retained_gates/ORIGINAL_REACHABLE_TARGETS.json.gz")
    selected = [x for x in targets if (x["world"], x["state"], x["target_action"]) == (1, 86, 2)]
    require(len(selected) == 1 and set(selected[0]["laws"]) == {"independent", "learned"}, "same exposed16 strict path goal")
    for law, meta in selected[0]["laws"].items():
        for edge in meta["path_to_preserve"]:
            cid = cases[34]["case_id"]
            require(int(edge["probability"]["numerator_hex"], 16) > 0 and bykey[cid, edge["state"]]["target"] == edge["action"], "exposed16 positive path preserved")
            paths.append(dict(edge, case_id=cid, law=law))
    count["saved_positive_path_edges_checked"] = len(paths)
    require(len(paths) == 11, "all original positive path edges")
    original = zipfile.ZipFile(io.BytesIO(rawinputs["original_q147_family"]))
    prefix = "preparation/inputs12/"
    exact = zipfile.ZipFile(io.BytesIO(original.read(prefix + "SHARED_EXACT_CONTRACT.zip")))
    contract = json.loads(exact.read("CONTRACT.json"))
    original_pins = {r["name"]: r for r in json.loads(original.read("preparation/PROTOCOL_FROZEN.json"))["data_inputs"]}
    carried = []
    for name, pin in original_pins.items():
        raw = original.read(prefix + name)
        require(len(raw) == pin["bytes"] and digest(raw) == pin["sha256"], "complete original contract component")
        carried.append(pin)
    ids = list(struct.iter_unpack("<5i", original.read(prefix + "SHARED_ROW_IDENTITIES.i32le")))
    require(len(ids) == 13165 and Counter(r[0] for r in ids) == {0: 8865, 1: 4300}, "all original active rows have only old49 provenance")
    require(len(contract["old_constant_row_indices"]) == 11094 and len(contract["new_constant_rows"]) == 6022, "all original constant constraints")
    coverage = dict(original_active_rows=13165, original_active_by_origin={"old33": 8865, "exposed16": 4300},
                    original_constant_rows=17116, fixed_belief_trust_predicates=16404, radius_predicates=1,
                    original_total_predicates=46686, extra_outer_box_coordinates=147,
                    outer_box_halfside_exact=contract["outer_box_halfside_exact"],
                    head_radius_squared_exact=contract["head_radius_squared_exact"],
                    retained_contract_components=carried, original_state_identity_coverage=20592,
                    unsafe_state_identities_in_original49=0, unsafe_state_identities_outside_original49=227,
                    unsafe_complete_input_alias_coverage=None,
                    original_strict_target_and_path_labels_preserved=True,
                    original49_abstract_target_actions_identical_to_e6=True,
                    actual_parameter_predicates_evaluated=False)
    count["abstract_target_rows_defined"] = len(allrows)
    for p in pins.values():
        checked(p["path"], p)
    for p in readpins:
        checked(p["path"], p)
    artifacts = [save(output, "TARGET_ROWS.private.json.gz", allrows), save(output, "CASE_COVERAGE.private.json", case_reports),
                 save(output, "ORIGINAL_POSITIVE_PATHS.private.json", paths),
                 save(output, "INPUTS_READ.private.json", dict(root_pins=pins, saved_attribution_pins=readpins))]
    result = dict(schema="wsp.e6.227-target-coverage.v1", scientific_key=protocol["phase_a_key"],
                  status="COMPLETE_COVERAGE_ONLY_AWAITING_SAMECALL_H48", coverage_completed=True,
                  full_decision_input_consistency_checked=False, target_alias_consistency_passed=None,
                  input_group_closure_computed=False, parameter_feasibility_proved=False,
                  scope="already exposed fixed177 calibration evidence; no new validation",
                  new_Actor_calls=0, new_argmax_calls=0, new_value_DP_calls=0, new_occupancy_passes=0,
                  new_training_steps=0, new_solver_calls=0, new_weight_candidates=0,
                  Fresh6_read=False, blind_data_read=False, all_original_sources_unchanged=True,
                  unsafe_states=227, counts=dict(count), original_contract_coverage=coverage,
                  cpu_seconds=time.process_time() - cpu, wall_seconds=time.monotonic() - started,
                  completed_artifacts=artifacts)
    save(output, "RESULT_PUBLIC.json", result)
    return result
