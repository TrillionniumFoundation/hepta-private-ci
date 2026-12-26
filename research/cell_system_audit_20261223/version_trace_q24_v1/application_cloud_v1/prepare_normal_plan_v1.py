"""Create exact private-input and read-only plan requests after a root scope review; no allocation or execution."""
import argparse
import hashlib
import json
from pathlib import Path
import stat
HERE = Path("/home/qian-qi/hepta-cell-fcf2-version-trace-q24-20261223-v1/application-cloud-v1")
PACK = HERE.parent / "application-preparation-v1/APPLICATION_INPUT_V1.tar.gz"
REQUEST_ID = "fcf2-version-trace-cloud-qualification-v1-20261223"
WRAPPER_SHA = "af7a24915627e82420bfe9f241b81624b17b44ee3b28b995fbe9f67cb0d20ebf"
MANIFEST_SHA = "732db3c9853b08dc2a69525478416e4e73842219c298dd856181923816ab4c7b"
PACK_SHA = "89aa90e0d1ffaa6385507aad3cdcc0df44279db46520c20953b27f80e287634d"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 4194304,
            "private input is not an admissible regular file")
    raw = path.read_bytes()
    after = path.lstat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "input changed during read")
    return raw


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(path, expected):
    raw = read(path)
    require(digest(raw) == expected, "input identity differs: " + str(path))
    return {"name": path.name, "path": str(path), "bytes": len(raw), "sha256": expected}, raw


def put(name, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    path = HERE / name
    with path.open("xb") as stream:
        stream.write(raw)
    return {"path": str(path), "bytes": len(raw), "sha256": digest(raw)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scope-go", required=True, type=Path)
    parser.add_argument("--scope-go-sha256", required=True)
    args = parser.parse_args()
    require(__debug__, "optimized preparation not allowed")
    expected_go = HERE / "ROOT_QUALIFICATION_SCOPE_GO_V1.json"
    require(args.scope_go == expected_go and len(args.scope_go_sha256) == 64,
            "unexpected root scope file or digest")
    source, _ = identity(HERE / "CLOUD_QUALIFICATION_V1.py", WRAPPER_SHA)
    _, frozen = identity(HERE / "SOURCE_MANIFEST_V1.json", MANIFEST_SHA)
    frozen_value = json.loads(frozen)
    for row in frozen_value["files"]:
        actual = read(Path(row["path"]))
        require(len(actual) == row["bytes"] and digest(actual) == row["sha256"], "frozen wrapper input changed")
    packet, packet_raw = identity(PACK, PACK_SHA)
    require(len(packet_raw) == 120102, "packet size differs")
    go, go_raw = identity(expected_go, args.scope_go_sha256)
    require(len(go_raw) <= 16384, "root scope file exceeds frozen envelope")
    approval = json.loads(go_raw)
    fields = json.loads(read(HERE / "ROOT_SCOPE_FIELDS_V1.json"))
    for key in ("stage", "source_manifest_sha256", "build_result_sha256",
                "library_sha256", "object_sha256", "frame_review_sha256",
                "compiler_f0_max", "application_f0_exact", "host_rejections_exact",
                "qualification_child_wall_seconds", "retained_qualification_logical_bytes_max",
                "maximum_native_call_stack_bytes"):
        require(type(approval.get(key)) is type(fields[key]) and approval[key] == fields[key],
                "actual root scope differs: " + key)
    require(approval.get("execute_authorized") is False, "this preparation expects scope review, not an execute permit")
    inputs = [packet, go]
    total = sum(row["bytes"] for row in inputs)
    require(total <= 136486 and total <= 8388608 and all(row["bytes"] <= 4194304 for row in inputs),
            "task's stricter private-input envelope exceeded")
    manifest = {"schema": "hepta-private-input-manifest-v1", "owning_task": REQUEST_ID,
                "is_private": True, "license_name": "private-task-research-use",
                "total_bytes": total, "files": inputs}
    manifest_result = put("PRIVATE_INPUT_MANIFEST_V1.json", manifest)
    plan = json.loads(read(HERE / "EXECUTION_PLAN_V1.json"))
    request = plan["normal_plan_request_candidate"]
    require(request["args"][:11] == ["plan", "--provider", "colab", "--account", "qiqian",
                                    "--accelerator", "cpu", "--timeout", "600", "--json", "--request-id"],
            "normal read-only plan request changed")
    require(request["args"][11] == REQUEST_ID
            and request["idempotency_key"] == "fcf2-version-trace-cloud-qualification-plan-v1-20261223",
            "normal plan identity changed")
    require("hepta-input-attestation.json" not in request["args"]
            and "hepta-process-resources.json" not in request["args"], "reserved planner names supplied")
    request_result = put("READONLY_PLAN_REQUEST_V1.json", request)
    result = {"status": "INPUTS_FROZEN_NORMAL_PLAN_NOT_STARTED",
              "source": source, "input_files": inputs, "total_private_input_bytes": total,
              "private_input_manifest": manifest_result, "normal_plan_request": request_result,
              "task_stricter_caps": {"single_file_bytes": 4194304, "total_bytes": 8388608},
              "actual_release_cap_note": "Root observed current total private-input cap 64MiB. The 8MiB field is only this task's stricter bound; actual plan must be retained.",
              "actual_plan_digest": None, "new_allocation": 0, "new_compiler_f0": 0,
              "new_application_f0": 0, "candidate_imports": 0,
              "scope_go_sha256": args.scope_go_sha256, "execute_authorized": False}
    result_file = put("PLAN_INPUTS_VERIFIED_V1.json", result)
    print(json.dumps({"result": result_file, "manifest": manifest_result, "request": request_result,
                      "actual_private_input_bytes": total, "new_allocation": 0, "new_application_f0": 0}))


if __name__ == "__main__":
    main()
