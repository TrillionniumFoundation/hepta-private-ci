"""Verify the original LocalAttempt CI archive without executing archived code."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
import zipfile

HEAD = "47c0e41b80ee2ee238d6dc299bb4df094e2ff3f9"
TREE = "2359c5848bd5bdb9ca0a00ca6e6b0982392c9515"
BASE = "7e675161a3c9c8c3b7985389c7c63d41de622323"
RUN = 53252209988
JOB = 164911860770
ARTIFACT = 18447820152
EXECUTION = "cell-rsi-d053-local-attempt-gh-53252209988-1"
ZIP_SHA = "3fb5b02ae8557a3bf3c25927ad9354b4191bc09886b0844872468bdf49fc13cc"
WORKFLOW_SHA = "e11a879342dd678a1ed09bf80fc6fe829d076233fc1d7e98ffcd8fc001ff10ad"
INPUT_SHA = "838bdeaca94175797a70fad59c4c45d420927d133c4c78fbb464992e108fa3a9"
DELIVERY_SHA = "9e54dadf4b407c3dccf045ec0dc3b9a9c384b34ee43fdf37bcd578f49503aa42"
LOG_SHA = "b98ecf38687820462ca1327de0442b9f5b536ff7497b02bcb80d9138b093a6aa"
BINARY_NAMES = {"run/verify_local_attempt", "run/verify_wire_vectors"}


def identity(data):
    return {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "git_blob_sha1": hashlib.sha1(
            ("blob " + str(len(data)) + "\0").encode("ascii") + data
        ).hexdigest(),
    }


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result


def decode(data):
    return json.loads(data.decode("utf-8"), object_pairs_hook=no_duplicates)


def require(value, message):
    if not value:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--capsule", type=Path, required=True)
    parser.add_argument("--workflow", type=Path, required=True)
    args = parser.parse_args()
    root = args.root
    archive_path = root / "local_attempt_47c0e41b_run_53252209988_attempt_1.zip"
    archive = archive_path.read_bytes()
    archive_id = identity(archive)
    require(archive_id["bytes"] == 3174940, "archive byte count")
    require(archive_id["sha256"] == ZIP_SHA, "archive SHA256")

    with zipfile.ZipFile(archive_path) as z:
        infos = z.infolist()
        names = [info.filename for info in infos]
        require(len(names) == 27 and len(set(names)) == 27, "archive member inventory")
        for info in infos:
            path = PurePosixPath(info.filename)
            require(
                not path.is_absolute()
                and ".." not in path.parts
                and str(path) == info.filename
                and not info.is_dir(),
                "unsafe member path",
            )
            file_type = stat.S_IFMT(info.external_attr >> 16)
            require(file_type in (0, stat.S_IFREG), "nonregular archive member")
        raw = {info.filename: z.read(info) for info in infos}
        require(sum(map(len, raw.values())) == 11684670, "uncompressed byte count")
    ids = {name: identity(data) for name, data in raw.items()}
    output = decode(raw["run/OUTPUT_MANIFEST_R1.json"])
    require(output["execution_id"] == EXECUTION, "output execution identity")
    output_names = [item["name"] for item in output["files"]]
    require(len(output_names) == 19 and len(set(output_names)) == 19, "output inventory")
    require(
        {name for name in names if name.startswith("run/")}
        == {"run/" + name for name in output_names} | {"run/OUTPUT_MANIFEST_R1.json"},
        "output manifest completeness",
    )
    for item in output["files"]:
        require(
            ids["run/" + item["name"]]
            == {key: item[key] for key in ("bytes", "sha256", "git_blob_sha1")},
            "output identity mismatch: " + item["name"],
        )

    inp = decode(raw["INPUT_MANIFEST_R1.json"])
    require(ids["INPUT_MANIFEST_R1.json"]["sha256"] == INPUT_SHA, "input manifest pin")
    require(ids["DELIVERY_MANIFEST_R1.json"]["sha256"] == DELIVERY_SHA, "delivery pin")
    for name in ("INPUT_MANIFEST_R1.json", "DELIVERY_MANIFEST_R1.json"):
        require(raw[name] == (args.capsule / name).read_bytes(), "original manifest bytes")
    require(inp["base_commit"] == BASE, "base identity")
    require(inp["required_rustc_release"] == "1.96.0", "required compiler identity")
    expected_inputs = {}
    for item in inp["files"]:
        name = item["name"]
        require(name not in expected_inputs, "duplicate input name")
        expected_inputs[name] = {key: item[key] for key in ("bytes", "sha256", "git_blob_sha1")}
        require(ids["run/" + name] == expected_inputs[name], "input hash: " + name)
        require(raw["run/" + name] == (args.capsule / name).read_bytes(), "input bytes: " + name)
    require(len(expected_inputs) == 6, "six frozen inputs")

    delivery = decode(raw["DELIVERY_MANIFEST_R1.json"])
    require(len(delivery["files"]) == 13, "thirteen delivery children")
    for item in delivery["files"]:
        require(
            identity((args.capsule / item["path"]).read_bytes())
            == {key: item[key] for key in ("bytes", "sha256", "git_blob_sha1")},
            "frozen capsule delivery: " + item["path"],
        )

    require(ids["executed_workflow.yml"]["sha256"] == WORKFLOW_SHA, "workflow pin")
    require(raw["executed_workflow.yml"] == args.workflow.read_bytes(), "workflow bytes")
    require(
        ids["project_rust_toolchain.toml"]["git_blob_sha1"]
        == "917d2492264a35bc9c0feaef41878d8825870866",
        "project toolchain source pin",
    )
    source = decode(raw["SOURCE.json"])
    require(source == {"source_sha": HEAD, "source_tree": TREE, "input_base_sha": BASE},
            "source commit and tree")
    start = decode(raw["START.json"])
    job = decode(raw["JOB_STATUS.json"])
    for value in (start, job):
        require(value["source_sha"] == HEAD, "execution head")
        require(value["run_id"] == str(RUN) and value["run_attempt"] == "1", "run identity")
    require(start["status"] == "started" and start["production_integration"] is False,
            "start identity")
    require(job["job_status_before_upload"] == "success", "job outcome")

    result = decode(raw["run/RESULT_LOCAL_ATTEMPT_R1.json"])
    require(result["execution_id"] == EXECUTION and result["status"] == "passed",
            "result identity and outcome")
    require(result["tests"] == {"passed": 10, "failed": 0, "ignored": 0}, "ten Rust tests")
    wire = {"status": "passed", "records": 44, "valid": 8, "invalid": 36}
    require(result["wire_vectors"] == wire, "wire result")
    require(decode(raw["run/wire_vectors.stdout"]) == wire, "actual wire stdout")
    require("10 passed; 0 failed; 0 ignored;" in raw["run/tests.stdout"].decode(),
            "actual test stdout")
    for key in ("source_unchanged", "manifest_unchanged", "compiled_source_unchanged"):
        require(result[key] is True, key)
    for key in ("input_before", "input_after", "compiled_source_after"):
        require(result[key] == expected_inputs, "result input identity: " + key)
    for key in ("manifest_before", "manifest_after"):
        require(result[key] == ids["INPUT_MANIFEST_R1.json"], "result manifest identity")
    compiler_version = raw["run/compiler_version.stdout"].decode()
    require(result["compiler_version"] == compiler_version, "compiler version bytes")
    require("\nrelease: 1.96.0\n" in compiler_version, "actual required release")
    require("host: x86_64-unknown-linux-gnu\n" in compiler_version, "compiler host")
    require(result["test_binary"] == ids["run/verify_local_attempt"], "test binary")
    require(result["wire_binary"] == ids["run/verify_wire_vectors"], "wire binary")
    labels = ["compiler_version", "compile", "tests", "compile_wire", "wire_vectors"]
    require([cmd["label"] for cmd in result["commands"]] == labels, "command sequence")
    for cmd in result["commands"]:
        require(cmd["exit_code"] == 0 and cmd["timed_out"] is False, "command failure")
        require(type(cmd["host_wall_ns"]) is int and cmd["host_wall_ns"] >= 0,
                "command time field")
        for stream in ("stdout", "stderr"):
            require(
                cmd[stream] == ids["run/" + cmd["label"] + "." + stream],
                "command output hash: " + cmd["label"],
            )
    require("--edition=2024" in result["commands"][1]["argv"], "Rust edition")
    require("--test" in result["commands"][1]["argv"], "Rust test compilation")
    require("overflow-checks=yes" in result["commands"][1]["argv"], "overflow checks")
    require("overflow-checks=yes" in result["commands"][3]["argv"], "wire overflow checks")
    for key in ("new_hia_calls", "new_model_calls", "new_independent_histories"):
        require(type(result[key]) is int and result[key] == 0, "no extra work: " + key)
    for key in ("production_integration", "cargo_suite"):
        require(result[key] is False, "qualification scope: " + key)

    log = (root / "GITHUB_JOB_LOG_DECODED.txt").read_bytes()
    require(identity(log)["sha256"] == LOG_SHA, "decoded original job log")
    log_text = log.decode()
    require(EXECUTION in log_text, "original runner result in log")
    require("rustc 1.96.0" in log_text, "original compiler result in log")

    text_names = sorted(set(raw) - BINARY_NAMES)
    for name in text_names:
        raw[name].decode("utf-8")
    original = root / "original"
    require(not original.exists(), "refuse to overwrite original extraction")
    report_path = root / "INDEPENDENT_READBACK_R1.json"
    require(not report_path.exists(), "refuse to overwrite verification report")
    original.mkdir()
    for name in text_names:
        destination = original / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(raw[name])

    report = {
        "schema": "hepta.local-attempt-ci-independent-readback.v1",
        "readback_execution_id": EXECUTION + "-independent-readback-r1",
        "checked_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "passed",
        "run_id": RUN, "job_id": JOB, "run_attempt": 1, "artifact_id": ARTIFACT,
        "source_sha": HEAD, "source_tree": TREE, "base_commit": BASE,
        "original_execution_id": EXECUTION,
        "original_run_url": "https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/" + str(RUN),
        "archive": {"name": archive_path.name, **archive_id},
        "archive_members": len(raw),
        "archive_uncompressed_bytes": sum(map(len, raw.values())),
        "original_text_members_extracted": len(text_names),
        "original_text_bytes_extracted": sum(len(raw[name]) for name in text_names),
        "all_output_manifest_entries_verified": len(output_names),
        "all_frozen_input_files_byte_equal": len(expected_inputs),
        "all_frozen_capsule_files_hash_equal": len(delivery["files"]) + 1,
        "original_manifests_byte_equal": True,
        "original_workflow_byte_equal": True,
        "source_tree_and_run_bound": True,
        "compiler_version": compiler_version,
        "compiler_executable_identity_reported_by_original_runner": result["compiler"],
        "compiler_executable_available_for_independent_rehash": False,
        "test_binary_independently_rehashed": ids["run/verify_local_attempt"],
        "wire_binary_independently_rehashed": ids["run/verify_wire_vectors"],
        "original_tests": result["tests"],
        "original_wire_vectors": result["wire_vectors"],
        "original_command_outcomes": [
            {key: cmd[key] for key in ("label", "exit_code", "timed_out", "host_wall_ns")}
            for cmd in result["commands"]
        ],
        "original_wrapper_host_wall_ns": result["wrapper_host_wall_ns"],
        "host_times_are_not_cell_or_ndu_costs": True,
        "source_before_after_and_compiled_source_fields_match_archive": True,
        "manifest_before_after_fields_match_archive": True,
        "decoded_github_job_log": identity(log),
        "members": [{"name": name, **ids[name]} for name in sorted(ids)],
        "scope": {
            "new_hia_calls_in_original_ci": 0,
            "new_model_calls_in_original_ci": 0,
            "new_independent_histories_in_original_ci": 0,
            "archived_elf_executions_by_this_readback": 0,
            "github_reruns_requested": 0,
            "original_python_model_reexecuted": False,
            "production_integration": False,
            "cargo_or_just_test_qualification": False,
            "old_q61_r2_unknown_job_resolved": False,
            "original_frozen_draft_manifest_modified": False,
        },
    }
    encoded = (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode()
    with report_path.open("xb") as stream:
        stream.write(encoded)
    print(json.dumps({
        "status": "passed",
        "report": str(report_path),
        "report_identity": identity(encoded),
        "original_result_identity": ids["run/RESULT_LOCAL_ATTEMPT_R1.json"],
        "verified_output_files": len(output_names),
        "verified_inputs": len(expected_inputs),
        "archived_elf_executions": 0,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()

