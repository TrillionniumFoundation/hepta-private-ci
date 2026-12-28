"""Read saved bytes and integer identity metadata only; no numerical science."""
import collections
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import struct
import time
import zipfile

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parent.parent
ARCHIVE = ROOT / "recovered_preparation/Hepta_Q147_Exact_Opposed_Diagnostic_Frozen_Preparation_20261221.private.zip"
REVIEW = WORK / "neuron_q147_exact_obstruction_source_v1/PREPARATION_RETENTION_BYTE_REVIEW.json"
BASE = WORK / "neuron_q147_multiline_obstruction_proposal_v1/INPUTS_FROZEN.json"
CASES = Path("/tmp/q147-semantic-workspace-v78-601614/science/actual/wsp601614-q147-semantic-support-taps-workspace-20261220-v78/execution_inputs/inputs/producer/cases.json")
OUT = ROOT / "metadata_originals"

def need(ok, text):
    if not ok:
        raise ValueError(text)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def original(path):
    need(path.is_file() and not path.is_symlink(), "ordinary fixed original")
    raw = path.read_bytes()
    need(len(raw) <= 40 << 20, "finite input file")
    return raw

def write(path, raw):
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())

def decode_json(raw):
    return json.loads(raw)

def gz_metadata(raw):
    # The fresh witness metadata is separate from world/feature data.
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:
        result = f.read((8 << 20) + 1)
        need(len(result) <= 8 << 20 and not f.read(1), "bounded fresh metadata")
    return result

