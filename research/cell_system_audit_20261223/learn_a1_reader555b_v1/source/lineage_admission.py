"""Explicit admission of original V2 HIA builds with the new frozen 555b Reader."""
from pathlib import Path
import hashlib
import json
import stat

PRIOR_SHA = "f19bed0e34845abab8e6d5d49ad6dfe23226b63174f5d2c2839a1d53143b4d47"
HIA_SHA = "eaa110ec546ba160f834c830e1133d4312ee0c9a2f8560386698b597ff83b172"
HEAD = "555b6055d7ff17abf1e503821dd95f9839213511"
TREE = "ca426884ddc476d3f5e091b69c0751b9f1121537"
EXAMPLE_SHA = "dda95c9787cea86aaa0e7388c4e0cde19e38ae87579c0f4962b02117af43e7c7"
CHANGED = frozenset(("REFERENCE_PINS.json", "build_reader.py", "qualify.py",
                     "check_retained.py", "PROTOCOL.json", "README_ZH.md"))
ADDED = frozenset(("lineage_admission.py",))
PROFILE = {"CARGO_INCREMENTAL": "0", "CARGO_PROFILE_DEV_DEBUG": "0", "CARGO_PROFILE_TEST_DEBUG": "0"}
LIBRARIES = {
    "eligibility": {"bytes": 62248, "sha256": "be34e0c89ed0d670de1922dc5969e2339743aa47c6c4367e7a34bbe5f8ca10c8"},
    "update": {"bytes": 45864, "sha256": "c6c4ed10821f92f5ded74ae07bc4d6840a66457d26c314b004dd51f8c7448300"},
}

def need(condition, message):
    if not condition:
        raise ValueError(message)

def read(path, maximum=131072):
    path = Path(path)
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= maximum,
         "bounded ordinary lineage input: " + str(path))
    raw = path.read_bytes()
    need(len(raw) == info.st_size, "lineage input size")
    return raw

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def record(raw):
    return {"bytes": len(raw), "sha256": digest(raw)}

def source_map(root, raw_manifest, count):
    manifest = json.loads(raw_manifest)
    need(manifest["schema"] == "hepta.learn.a1.source-manifest.v1"
         and manifest["file_count"] == len(manifest["files"]) == count, "complete lineage source inventory")
    result = {}
    for row in manifest["files"]:
        name = row["path"]
        need(isinstance(name, str) and Path(name).name == name and name not in (".", "..")
             and name not in result, "unique flat lineage source")
        raw = read(Path(root) / name)
        need(record(raw) == {"bytes": row["bytes"], "sha256": row["sha256"]}, "lineage source bytes: " + name)
        result[name] = record(raw)
    need(set(result) == {p.name for p in Path(root).iterdir()}, "exact lineage directory members")
    return result

