"""Source-only complete-byte/source admission for the fixed three-world saved-value bridge."""
from pathlib import Path, PurePosixPath
import gzip
import hashlib
import io
import json
import os
import stat
import zipfile

SELECTED = ((8, "old33_08_train_07", 319), (10, "old33_10_train_09", 311),
            (95, "exposed128_iid_46", 991))
ARMS = ("reference_r3", "native_final")
LAWS = ("independent", "learned")
MODEL_SHA = {"reference_r3": "90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff",
             "native_final": "fcfcab250494f24bdbf63d086aa6b8246ac35e13f4978cfb432eb033feb29348"}
CORE_SHA = "b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314"
KERNEL_SHA = "b4583ade25928955507dbbc588dc8e0eb2770d335ba153530d9c91fbf50b4d6a"
KERNEL_BYTES = 75904
QUALIFIED_PROTOCOL = "892e5c1c7744b60c2984fe8eb7a27670108ad9a2383708a9a914085508b9d250"
DIAGNOSTIC_KEY = "wsp601614-fixed177-saved-negative-witness-20261220-v1"

def need(ok, message):
    if not ok:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode()

def checked_file(pin, cap=8 << 20):
    path = Path(pin["path"])
    need(path.is_absolute() and path.resolve() == path and not path.is_symlink(), "canonical input path")
    need(type(pin["bytes"]) is int and 0 <= pin["bytes"] <= cap, "bounded full input size")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_size == pin["bytes"], "complete regular single-link input")
        raw = stream.read(pin["bytes"] + 1)
        after = os.fstat(stream.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(all(getattr(before, k) == getattr(after, k) for k in fields), "unchanged input during read")
    need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "exact reviewed input bytes")
    return raw

def _json(raw, name):
    return json.loads(gzip.decompress(raw) if name.endswith(".gz") else raw)

def _match_bytes(raw, pin, label):
    need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], label)

def _complete_parent(parent):
    need(parent["success"] is True and parent["scientific_completed"] is True
         and parent["collection_complete"] is True and parent["child_exit_code"] == 0
         and parent["child_launch_attempts"] == 1 and parent["errors"] == [],
         "retained original complete parent/child and collection")

