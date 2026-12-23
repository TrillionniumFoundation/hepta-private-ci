"""Build two bounded plain-byte transfer requests; never import scientific code."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path

SOURCE_SHA = "26790f10dd98f3ad6fbf0c382ecc4abb7772f13bb2454c054772872f6ea1fe35"
PREFIX = Path("/home/qian-qi/.cache/ndu-joint-step-qualification-282018167c22-v1")
RUNTIME = {"RUNTIME_BASE.json", "RUNTIME_EXTRA.json", "NUMPY_FILES.json", "NUMPY_METADATA_ACTUAL.json"}
EXECUTION = {"collect_once.py", "ownership.py", "EXECUTION_PROTOCOL_ZH.md", "EXECUTION_FREEZE.json"}


def need(ok, label):
    if not ok:
        raise ValueError(label)


def identity(data):
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def read(path):
    need(path.is_file() and not path.is_symlink() and path.resolve(strict=True) == path, "ordinary_input")
    return path.read_bytes()


def save(path, data):
    with path.open("xb") as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    need(read(path) == data, "local_output_readback")
    return identity(data)


def encoded(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n").encode()


def validate_publication(value, kind, key, sha):
    need(value["schema"] == "hepta.joint-step." + kind + "-publication.v1"
         and value[key] == sha and value["all_source_readbacks_equal"] is True
         and value["git_ref_exit_code"] == 0 and value["git_ref_matches_commit"] is True,
         "actual_" + kind + "_publication")


def build(root, part, science_publication, execution_publication):
    source_path = root / "source/SOURCE_FREEZE.json"
    source_bytes = read(source_path)
    need(identity(source_bytes)["sha256"] == SOURCE_SHA, "fixed_science_freeze")
    source = json.loads(source_bytes)
    helper_path = root / "preparation/stage_bytes.py"
    helper = read(helper_path)
    observed = {source_path: source_bytes, helper_path: helper}
    runtime_pins = {Path(pin["path"]).name: {k: pin[k] for k in ("bytes", "sha256")}
                    for pin in source["runtime_manifests"].values()}
    need(set(runtime_pins) == RUNTIME, "fixed_runtime_set")
    local_files = {}
    execution_sha = None
    expected_members = {}
    if part == 0:
        local_files = {"runtime_v1/" + name: root / "runtime" / name for name in sorted(RUNTIME)}
        expected_members = {"runtime_v1/" + name: runtime_pins[name] for name in RUNTIME}
    else:
        need(science_publication is not None and execution_publication is not None, "both_actual_publications")
        local_files.update({"source_v1/" + name: root / "source" / name
                            for name in sorted(set(source["sources"]) | {"SOURCE_FREEZE.json"})})
        local_files.update({"source_v1/references/" + name: root / "source/references" / name
                            for name in sorted(source["references"])})
        local_files.update({"execution_v1/" + name: root / "execution" / name for name in sorted(EXECUTION)})
        local_files.update({"receipts_v1/SCIENCE_PUBLICATION.json": science_publication,
                            "receipts_v1/EXECUTION_PUBLICATION.json": execution_publication})
        ef_bytes = read(root / "execution/EXECUTION_FREEZE.json")
        execution_sha = identity(ef_bytes)["sha256"]
        ef = json.loads(ef_bytes)
        science_receipt = read(science_publication)
        execution_receipt = read(execution_publication)
        validate_publication(json.loads(science_receipt), "science", "source_freeze_sha256", SOURCE_SHA)
        validate_publication(json.loads(execution_receipt), "execution", "execution_freeze_sha256", execution_sha)
        need(identity(science_receipt) == {k: ef["science_publication"][k] for k in ("bytes", "sha256")},
             "same_science_receipt")
        need(identity(source_bytes) == {k: ef["science_freeze"][k] for k in ("bytes", "sha256")},
             "same_science_freeze")
        expected_members.update({"source_v1/" + name: pin for name, pin in source["sources"].items()})
        expected_members["source_v1/SOURCE_FREEZE.json"] = identity(source_bytes)
        expected_members.update({"source_v1/references/" + name: pin for name, pin in source["references"].items()})
        expected_members.update({"execution_v1/" + name: pin for name, pin in ef["sources"].items()})
        expected_members["execution_v1/EXECUTION_FREEZE.json"] = identity(ef_bytes)
        expected_members["receipts_v1/SCIENCE_PUBLICATION.json"] = identity(science_receipt)
        expected_members["receipts_v1/EXECUTION_PUBLICATION.json"] = identity(execution_receipt)
    need(set(local_files) == set(expected_members), "complete_fixed_member_binding")
    rows = {}
    for relative, path in sorted(local_files.items()):
        data = read(path); observed[path] = data
        need(len(data) <= 512000, "single_member_size")
        need(identity(data) == {k: expected_members[relative][k] for k in ("bytes", "sha256")},
             "frozen_member_pin")
        rows[relative] = {**identity(data), "data_b64": base64.b64encode(data).decode("ascii")}
    capsule = dict(schema="hepta.joint-step.byte-capsule.v1", part=part, source_freeze_sha256=SOURCE_SHA,
                   execution_freeze_sha256=execution_sha, helper_sha256=identity(helper)["sha256"],
                   runtime_pins=runtime_pins, files=rows)
    capsule_bytes = encoded(capsule)
    capsule_id = identity(capsule_bytes)
    stdin = ("CAPSULE_JSON = " + repr(capsule_bytes.decode("ascii")) + "\n"
             + "CAPSULE_SHA256 = " + repr(capsule_id["sha256"]) + "\n").encode() + helper
    need(len(capsule_bytes) <= 950000 and len(stdin) <= 983040, "bounded_capsule_and_H_stdin")
    staging = root / "staging"
    staging.mkdir(exist_ok=True)
    need(staging.resolve(strict=True) == staging and staging.is_dir(), "owned_staging_directory")
    output = staging / ("part" + str(part))
    output.mkdir()
    outputs = {}
    outputs["CAPSULE.json"] = save(output / "CAPSULE.json", capsule_bytes)
    outputs["STDIN.py"] = save(output / "STDIN.py", stdin)
    request = dict(host="rog", executable="/usr/bin/python3.14", args=["-I", "-S", "-B", "-"],
                   stdin=stdin.decode("utf-8"), cwd="/home/qian-qi",
                   idempotency_key="ndu-joint-step-282018167c22-byte-stage-part" + str(part) + "-v1",
                   timeout_seconds=60, memory_max_bytes=536870912, cpu_quota_percent=100, nice=10)
    outputs["REQUEST.private.json"] = save(output / "REQUEST.private.json", encoded(request))
    need(all(read(path) == data for path, data in observed.items()), "all_inputs_before_after_equal")
    manifest = dict(schema="hepta.joint-step.byte-capsule-build.v1", part=part, outputs=outputs,
                    inputs=[dict(path=str(p), **identity(b)) for p, b in sorted(observed.items())],
                    members={name: {k: row[k] for k in ("bytes", "sha256")} for name, row in rows.items()},
                    helper_sha256=identity(helper)["sha256"], input_before_after_equal=True,
                    candidate_imports=0, numerical_execution=0, H_called=False)
    final = save(output / "MANIFEST.json", encoded(manifest))
    print(json.dumps(dict(part=part, output=str(output), manifest=final,
                          capsule_bytes=len(capsule_bytes), H_stdin_bytes=len(stdin),
                          members=len(rows), candidate_imports=0, H_called=False)), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--part", type=int, choices=(0, 1), required=True)
    parser.add_argument("--science-publication", type=Path)
    parser.add_argument("--execution-publication", type=Path)
    args = parser.parse_args()
    build(args.root.resolve(strict=True), args.part, args.science_publication, args.execution_publication)


if __name__ == "__main__":
    main()
