"""Create-only ordinary-byte transfer for the fixed joint-step source/runtime."""
import base64
import hashlib
import json
import os
from pathlib import Path
import stat
import time

BASE = Path("/home/qian-qi/.cache/ndu-joint-step-qualification-282018167c22-v1")
SOURCE_SHA = "26790f10dd98f3ad6fbf0c382ecc4abb7772f13bb2454c054772872f6ea1fe35"
NUMPY_SHA = "29a20b00460d9c44dba560eb9e815594e7db6d462429ebc1573d0f90e61071ca"
SCIENCE = {"step_math.py", "step_case.py", "primitive_checks.py", "envelope_checks.py",
           "gate.py", "qualify.py", "WORK_PLAN.json", "PROTOCOL_ZH.md", "SOURCE_BINDINGS.json",
           "SOURCE_FREEZE.json"}
REFS = {"finite_ndu.py", "interval_math.py", "joint_interval_primitives.py",
        "joint_global_bounds.py", "joint_history_graph.py"}
EXECUTION = {"collect_once.py", "ownership.py", "EXECUTION_PROTOCOL_ZH.md", "EXECUTION_FREEZE.json"}
RUNTIME = {"RUNTIME_BASE.json", "RUNTIME_EXTRA.json", "NUMPY_FILES.json", "NUMPY_METADATA_ACTUAL.json"}
RECEIPTS = {"SCIENCE_PUBLICATION.json", "EXECUTION_PUBLICATION.json"}
NEW_ROOTS = ("source_v1", "execution_v1", "runtime_v1", "receipts_v1", "outer_cache_v1")
STARTED = time.monotonic()
CPU_STARTED = time.process_time()


def need(ok, label):
    if not ok:
        raise ValueError(label)


def alive():
    need(time.monotonic() - STARTED < 50, "byte_stage_absolute_deadline")


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def ordinary(path):
    need(path.resolve(strict=True) == path and stat.S_ISREG(path.lstat().st_mode), "ordinary_file")
    return identity(path.read_bytes())


def absent(path):
    need(not os.path.lexists(path), "new_target_must_be_absent:" + path.name)


def validate_ids(actual, expected, label):
    need(actual == {k: expected[k] for k in ("bytes", "sha256")}, label)


def read_runtime(pins):
    directory = BASE / "runtime_v1"
    need(directory.resolve(strict=True) == directory and directory.is_dir(), "runtime_directory")
    need({p.name for p in directory.iterdir()} == RUNTIME, "exact_runtime_members")
    for name in sorted(RUNTIME):
        alive()
        validate_ids(ordinary(directory / name), pins[name], "runtime_identity")
    return {name: ordinary(directory / name) for name in sorted(RUNTIME)}


def actual_publication(data, kind, freeze_key, freeze_sha):
    need(data["schema"] == "hepta.joint-step." + kind + "-publication.v1"
         and data[freeze_key] == freeze_sha and data["all_source_readbacks_equal"] is True
         and data["git_ref_exit_code"] == 0 and data["git_ref_matches_commit"] is True,
         "actual_" + kind + "_publication")


def verify_source_part(files, pins, execution_sha):
    sf = json.loads(files["source_v1/SOURCE_FREEZE.json"])
    need(identity(files["source_v1/SOURCE_FREEZE.json"])["sha256"] == SOURCE_SHA, "fixed_science_freeze")
    need(set(sf["sources"]) == SCIENCE - {"SOURCE_FREEZE.json"} and set(sf["references"]) == REFS,
         "science_freeze_exact_sets")
    for name, pin in sf["sources"].items():
        validate_ids(identity(files["source_v1/" + name]), pin, "science_member")
    for name, pin in sf["references"].items():
        validate_ids(identity(files["source_v1/references/" + name]), pin, "reference_member")
    expected_pins = {Path(pin["path"]).name: {k: pin[k] for k in ("bytes", "sha256")}
                     for pin in sf["runtime_manifests"].values()}
    need(pins == expected_pins and set(pins) == RUNTIME, "same_runtime_freeze")
    ef_bytes = files["execution_v1/EXECUTION_FREEZE.json"]
    need(identity(ef_bytes)["sha256"] == execution_sha, "fixed_execution_freeze")
    ef = json.loads(ef_bytes)
    need(set(ef["sources"]) == EXECUTION - {"EXECUTION_FREEZE.json"}, "execution_source_set")
    for name, pin in ef["sources"].items():
        validate_ids(identity(files["execution_v1/" + name]), pin, "execution_member")
    validate_ids(identity(files["source_v1/SOURCE_FREEZE.json"]), ef["science_freeze"], "science_link")
    science_receipt = files["receipts_v1/SCIENCE_PUBLICATION.json"]
    validate_ids(identity(science_receipt), ef["science_publication"], "science_receipt_link")
    actual_publication(json.loads(science_receipt), "science", "source_freeze_sha256", SOURCE_SHA)
    actual_publication(json.loads(files["receipts_v1/EXECUTION_PUBLICATION.json"]),
                       "execution", "execution_freeze_sha256", execution_sha)
    locations = {"science": "source_v1", "execution": "execution_v1", "output": "run_v1",
                 "outer_cache": "outer_cache_v1", "child_cache": "child_cache_v1"}
    need(ef["locations"] == {k: str(BASE / v) for k, v in locations.items()}, "fixed_locations")
    need(ef["python"] == sf["python"], "same_python_entry")