def admit_saved_subset(bundle_pin, metadata_pin, cost):
    """No Fraction parse, floor, graph serialization, reference, native call or new policy evaluation."""
    metadata_raw = checked_file(metadata_pin, 131072)
    metadata = json.loads(metadata_raw)
    need(metadata["schema"] == "hepta.rawmass.saved-value-subset-metadata.v1"
         and metadata["original_models"] == MODEL_SHA
         and metadata["scientific_calls"] == {"Fraction_parse": 0, "floor_ceil": 0, "reference": 0,
                                               "native": 0, "Actor": 0, "DP": 0},
         "frozen metadata-only subset identity")
    archive_raw = checked_file(bundle_pin, 4 << 20)
    payload = {}
    inventory = {r["name"]: r for r in metadata["files"]}
    need(len(inventory) == len(metadata["files"]) == 32, "32 complete original payloads")
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
        names = archive.namelist()
        need(len(names) == len(set(names)) == 33 and set(names) == set(inventory) | {"SUBSET_MANIFEST.json"},
             "exact complete subset archive namespace")
        need(archive.read("SUBSET_MANIFEST.json") == metadata_raw, "external metadata equals original archive metadata")
        declared_total = 0
        for info in archive.infolist():
            name = info.filename
            path = PurePosixPath(name)
            need(not path.is_absolute() and ".." not in path.parts and "\\" not in name
                 and not info.is_dir() and not stat.S_ISLNK(info.external_attr >> 16),
                 "regular safe source member")
            need(info.file_size <= 4 << 20, "bounded decompressed source member")
            declared_total += info.file_size
        need(declared_total <= 8 << 20, "bounded total decompressed original inputs")
        for name, pin in inventory.items():
            raw = archive.read(name); _match_bytes(raw, pin, "selected complete original payload")
            payload[name] = raw
    cost["complete_original_payload_hashes"] = 32
    binding = json.loads(payload["provenance/INPUT_BYTES_BINDING.json"])
    original_manifest = json.loads(payload["provenance/ORIGINAL_RESULTS_MANIFEST.json"])
    zpins = {r["name"]: r for r in binding["inventory"]}
    rpins = {r["name"]: r for r in original_manifest["files"]}
    need(len(zpins) == len(binding["inventory"]) == 414 and len(rpins) == len(original_manifest["files"]) == 2904,
         "complete original source and result namespaces retained")
    need(binding["bundle"] == metadata["original_input_bundle_pin"]
         and metadata["entire_original_input_bundle_reread_here"] is False,
         "explicit inherited whole-bundle identity, only selected original members consumed")
    original_parent_raw = payload["provenance/original/control/PROCESS_RECEIPT.json"]
    need(original_manifest["scientific_reexecution"] is False
         and original_manifest["source_parent_sha256"] == sha(original_parent_raw),
         "full original result manifest bound to original parent")
    for name in ("control/PROCESS_RECEIPT.json", "work/scientific/RESULT.json",
                 "work/scientific/ALL_CASE_DETAILS.json"):
        _match_bytes(payload["provenance/original/" + name], rpins[name], "original parent/result/detail raw identity")
    original_parent = json.loads(original_parent_raw); _complete_parent(original_parent)
    original_result = json.loads(payload["provenance/original/work/scientific/RESULT.json"])
    need(original_result["scientific_key"] == "wsp601614-q147-native-adam-value-fixed177-20261220-v1"
         and original_result["status"] == "COMPLETE_DIAGNOSTIC_PREVIOUS_REJECTIONS_RETAINED"
         and original_result["scientific_completed"] is True
         and original_result["support_cases"] == 177 and original_result["support_states"] == 76984
         and original_result["Fresh6_read"] is False
         and original_result["evaluation_law_claimed_candidate_own"] is False,
         "same previously exposed fixed177 result, no candidate-own-law transfer")
    for arm, expected in MODEL_SHA.items():
        need(original_result["models"][arm]["sha256"] == expected, "retained fixed model identity")
    core = payload["provenance/frozen_value_core.py"]
    need(len(core) == 4912 and sha(core) == CORE_SHA, "frozen stored-word/raw-mass semantics; source not imported")
    causal_parent = json.loads(payload["provenance/CAUSAL_PROCESS_RECEIPT.json"]); _complete_parent(causal_parent)
    retained = {r["relative_path"]: r for r in causal_parent["retained_outputs"]}
    _match_bytes(payload["provenance/CAUSAL_RESULT.json"], retained["scientific/RESULT.json"],
                 "causal saved result bound to complete parent collection")
    _match_bytes(payload["provenance/CAUSAL_ENTRY_RESULT.json"], retained["ENTRY_RESULT.json"],
                 "causal entry terminal bound to complete parent collection")
    causal = json.loads(payload["provenance/CAUSAL_RESULT.json"])
    entry = json.loads(payload["provenance/CAUSAL_ENTRY_RESULT.json"])
    need(causal["scientific_key"] == entry["scientific_key"] == DIAGNOSTIC_KEY
         and causal["scientific_completed"] is True and causal["all_residual_gates_passed"] is True
         and causal["status"] == entry["scientific_status"] == "COMPLETE_SAVED_DIAGNOSTIC_RESIDUALS_VERIFIED"
         and entry["entry_exit_code"] == 0 and entry["scientific_completed"] is True
         and entry["error"] is None and causal["runtime_denials_observed"] == entry["runtime_denials_observed"] == [],
         "existing exact saved diagnostic completed without replay")
    need(causal["fixed_checkpoints"] == MODEL_SHA and causal["support_cases"] == 177
         and causal["support_states"] == 76984
         and causal["cost"]["saved_Bellman_residual_rows"] == 307936
         and causal["own_law_E_terms_computed"] is False
         and causal["all_177_prior_outcomes_and_46686_rejections_unchanged"] is True,
         "retained residual scope and prior failures remain explicit")
    negative = json.loads(payload["provenance/NEGATIVE_ROOT_ID_BINDING.json"])
    expected_negative = [[cid, law] for _, cid, _ in SELECTED for law in LAWS]
    need(negative["case_id_union_in_frozen_order"] == [r[1] for r in SELECTED]
         and causal["actual_negative_members"] == expected_negative
         and [[r["case_id"], r["law"]] for r in negative["negative_root_members"]] == expected_negative,
         "six predeclared negative roots; no endpoint or target reselection")
    cases_raw = payload["provenance/CASES_FROZEN.json"]
    _match_bytes(cases_raw, zpins["CASES_FROZEN.json"], "original complete frozen case list")
    cases = json.loads(cases_raw)["cases"]
    details = json.loads(payload["provenance/original/work/scientific/ALL_CASE_DETAILS.json"])
    need(len(cases) == len(details) == 177, "same frozen case order")
    worlds = {}; actions = {}; values = {}; records = []
    need(len(metadata["selected"]) == 3, "exact selected subset")
    for meta, (ordinal, cid, n) in zip(metadata["selected"], SELECTED):
        rec = cases[ordinal]; detail = details[ordinal]
        need(meta["ordinal"] == ordinal and meta["case_id"] == rec["case_id"] == detail["case_id"] == cid
             and meta["states"] == rec["states"] == detail["states"] == n
             and meta["root"] == rec["root"] == detail["root"] == 0,
             "selected original case/state/root identity")
        wp = rec["world"]; world_member = "selected/" + wp["name"]
        need(meta["world_member"] == world_member
             and all(wp[k] == zpins[wp["name"]][k] for k in ("bytes", "name", "sha256")),
             "selected world original namespace")
        _match_bytes(payload[world_member], wp, "exact original compressed world")
        world = _json(payload[world_member], world_member)
        need(set(world) == {"masks", "public", "raw_laws", "root", "states"}
             and len(world["states"]) == len(world["masks"]) == n and world["root"] == 0
             and world["public"]["id"] == rec["public_id"] == meta["public_id"]
             and set(world["raw_laws"]) == set(LAWS), "complete selected original world")
        worlds[cid] = world; actions[cid] = {}; values[cid] = {}
        for arm in ARMS:
            original_name = "work/scientific/cases/%03d_%s/%s_ACTIONS.u8" % (ordinal, cid, arm)
            member = "selected/results/" + original_name
            need(meta["actions"][arm] == member, "same original action member")
            raw_actions = payload[member]; _match_bytes(raw_actions, rpins[original_name], "complete saved action bytes")
            need(len(raw_actions) == n, "complete saved fixed policy")
            actions[cid][arm] = raw_actions
            for law in LAWS:
                key = arm + "/" + law; vp = detail["value_pins"][key]
                original_value_name = "work/scientific/" + vp["path"]
                member = "selected/results/" + original_value_name
                need(meta["values"][key] == member
                     and all(vp[k] == rpins[original_value_name][k] for k in ("bytes", "sha256")),
                     "same saved complete value source")
                _match_bytes(payload[member], vp, "complete original value compressed bytes")
                value = _json(payload[member], member)
                need(set(value) == {"case_id", "arm", "law", "root", "values_exact"}
                     and (value["case_id"], value["arm"], value["law"], value["root"]) == (cid, arm, law, 0)
                     and len(value["values_exact"]) == n, "same saved value row axis")
                values[cid][key] = value["values_exact"]
        records.append(meta)
    need(metadata["totals"]["unique_states"] == 1621
         and metadata["totals"]["saved_value_string_count"] == 6484
         and metadata["totals"]["native_rows"] == 12968
         and metadata["totals"]["native_edges"] == 6676
         and metadata["totals"]["input_plus_reference_and_actual_bytes"] == 16062944,
         "exact independently counted shape and raw evidence extent")
    return {"metadata": metadata, "metadata_sha256": sha(metadata_raw), "bundle_sha256": sha(archive_raw),
            "original_payload_pins": inventory, "worlds": worlds, "actions": actions, "values": values,
            "selected_records": records, "negative_root_binding": negative,
            "fixed_laws_are_common_not_candidate_own": True,
            "all_previous_quality_and_structural_failures_retained": True,
            "no_new_Actor_DP_or_Fraction_evaluation_in_source_admission": True}