def main():
    cpu, wall = time.process_time_ns(), time.monotonic_ns()
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    signal.alarm(10)
    need(not OUT.exists(), "create-only metadata directory")
    OUT.mkdir()
    archive_raw, review_raw, base_raw, case_raw = map(original, (ARCHIVE, REVIEW, BASE, CASES))
    need(pin(archive_raw) == {"bytes": 7448981, "sha256": "6244df490305fd8d4dfa388a32414fcf933e9daf807191217d1f1a683b1fee54"}, "fixed Library original")
    xattrs = {k: os.getxattr(ARCHIVE, k).decode() for k in os.listxattr(ARCHIVE)}
    need(xattrs["user.library-file-id"] == "libfile_fde3_f-7247923194608191820a05d5d4996b8c_8da960a3c0b48191a74898256d846263" and xattrs["user.library-file-version"] == "0", "exact Library identity")
    manifest = decode_json(review_raw)
    expected = {x["name"]: x for x in manifest["members"]}
    base = decode_json(base_raw)["base_input_contract"]
    cases = decode_json(case_raw)["cases"]
    need(len(cases) == 177, "fixed cases")
    member_records, base_matches = [], []
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as z:
        infos = z.infolist()
        need(len(infos) == len(expected) == 373 and set(z.namelist()) == set(expected), "exact complete member set")
        need(sum(x.file_size for x in infos) == 34983664 and all(not x.is_dir() for x in infos), "finite fixed archive expansion")
        for info in infos:
            raw = z.read(info.filename)
            actual = pin(raw)
            need(actual == {k: expected[info.filename][k] for k in ("bytes", "sha256")}, "complete original bytes " + info.filename)
            member_records.append({"name": info.filename, **actual})
        for name, source in base["inputs"].items():
            member = "original/input/" + name
            need({k: expected[member][k] for k in ("bytes", "sha256")} == {k: source[k] for k in ("bytes", "sha256")}, "base input equality " + name)
            base_matches.append({"role": name, "archive_member": member, "historical_path": source["path"], **{k: source[k] for k in ("bytes", "sha256")}})
        need(len(base_matches) == base["file_count"] == 335 and sum(x["bytes"] for x in base_matches) == base["bytes"] == 32821034, "all base inputs available")
        common_raw = z.read("original/input/common/COMMON_REST.zip")
        with zipfile.ZipFile(io.BytesIO(common_raw)) as common:
            need(len(common.infolist()) == 8 and sum(x.file_size for x in common.infolist()) < 4 << 20, "bounded common archive")
            ids_raw = common.read("original/SHARED_ROW_IDENTITIES.i32le")
            gids_raw = common.read("original/SHARED_NEW_GROUP_IDS.i32le")
            contract_raw = common.read("original/SHARED_EXACT_CONTRACT.zip")
        with zipfile.ZipFile(io.BytesIO(contract_raw)) as contract:
            need(len(contract.infolist()) == 7 and sum(x.file_size for x in contract.infolist()) < 4 << 20, "bounded exact contract")
            metadata = {n: contract.read(n) for n in ("CONTRACT.json", "OLD_GROUP_CHOICES.json", "COMMON_COMPILE_RESULT.json", "NEW_WITNESSES_BEFORE_LP.private.json.gz", "NEW_FIXED_TARGET.private.json", "OLD_SELECTED_TARGET.json")}
        joint_names = sorted(n for n in z.namelist() if n.startswith("original/input/scientific/JOINT_ROBUST_ROWS_") and n.endswith(".jsonl"))
        new_names = sorted(n for n in z.namelist() if n.startswith("original/input/scientific/NEW_COMPARISON_ROWS_") and n.endswith(".jsonl"))
        need(len(joint_names) == 72 and len(new_names) == 20, "complete saved row pages")
        joint = [decode_json(line) for name in joint_names for line in z.read(name).splitlines()]
        new = [decode_json(line) for name in new_names for line in z.read(name).splitlines()]
        need(len(joint) == 18251 and len(new) == 5086, "all saved row metadata")
    for name, raw in metadata.items():
        write(OUT / name, raw)
    write(OUT / "SHARED_ROW_IDENTITIES.i32le", ids_raw)
    write(OUT / "SHARED_NEW_GROUP_IDS.i32le", gids_raw)
    old = decode_json(metadata["OLD_GROUP_CHOICES.json"])
    fresh_raw = gz_metadata(metadata["NEW_WITNESSES_BEFORE_LP.private.json.gz"])
    fresh = decode_json(fresh_raw)
    meta = decode_json(metadata["CONTRACT.json"])
    report = decode_json(metadata["COMMON_COMPILE_RESULT.json"])
    need(len(old) == 8202 and len(fresh) == 4448, "all original groups")
    old_axis = [(ordinal, state) for ordinal, case in enumerate(cases[:33]) for state in range(case["states"])]
    need(len(old_axis) == 13452, "original old global state axis")
    old_members = [j for group in old for j in group["members"]]
    need(len(old_members) == 13452 and set(old_members) == set(range(13452)), "old full partition")
    fresh_by_id = {group["group_index"]: group for group in fresh}
    need(len(fresh_by_id) == 4448, "distinct fresh group IDs")
    fresh_members = [tuple(member) for group in fresh for member in group["members"]]
    expected_fresh = {(i, state) for i, case in enumerate(cases[33:49]) for state in range(case["states"])}
    need(len(fresh_members) == len(expected_fresh) == 7140 and set(fresh_members) == expected_fresh, "fresh full partition")
    gids = list(struct.unpack("<4448i", gids_raw))
    need(gids == [g["group_index"] for g in fresh], "fresh H group ordering")
    need(len(ids_raw) == 263300, "complete packed original identities")
    ids = list(struct.iter_unpack("<5i", ids_raw))
    canonical_ids = json.dumps([list(x) for x in ids], separators=(",", ":")).encode()
    need(hashlib.sha256(canonical_ids).hexdigest() == report["identities_sha256"], "canonical identities match original common result")
    original_rows, group_usage, witness_mismatches = {0: [], 1: []}, collections.Counter(), []
    expanded_by_origin, tap_affected_rows, tap_affected_expanded = collections.Counter(), collections.Counter(), collections.Counter()
    unique_old_states, unique_fresh_states = set(), set()
    for i, identity in enumerate(ids):
        origin, row_id, gi, witness, competitor = identity
        need(origin in (0, 1), "original source axis")
        group = old[gi] if origin == 0 else fresh_by_id[gi]
        need(witness != competitor and witness in group["legal"] and competitor in group["legal"], "original compared legal actions")
        need(witness in (1, 2, 3) or competitor in (1, 2, 3), "old active Q comparison")
        if witness != group["witness"]:
            witness_mismatches.append({"origin": origin, "original_row": row_id, "group_index": gi, "packed_witness": witness, "saved_group_witness": group["witness"]})
        if origin == 1:
            need(witness == group["witness"] and competitor in group["competitors"], "fresh frozen witness identity")
        source = joint[i]
        need(source["family"] == "old_original" and source["source_identity"] == [i, *identity] and source["tau_on_new_strict"] is False, "saved reserve row identity")
        original_rows[origin].append(row_id)
        group_usage[(origin, gi)] += 1
        expanded_by_origin[origin] += len(group["members"])
        for action in (1, 2):
            if action in (witness, competitor):
                tap_affected_rows[action] += 1
                tap_affected_expanded[action] += len(group["members"])
        if origin == 0:
            unique_old_states.update(old_axis[j] for j in group["members"])
        else:
            unique_fresh_states.update((33 + wi, state) for wi, state in group["members"])
    old_constant = meta["old_constant_row_indices"]
    fresh_constant = [item["row_index"] for item in meta["new_constant_rows"]]
    for origin, constants, total, active in ((0, old_constant, 19959, 8865), (1, fresh_constant, 10322, 4300)):
        rows = original_rows[origin]
        need(len(rows) == len(set(rows)) == active and rows == sorted(rows), "ordered active original rows")
        need(not set(rows).intersection(constants) and set(rows).union(constants) == set(range(total)), "complete active/constant original partition")
    new_states, all_state_coordinates = set(), unique_old_states | unique_fresh_states
    new_affected = collections.Counter()
    new_constant_count = new_strict = 0
    for i, row in enumerate(new):
        ordinal, case_id, state = row["state"]
        need(0 <= ordinal < 177 and cases[ordinal]["case_id"] == case_id and 0 <= state < cases[ordinal]["states"], "complete root case/state namespace")
        witness, competitor = row["target"], row["opponent"]
        need(witness != competitor and witness in range(6) and competitor in range(6), "root action identities")
        need(row["strict"] is (witness > competitor), "first-legal tie rule")
        expected_terms = 49 * (int(witness in (1, 2, 3)) + int(competitor in (1, 2, 3)))
        need(row["terms"] == expected_terms, "fixed action-row sparse structure")
        source = joint[13165 + i]
        need(source["family"] == "new_root" and source["source_identity"] == [i, ordinal, case_id, state, witness, competitor] and source["tau_on_new_strict"] is row["strict"], "saved root reserve identity")
        new_constant_count += int(not expected_terms)
        new_strict += int(row["strict"])
        new_states.add((ordinal, state))
        all_state_coordinates.add((ordinal, state))
        for action in (1, 2):
            new_affected[action] += int(action in (witness, competitor))
    need(new_constant_count == 1336 and new_strict == 2506 and len(new_states) == 1569, "fixed complete root counts")
    worlds_needed = sorted({x[0] for x in all_state_coordinates})
    # Counts define future access size, not feature values or split decisions.
    result = {
        "schema": "q147.full18545.existing-input-and-identity-metadata-audit.v1",
        "scope": "archive bytes and integer identity metadata only",
        "archive": {"path": str(ARCHIVE), **pin(archive_raw), "xattrs": xattrs},
        "input_controls": [{"path": str(p), **pin(r)} for p, r in ((REVIEW, review_raw), (BASE, base_raw), (CASES, case_raw))],
        "complete_archive_members": member_records,
        "all_335_base_inputs_verified": True,
        "base_inputs": base_matches,
        "nested_common": pin(common_raw), "nested_exact_contract": pin(contract_raw),
        "restored_metadata": [{"path": str(p), **pin(p.read_bytes())} for p in sorted(OUT.iterdir())],
        "fresh_group_metadata_uncompressed_bytes": len(fresh_raw),
        "packed_identity_sha256": pin(ids_raw)["sha256"],
        "canonical_identity_sha256": hashlib.sha256(canonical_ids).hexdigest(),
        "old_groups": 8202, "fresh_groups": 4448,
        "old_partition_states": 13452, "fresh_partition_states": 7140,
        "old_active_rows": 8865, "fresh_active_rows": 4300,
        "old_fixed_constant_rows": 11094, "fresh_fixed_constant_rows": 6022,
        "inherited_active_group_count": len(group_usage),
        "inherited_active_unique_states": len(unique_old_states | unique_fresh_states),
        "inherited_active_member_expansions_by_origin": dict(expanded_by_origin),
        "inherited_Q1_Q2_affected_rows": dict(tap_affected_rows),
        "inherited_Q1_Q2_affected_member_expansions": dict(tap_affected_expanded),
        "packed_witness_different_from_group_default": witness_mismatches,
        "root_rows": 5086, "root_constant_rows": new_constant_count,
        "root_strict_rows": new_strict, "root_states": len(new_states),
        "root_Q1_Q2_affected_rows": dict(new_affected),
        "original_box_rows": 294,
        "original_total_constraints": 18545,
        "member_expanded_active_plus_root_plus_box_rows": sum(expanded_by_origin.values()) + 5086 + 294,
        "feature_access_unique_state_count": len(all_state_coordinates),
        "feature_access_world_ordinals": worlds_needed,
        "feature_access_world_count": len(worlds_needed),
        "feature_access_world_declared_state_total": sum(cases[i]["states"] for i in worlds_needed),
        "future_semantic_columns_not_computed": True,
        "non_Q_constants_reused_only_if_all_non_Q_fields_unchanged": True,
        "new_feature_values": 0, "new_world_decompressions": 0,
        "numeric_coefficients_decoded": 0, "new_rank_LU_SVD": 0,
        "model_or_solver_or_candidates": 0,
        "cost": {"cpu_ns": time.process_time_ns() - cpu, "wall_ns": time.monotonic_ns() - wall},
    }
    write(ROOT / "COMPLETE_PREPARATION_AND_IDENTITY_AUDIT.private.json", json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2).encode() + b"\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("complete_archive_members", "base_inputs", "restored_metadata", "input_controls", "packed_witness_different_from_group_default", "feature_access_world_ordinals")}, ensure_ascii=False, sort_keys=True))

if __name__ == "__main__":
    main()