def admit(source, manifest_path, prior_source, prior_manifest_path, lineage_path,
          hia_result_path, reader_result_path, go_path):
    current_raw, prior_raw = read(manifest_path), read(prior_manifest_path)
    lineage_raw, go_raw = read(lineage_path), read(go_path)
    need(digest(prior_raw) == PRIOR_SHA, "original V2 source manifest")
    go, lineage = json.loads(go_raw), json.loads(lineage_raw)
    need(go["schema"] == "hepta.learn.a1.execution-go.v1" and go["status"] == "GO"
         and set(go["permitted_phases"]) == {"build_reader", "qualify"}
         and go["public_data_reads"] == go["training_runs"] == 0,
         "new Reader-only execution authorization")
    need(go["source_manifest_sha256"] == digest(current_raw)
         and go["lineage_manifest_sha256"] == digest(lineage_raw), "GO pins current source and explicit lineage")
    need(go["prior_source_manifest_sha256"] == PRIOR_SHA
         and go["old_hia_build_result_sha256"] == HIA_SHA
         and go["reader_base_commit"] == HEAD and go["reader_base_tree"] == TREE,
         "GO pins distinct original build and new Reader tree")
    need(lineage["schema"] == "hepta.learn.a1.reader555b-lineage.v1"
         and lineage["prior_source_manifest_sha256"] == PRIOR_SHA
         and lineage["current_source_manifest_sha256"] == digest(current_raw)
         and lineage["old_hia_build_result_sha256"] == HIA_SHA
         and lineage["new_hia_builds"] == 0, "exact cross-version lineage")
    old = source_map(prior_source, prior_raw, 23)
    new = source_map(source, current_raw, 24)
    need(set(new) == set(old) | ADDED and not (set(old) & ADDED), "only declared source addition")
    differences = {name for name in old if old[name] != new[name]}
    need(differences == CHANGED, "exact reviewed control/document delta; numerical files unchanged")
    delta = [{"path": name, "before": old[name], "after": new[name]} for name in sorted(CHANGED)]
    added = [{"path": name, "after": new[name]} for name in sorted(ADDED)]
    unchanged = sorted(set(old) - CHANGED)
    need(lineage["changed_files"] == delta and lineage["added_files"] == added
         and lineage["unchanged_files"] == unchanged and len(unchanged) == 17, "complete bidirectional source delta")
    need(new["learn_a1_reader_numeric.rs"]["sha256"] == EXAMPLE_SHA
         and new["learn_a1_reader_numeric.rs"]["bytes"] == 7082, "unchanged original numeric entry")
    need(lineage["case_plan_sha256"] == new["CASE_PLAN.json"]["sha256"]
         and lineage["abi_sha256"] == new["ABI_V1.json"]["sha256"]
         and lineage["expected_native_calls"] == 106 and lineage["expected_reader_forwards"] == 52,
         "unchanged original numerical roster and ABI")
    pins = json.loads(read(Path(source) / "REFERENCE_PINS.json"))["reader"]
    need(pins["base_commit"] == HEAD and pins["base_tree"] == TREE
         and lineage["reader_source_files"] == pins["source_files"], "new exact Reader dependency pins")
    old_pins = json.loads(read(Path(prior_source) / "REFERENCE_PINS.json"))["reader"]
    changed_pin = "codex-rs/hepta-infer-worker-host/src/lib.rs"
    need(set(old_pins["source_files"]) == set(pins["source_files"])
         and {name for name in old_pins["source_files"]
              if old_pins["source_files"][name] != pins["source_files"][name]} == {changed_pin},
         "exact eleven unchanged direct dependencies and one declared lib re-export change")
    need(pins["source_files"][changed_pin] == "79560de4aa4d6edd55d308723a739df9ace21143c6c6c53c57c447ebc136921c",
         "published 555b worker-host re-export bytes")
    need(lineage["reader_profile"] == go["reader_profile"] == PROFILE, "explicit new warm build profile")
    hia_raw, reader_raw = read(hia_result_path), read(reader_result_path)
    need(digest(hia_raw) == HIA_SHA, "unmodified actual old HIA build receipt")
    hia, reader = json.loads(hia_raw), json.loads(reader_raw)
    need(hia["schema"] == "hepta.learn.a1.hia-build.v1" and hia["status"] == "PASS"
         and hia["source_manifest_sha256"] == PRIOR_SHA, "actual original HIA build")
    need(reader["schema"] == "hepta.learn.a1.reader-build.v1" and reader["status"] == "PASS"
         and reader["source_manifest_sha256"] == digest(current_raw)
         and reader["execution_go_sha256"] == digest(go_raw), "actual new Reader build under same explicit GO")
    need(reader["base_commit"] == HEAD and reader["base_tree"] == TREE
         and reader["example_sha256"] == EXAMPLE_SHA
         and reader["reader_source_pins"] == pins["source_files"]
         and reader["execution_profile"] == PROFILE
         and reader["cargo_lock_sha256"] == pins["source_files"]["codex-rs/Cargo.lock"]
         and reader["materialized_baseline_sha256"] == lineage["materialized_baseline_sha256"],
         "new Reader receipt full tree, entry, dependency and profile binding")
    need(lineage["libraries"] == LIBRARIES, "frozen original native binaries")
    for role, expected in LIBRARIES.items():
        built = hia["libraries"][role]
        need({"bytes": built["bytes"], "sha256": built["sha256"]} == expected
             and built["generated_sha256"] == new[role + ".hepta"]["sha256"],
             "actual original HIA library and unchanged generated text: " + role)
    return {
        "schema": "hepta.learn.a1.reader555b-admitted-lineage.v1",
        "prior_source_manifest_sha256": PRIOR_SHA,
        "current_source_manifest_sha256": digest(current_raw),
        "lineage_manifest_sha256": digest(lineage_raw),
        "execution_go_sha256": digest(go_raw),
        "hia_build_result_sha256": digest(hia_raw),
        "reader_build_result_sha256": digest(reader_raw),
        "reader_base_commit": HEAD, "reader_base_tree": TREE,
        "reader_executable_sha256": reader["executable_sha256"],
        "unchanged_files": unchanged, "changed_files": delta, "added_files": added,
        "libraries": LIBRARIES, "expected_native_calls": 106, "expected_reader_forwards": 52,
        "new_hia_builds": 0, "old_receipt_rewritten": False,
    }
