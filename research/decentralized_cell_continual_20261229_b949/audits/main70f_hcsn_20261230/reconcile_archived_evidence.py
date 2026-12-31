"""Read archived evidence only. No repository module, model, ELF or qualifier import."""
import collections
import hashlib
import json
from pathlib import Path
import sqlite3
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
UPSTREAM = Path("/home/agent/hepta-main70f-audit/upstream")
ROOT = UPSTREAM / "tools/hcsn"

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def original(relative):
    return json.loads((ROOT / relative).read_text())

inventory = json.loads((HERE / "AUDITED_SOURCE_PINS.json").read_text())
assert inventory["file_count"] == 82
assert len(inventory["files"]) == 82
seen = set()
for entry in inventory["files"]:
    assert entry["path"] not in seen
    seen.add(entry["path"])
    raw = (UPSTREAM / entry["path"]).read_bytes()
    assert len(raw) == entry["bytes"] and digest(raw) == entry["sha256"]
    assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == entry["git_blob"]
receipt = {
    "schema": "hepta.independent-main70f-hcsn-readonly-audit.v1",
    "source_commit": inventory["head"],
    "baseline_commit": inventory["base"],
    "verified_files": len(seen),
    "verified_bytes": sum(e["bytes"] for e in inventory["files"]),
    "new_model_calls": 0,
    "new_training_or_qualification_executions": 0,
    "new_hia_or_native_library_calls": 0,
    "method": "stdlib-only byte/hash checks, JSON aggregation and immutable SQLite reads of temporary exact archived copies",
}

index = original("clock_organ_owner_20261230/results/INDEX.json")
archive = ROOT / "clock_organ_owner_20261230/results/RAW_EVIDENCE.tar.gz"
members = {}
with tarfile.open(archive, "r:gz") as handle:
    for member in handle.getmembers():
        assert member.isfile() and member.name not in members
        assert Path(member.name).name == member.name
        members[member.name] = handle.extractfile(member).read()
assert len(members) == 53
assert set(members) == {row["path"] for row in index["files"]}
for row in index["files"]:
    raw = members[row["path"]]
    assert len(raw) == row["bytes"] and digest(raw) == row["sha256"]
for name in ("QUALIFICATION.json", "EXECUTION.jsonl"):
    assert members[name] == (ROOT / "clock_organ_owner_20261230/results" / name).read_bytes()
db_rows = {}
with tempfile.TemporaryDirectory(prefix="main70f-hcsn-immutable-sqlite-") as temporary:
    for name in ("continuous.sqlite", "segmented.sqlite", "crash.sqlite"):
        path = Path(temporary) / name
        path.write_bytes(members[name])
        connection = sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
        metadata = connection.execute("SELECT identity,identity_sha FROM metadata").fetchall()
        states = connection.execute("SELECT id,revision,state,state_sha FROM sessions ORDER BY id").fetchall()
        events = connection.execute("SELECT seq,kind,receipt,receipt_sha,state_sha FROM events ORDER BY session,seq").fetchall()
        connection.close()
        assert all(digest(text.encode()) == sha for text, sha in metadata)
        assert all(digest(text.encode()) == sha for _, _, text, sha in states)
        assert all(digest(text.encode()) == sha for _, _, text, sha, _ in events)
        assert len(states) == 1 and states[0][1] == 25 and len(events) == 25
        assert [row[0] for row in events] == list(range(25))
        db_rows[name] = {
            "revision": states[0][1], "state_sha256": states[0][3],
            "state": json.loads(states[0][2]),
            "receipt_texts": [row[2] for row in events],
            "event_count": len(events),
        }
        assert digest(path.read_bytes()) == digest(members[name])
assert db_rows["continuous.sqlite"] == db_rows["segmented.sqlite"] == db_rows["crash.sqlite"]
state = db_rows["continuous.sqlite"]["state"]
qualification = json.loads(members["QUALIFICATION.json"])
receipt["clock"] = {
    "archive_sha256": digest(archive.read_bytes()),
    "archive_original_members": len(members),
    "archive_original_bytes": sum(map(len, members.values())),
    "member_sizes_and_hashes_match_index": True,
    "two_direct_copies_match_archive": True,
    "immutable_three_database_event_and_complete_state_equality": True,
    "event_count_each": 25,
    "revision_each": 25,
    "state_sha256": db_rows["continuous.sqlite"]["state_sha256"],
    "state_top_level_keys": list(state),
    "qualification_top_level_keys": list(qualification),
    "no_original_shared_memory_directory_read": True,
    "no_clock_restore_or_step_called": True,
}