def main():
    alive()
    raw = CAPSULE_JSON.encode("utf-8")
    need(len(raw) <= 950000 and hashlib.sha256(raw).hexdigest() == CAPSULE_SHA256, "capsule_identity")
    capsule = json.loads(raw)
    need(capsule["schema"] == "hepta.joint-step.byte-capsule.v1"
         and capsule["source_freeze_sha256"] == SOURCE_SHA and capsule["part"] in (0, 1), "capsule_contract")
    part = capsule["part"]
    expected = {"runtime_v1/" + name for name in RUNTIME} if part == 0 else (
        {"source_v1/" + name for name in SCIENCE}
        | {"source_v1/references/" + name for name in REFS}
        | {"execution_v1/" + name for name in EXECUTION}
        | {"receipts_v1/" + name for name in RECEIPTS})
    need(set(capsule["files"]) == expected, "fixed_capsule_member_set")
    files = {}
    for name in sorted(expected):
        alive()
        entry = capsule["files"][name]
        need(type(entry["bytes"]) is int and 0 <= entry["bytes"] <= 512000, "member_size")
        data = base64.b64decode(entry["data_b64"], validate=True)
        validate_ids(identity(data), entry, "member_identity")
        files[name] = data
    need(BASE.resolve(strict=True) == BASE and BASE.is_dir(), "existing_owned_base")
    original = BASE / "runtime_metadata_v1/NUMPY_FILES.json"
    original_before = ordinary(original)
    need(original_before["sha256"] == NUMPY_SHA, "original_metadata_preserved")
    for name in ("run_v1", "child_cache_v1"):
        absent(BASE / name)
    pins = capsule["runtime_pins"]
    need(set(pins) == RUNTIME, "fixed_runtime_names")
    transport = BASE / "byte_transport_v1"
    if part == 0:
        for name in NEW_ROOTS:
            absent(BASE / name)
        absent(transport)
        for name in RUNTIME:
            validate_ids(identity(files["runtime_v1/" + name]), pins[name], "runtime_capsule_pin")
        directories = ["runtime_v1"]
    else:
        for name in NEW_ROOTS:
            if name != "runtime_v1":
                absent(BASE / name)
        need(transport.resolve(strict=True) == transport and transport.is_dir(), "existing_byte_transport")
        absent(transport / "part1_RESULT.json")
        read_runtime(pins)
        verify_source_part(files, pins, capsule["execution_freeze_sha256"])
        directories = ["source_v1", "source_v1/references", "execution_v1", "receipts_v1", "outer_cache_v1"]
    alive()
    if part == 0:
        transport.mkdir(mode=0o700)
    for name in directories:
        alive()
        (BASE / name).mkdir(mode=0o700)
    for name, data in files.items():
        alive()
        path = BASE / name
        with path.open("xb") as stream:
            stream.write(data); stream.flush(); os.fsync(stream.fileno())
        validate_ids(ordinary(path), identity(data), "written_member_readback")
    if part == 1:
        for directory, names in (("source_v1", SCIENCE | {"references"}),
                                 ("source_v1/references", REFS), ("execution_v1", EXECUTION),
                                 ("receipts_v1", RECEIPTS), ("outer_cache_v1", set())):
            need({p.name for p in (BASE / directory).iterdir()} == names, "exact_written_tree")
    runtime_after = read_runtime(pins)
    need(ordinary(original) == original_before, "original_metadata_unchanged")
    alive()
    result = {"schema": "hepta.joint-step.byte-stage-result.v1", "part": part,
              "capsule_sha256": CAPSULE_SHA256, "helper_sha256": capsule["helper_sha256"],
              "source_freeze_sha256": SOURCE_SHA, "members": {n: identity(v) for n, v in files.items()},
              "runtime_after": runtime_after, "original_metadata_before_after_equal": True,
              "ordinary_create_only": True, "candidate_imports": 0, "numerical_execution": 0,
              "wall_seconds_before_result": time.monotonic() - STARTED,
              "cpu_seconds_before_result": time.process_time() - CPU_STARTED}
    path = transport / ("part" + str(part) + "_RESULT.json")
    with path.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, sort_keys=True, indent=2); stream.write("\n"); stream.flush(); os.fsync(stream.fileno())
    alive()
    print(json.dumps({"part": part, "members": len(files), "result_path": str(path),
                      "result_identity": ordinary(path), "candidate_imports": 0}), flush=True)
    alive()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