build = original("hia_gaussian_20261230_r2/SERVICE_BUILD.json")
hia = {}
for name in ("cdf", "derivative"):
    data = original("hia_gaussian_20261230_r2/" + name + ".measurements.json")
    frozen = build["modules"][name]
    assert digest((ROOT / "hia_gaussian_20261230_r2" / (name + ".so")).read_bytes()) == frozen["native_sha256"]
    assert digest((ROOT / "hia_gaussian_20261230_r2" / (name + ".hepta")).read_bytes()) == frozen["source_sha256"]
    observations = data["observations"]
    assert len(observations) == 59 and [o["index"] for o in observations] == list(range(59))
    counts = {}
    for channel in ("baseline_native", "candidate_native", "baseline_vm", "candidate_vm"):
        counts[channel] = dict(collections.Counter(row[channel]["status"] for row in observations))
        assert counts[channel] == {"returned": 54, "trapped": 5}
    for row in observations:
        expected = row["baseline_vm"]
        for channel in ("candidate_vm", "baseline_native", "candidate_native"):
            value = row[channel]
            assert value["status"] == expected["status"]
            if value["status"] == "returned":
                assert value["values"] == expected["values"]
                assert all(type(number) is int and 0 <= number < 2**64 for number in value["values"])
                assert not value.get("mismatch", False)
    assert data["baseline_artifact"]["sha256"] == data["candidate_artifact"]["sha256"] == frozen["native_sha256"]
    assert data["outcome"] == "unchanged" and data["improvement_ratio"] == 0.0
    hia[name] = {
        "exact_source_and_elf_pins_match": True,
        "observed_counts": counts,
        "all_return_u64_values_match_without_float_conversion": True,
        "same_baseline_candidate_artifact": True,
        "measurement_metric": data["metric"],
        "measurement_outcome": data["outcome"],
        "improvement_ratio": data["improvement_ratio"],
        "universal_equivalence_or_native_refinement_proved": data["universal_equivalence_or_native_refinement_proved"],
    }
native = original("hia_gaussian_20261230_r2/NATIVE_NUMERICS.json")
receipt["hia"] = {"service_measurements": hia, "numerics_execution_id": native["execution_id"],
    "numerics_reported_calls": native["native_calls"], "numerics_checks": native["checks"],
    "new_native_execution": False}

source_links = []
for relative in (
    "feature_identifiability_20261230_r2/RESULTS.json",
    "feature_window_inverse_20261230_r2/RESULTS.json",
    "phase_adjoint_20261230_r2/SHORT_RESULTS.json",
    "task_edit_20261230_r2/PRE_RUN_CHECK.json",
    "hia_gaussian_20261230_r2/NATIVE_NUMERICS.json",
):
    data = original(relative)
    for name, expected in data["source_sha256"].items():
        full = UPSTREAM / name if name.startswith("tools/") else ROOT / Path(relative).parent / name
        if full.is_file():
            actual = digest(full.read_bytes())
            assert actual == expected, (relative, name, expected, actual)
            source_links.append({"result": relative, "source": name, "sha256": expected, "status": "exact_available_source_match"})
        else:
            source_links.append({"result": relative, "source": name, "sha256": expected, "status": "unchanged_dependency_not_in_materialized_delta"})
receipt["result_source_pin_comparisons"] = source_links
receipt["result_source_pin_comparison_counts"] = dict(collections.Counter(row["status"] for row in source_links))

adjoint = original("phase_adjoint_20261230_r2/SHORT_RESULTS.json")
calls = adjoint["model_calls"]
assert len(calls) == 100
method_counts = dict(collections.Counter(row["method"] for row in calls))
receipt["adjoint"] = {
    "execution_id": adjoint["execution_id"], "recorded_calls": len(calls), "method_counts": method_counts,
    "recorded_method_seconds": {method: sum(row["seconds"] for row in calls if row["method"] == method) for method in method_counts},
    "checks": adjoint["checks"],
    "completed_result_files_in_audited_delta": [e["path"] for e in inventory["files"] if "/phase_adjoint_" in e["path"] and e["path"].endswith("RESULTS.json")],
}
task = original("task_edit_20261230_r2/PRE_RUN_CHECK.json")
receipt["task_edit"] = {
    "reported_mechanical_exit_code": task["exit_code"],
    "reported_core_calls": task["actual_core_calls"],
    "reported_registered_seeds_executed": task["registered_training_calibration_heldout_seeds_executed"],
    "completed_result_files_in_audited_delta": [e["path"] for e in inventory["files"] if "/task_edit_" in e["path"] and e["path"].endswith("RESULTS.json")],
}
receipt["orbit_files"] = [e["path"] for e in inventory["files"] if "/phase_orbit_" in e["path"]]
raw = (json.dumps(receipt, ensure_ascii=False, indent=2) + "\n").encode()
(HERE / "READONLY_EVIDENCE_RECONCILIATION.json").write_bytes(raw)
print(json.dumps({"status": "completed", "bytes": len(raw), "sha256": digest(raw),
    "source_files": receipt["verified_files"], "clock_archive_members": len(members),
    "source_pin_counts": receipt["result_source_pin_comparison_counts"],
    "adjoint_method_counts": method_counts, "new_model_calls": 0}, ensure_ascii=False))

