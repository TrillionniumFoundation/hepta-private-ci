"""Read-only verification/copy of one already collected application qualification. No library loads."""
import argparse
import hashlib
import struct
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import tarfile
import traceback

ROOT = Path("/home/qian-qi/hepta-cell-fcf2-version-trace-q24-20261223-v1")
C = ROOT / "application-cloud-v1"
OUT = ROOT / "application-retained-v1"
REQUEST = "fcf2-version-trace-cloud-qualification-v1-20261223"
DIGEST = "1bd267a4d5daa3100271d40de5008447fedfc2cd4d48e4718206838cba822b07"
SOURCE = "f0b9e2f6803e8173b0fe06746ba975b8f8f455e128473f6c8932a673bf20bb03"
WRAPPER = "af7a24915627e82420bfe9f241b81624b17b44ee3b28b995fbe9f67cb0d20ebf"
LIBRARY = "160c7044eadcf84925ee2488e5bfd1042c8e76558ddfb5d340e07f60ce1a9668"
SUCCESS = 832

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def unique(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    def bad(_):
        raise ValueError("nonfinite JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)

def read(path, maximum=33554432):
    path = Path(path)
    require(path.is_absolute() and not any(p.is_symlink() for p in (path, *path.parents)), "unsafe source path")
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= maximum, "source extent/type")
        raw = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    current = path.stat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    require(all(getattr(before, k) == getattr(after, k) == getattr(current, k) for k in fields), "source changed")
    require(len(raw) == before.st_size, "source length")
    return raw

def put(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())

def doc(path, value):
    put(path, (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode())


# Reused original artifact-consistency check, not an independent numerical oracle.
def digest(raw):
    return sha(raw)


def load_json(path):
    return unique(read(path, 1048576))


def inspect(root, protocol, library_sha):
    science = root / "science"
    outer = load_json(root / "EXECUTION_RESULT.json")
    result = load_json(science / "RESULT.json")
    terminal = load_json(science / "TERMINAL_GATE.json")
    command = load_json(root / "COMMAND_RETURN.json")
    require(outer["status"] == result["status"] == terminal["status"] == "PASS", "failed result")
    require(command["exit_code"] == 0 and command["timed_out"] is False, "no successful terminal")
    require(command["wall_ns"] < 120000000000, "outer deadline exceeded")
    require(terminal["observed_monotonic_ns"] < terminal["original_deadline_ns"], "inner deadline exceeded")
    require(terminal["result_sha256"] == digest((science / "RESULT.json").read_bytes()), "result changed")
    require(outer["retained_intents"] == outer["retained_returns"] == 220
            and outer["unresolved_dispatch_upper_bound"] == 0, "unresolved or extra calls")
    require(result["summary"]["counts"] == protocol["category_counts"], "category counts differ")
    expected = protocol["native_roster"]
    calls = science / "calls"
    require({p.name for p in calls.iterdir()} == {x["id"] for x in expected}, "call directories differ")
    previous_state = (science / "GENESIS.bin").read_bytes()
    genesis_words = [int.from_bytes(b"HPLVTS01", "little"), 1, 1] + [0] * 69
    require(previous_state == struct.pack("<72Q", *genesis_words), "genesis differs")
    previous_return = 0
    totals = {"native": 0, "success": 0, "refusal": 0, "history": 0}
    for index, declared in enumerate(expected, 1):
        case = calls / declared["id"]
        intent, returned, check = (load_json(case / name) for name in ("INTENT.json", "RETURN.json", "CHECK.json"))
        require(intent["case_id"] == returned["case_id"] == check["case_id"] == declared["id"], "case identity differs")
        require(intent["call_index"] == returned["call_index"] == index, "call order differs")
        require(previous_return <= intent["intent_monotonic_ns"] <= returned["started_monotonic_ns"]
                <= returned["returned_monotonic_ns"], "nonsequential recorded call times")
        previous_return = returned["returned_monotonic_ns"]
        require(returned["return_confirmed"] is True and returned["native_calls"] == 1, "missing return")
        require(returned["return_u32"] == check["return_u32"] == declared["status"], "status differs")
        require(intent["library"]["sha256"] == library_sha
                and returned["library_after"] == intent["library"], "library differs")
        require(check["category"] == declared["category"], "category differs")
        source = (case / "input.frame.bin").read_bytes()
        before = [(case / (name + ".before.bin")).read_bytes() for name in ("input", "output", "workspace")]
        after = [(case / (name + ".after.bin")).read_bytes() for name in ("input", "output", "workspace")]
        require(len(source) == intent["input_bytes"] and digest(source) == intent["input_sha256"], "input identity differs")
        state_hash = hashlib.sha256(b"hepta.learn.version_trace.q24.state.v1\0" + source[256:]).digest()
        require(source[128:160] == state_hash, "predecessor binding differs")
        frame_hash = hashlib.sha256(b"hepta.learn.version_trace.q24.frame.v1\0" + source[:64] + bytes(32) + source[96:]).digest()
        require(source[64:96] == frame_hash, "frame binding differs")
        require(before[0] == bytes([0xD3]) * 16 + source + bytes([0xD3]) * 16, "input guard construction differs")
        require(before[1] == bytes([0xA5]) * (intent["output_capacity"] + 32), "output initial bytes differ")
        require(before[2] == bytes([0xC7]) * (intent["workspace_length"] + 32), "workspace initial bytes differ")
        require(before[0] == after[0] and before[2] == after[2], "input/workspace changed")
        require(after[1][:16] == before[1][:16] and after[1][-16:] == before[1][-16:], "outer output guard changed")
        require([digest(x) for x in after] == returned["after_sha256"], "retained buffers differ")
        require(all(returned["guards"].values()), "recorded guard failed")
        require(check["zero_birth_history"] is (declared["category"] == "history"), "history scope differs")
        if declared["status"] == SUCCESS:
            require(after[1][16 + SUCCESS:] == before[1][16 + SUCCESS:], "long output tail changed")
            output = after[1][16:16 + SUCCESS]
            require(len(output) == SUCCESS and digest(output) == check["output_sha256"], "output identity differs")
            require(output[:8] == b"HPLVTO01" and output[8:192] == source[8:192], "output header differs")
            require(check["integer_full_frame_equal"] is True and check["fraction_arithmetic_equal"] is True,
                    "original comparisons not passed")
            totals["success"] += 1
            if declared["category"] == "history":
                require(source[256:] == previous_state, "history does not use actual predecessor output")
                previous_state = output[192:768]
                history = load_json(case / "HISTORY.json")
                require(history["history_origin"] == "actual chained zero genesis", "history origin differs")
                totals["history"] += 1
        else:
            require(after[1] == before[1] and check["normal_rejection_zero_write"] is True, "refusal wrote output")
            totals["refusal"] += 1
        totals["native"] += 1
    host = load_json(science / "HOST_REJECTIONS.json")
    require([x["id"] for x in host] == protocol["host_roster"], "host roster differs")
    require(all(x["status"] == "REJECTED_BEFORE_DISPATCH" and x["native_calls"] == 0 for x in host),
            "host checks used native calls")
    require(totals == {"native": 220, "success": 164, "refusal": 56, "history": 152}, "counts differ")
    require(digest(previous_state) == result["summary"]["final_state_sha256"], "final chained state differs")
    return totals



def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect-result-sha256", required=True)
    args = parser.parse_args()
    require(not sys.flags.optimize, "unoptimized checker required")
    os.umask(0o077)
    OUT.mkdir(mode=0o700)
    result = {"schema": "hepta.version_trace_q24.collected_application_check.v1", "status": "FAIL",
              "new_compiler_f0": 0, "new_application_f0": 0, "new_numerical_cases": 0,
              "scope": "Transport hashes and reused original retained-artifact consistency; no candidate import, dlopen or numerical replay."}
    try:
        raw_record = read(C / "NORMAL_COLLECT_RESULT_V1.json")
        require(sha(raw_record) == args.collect_result_sha256, "actual collect record identity")
        record = unique(raw_record)
        require(record["ok"] is True, "collect failure")
        record = record["result"]
        require(record["request_id"] == REQUEST and record["digest"] == DIGEST
                and record["state"] == "COLLECTED", "collected identity")
        require(record["effects"]["release"]["status"] == "confirmed"
                and record["receipts"]["release"]["phase"] == "released", "release not confirmed")
        require(record["receipts"]["run"]["state"] == "succeeded"
                and record["receipts"]["run"]["submit_attempts"] == 1
                and record["receipts"]["run"]["cloud_execution_stopped"] is True, "original remote terminal")
        outputs = record["outputs"]
        require(not outputs["missing_expected_artifacts"], "missing artifact")
        names = [f"VERSION_TRACE_QUAL_RAW.part{i:03}" for i in range(8)]
        names += ["VERSION_TRACE_QUAL_ARCHIVE.json", "VERSION_TRACE_QUAL_RESULT.json",
                  "VERSION_TRACE_QUAL_TERMINAL.json", "hepta-input-attestation.json", "hepta-process-resources.json"]
        require(len(outputs["files"]) == 13 and {x["name"] for x in outputs["files"]} == set(names), "artifact inventory")
        retained = {}
        for row in outputs["files"]:
            raw = read(Path(row["path"]), 4194304)
            require(len(raw) == row["bytes"] and sha(raw) == row["sha256"], "collected artifact identity")
            retained[row["name"]] = raw
            put(OUT / "artifacts" / row["name"], raw)
        for name, row in outputs["logs"].items():
            require(name in ("stdout", "stderr"), "unknown stream")
            raw = read(Path(row["path"]), 8388608)
            require(row["complete"] is True and len(raw) == row["bytes"]
                    and sha(raw) == row["sha256"], "cloud log completeness")
            put(OUT / "logs" / (name + ".log"), raw)
        manifest = unique(retained["VERSION_TRACE_QUAL_ARCHIVE.json"])
        require(len(manifest["parts"]) == 8, "part count")
        pieces = []
        for i, row in enumerate(manifest["parts"]):
            require(row["path"] == f"VERSION_TRACE_QUAL_RAW.part{i:03}", "part order")
            raw = retained[row["path"]]
            require(len(raw) == row["bytes"] and sha(raw) == row["sha256"], "part identity")
            pieces.append(raw)
        archive = b"".join(pieces)
        require(len(archive) == manifest["bytes"] <= 33554432
                and sha(archive) == manifest["sha256"], "whole archive identity")
        put(OUT / "QUALIFICATION_RAW_V1.tar.gz", archive)
        expected = {x["path"]: x for x in manifest["members"]}
        require(len(expected) == len(manifest["members"]) <= 8192, "manifest member count")
        bodies = {}
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as stream:
            members = stream.getmembers()
            require(len(members) == len(expected) and sum(x.size for x in members) <= 33554432,
                    "archive membership/expansion")
            for item in members:
                name = PurePosixPath(item.name)
                require(item.isfile() and not name.is_absolute() and ".." not in name.parts
                        and item.name in expected and item.name not in bodies
                        and 0 <= item.size <= 4194304, "unsafe archive member")
                raw = stream.extractfile(item).read()
                row = expected[item.name]
                require(len(raw) == row["bytes"] == item.size and sha(raw) == row["sha256"], "archive member identity")
                bodies[item.name] = raw
                put(OUT / "raw" / item.name, raw)
        final = unique(retained["VERSION_TRACE_QUAL_RESULT.json"])
        terminal = unique(retained["VERSION_TRACE_QUAL_TERMINAL.json"])
        require(final["status"] == terminal["status"] == "PASS"
                and terminal["result_sha256"] == sha(retained["VERSION_TRACE_QUAL_RESULT.json"])
                and terminal["observed_monotonic_ns"] < terminal["original_deadline_ns"], "wrapper final gate")
        require(final["application_f0_call_interval"] == [220, 220] and final["new_compiler_f0"] == 0
                and final["source_manifest_sha256"] == SOURCE and final["library_sha256"] == LIBRARY
                and final["original_child_wall_seconds"] == 120
                and final["retained_qualification_logical_bytes_max"] == 16777216
                and final["observed_calls"] == {"recorded_intents": 220, "verified_return_records": 220,
                                               "observed_unpaired_intents": 0}, "wrapper call/source record")
        require(sha(bodies["CLOUD_WRAPPER.py"]) == WRAPPER, "qualified wrapper identity")
        source_manifest = unique(bodies["input/candidate/SOURCE_MANIFEST_V1.json"])
        require(sha(bodies["input/candidate/SOURCE_MANIFEST_V1.json"]) == SOURCE
                and len(source_manifest["source_files"]) == 17, "scientific source manifest")
        for row in source_manifest["source_files"]:
            require(PurePosixPath(row["path"]).name == row["path"], "scientific source name")
            raw = bodies["input/candidate/source/" + row["path"]]
            require(len(raw) == row["bytes"] and sha(raw) == row["sha256"], "scientific source identity")
        require(sha(bodies["input/build/libversion_trace.so"]) == LIBRARY
                and sha(bodies["input/build/trace.o"]) ==
                "98f5fb74931f65c830df6246c29200ed5cdd2fa183788c23f18f0d4328875485"
                and sha(bodies["input/build/BUILD_RESULT.json"]) ==
                "493f0d73aa75440f483f80e73fdd6c9d937149fea501b723f58b9834a007719c"
                and sha(bodies["input/review/FRAME_CHECK_V1.json"]) ==
                "a69069f7719fe9326dd30f79add968d505ab1ed9b8b7cea472a671e09c23f8d9", "actual build/frame identity")
        require(sha(bodies["original_inputs/APPLICATION_INPUT_V1.tar.gz"]) ==
                "89aa90e0d1ffaa6385507aad3cdcc0df44279db46520c20953b27f80e287634d"
                and sha(bodies["original_inputs/ROOT_QUALIFICATION_SCOPE_GO_V1.json"]) ==
                "c0f90f93ab234341f90bcd8eec990ff334e8820a149f2b14585b5450e1fe384d", "original private inputs")
        inner_manifest = unique(bodies["input/INPUT_CONTENT_MANIFEST_V1.json"])
        require(sha(bodies["input/INPUT_CONTENT_MANIFEST_V1.json"]) ==
                "3e1be6d52ae31c66f97739d2996612231b9a898510032d4a3e78a81376456201", "original content manifest")
        for row in inner_manifest["members"]:
            raw = bodies["input/" + row["path"]]
            require(len(raw) == row["bytes"] and sha(raw) == row["sha256"], "input member changed")
        for label, cap in (("QUALIFICATION", 150), ("ARTIFACT_CHECK", 30)):
            original = unique(bodies[label + ".RETURN.json"])
            require(original["exit_code"] == 0 and original["timed_out"] is False
                    and original["wall_ns"] >= 0
                    and unique(bodies[label + ".BEGIN.json"])["timeout_seconds"] == cap,
                    "outer command or original subprocess cap differs")
            for stream in ("stdout", "stderr"):
                raw = bodies[label + "." + stream]
                require(len(raw) == original[stream]["bytes"] and sha(raw) == original[stream]["sha256"],
                        "outer command stream identity")
        science_rows = [x for x in manifest["members"] if x["path"].startswith("qualification/")]
        require(len(science_rows) <= 4096 and sum(x["bytes"] for x in science_rows) <= 16777216
                and all(x["bytes"] <= 2097152 for x in science_rows), "original scientific retention bound")
        protocol = unique(bodies["input/candidate/source/PROTOCOL.json"])
        totals = inspect(OUT / "raw/qualification", protocol, LIBRARY)
        original_check = unique(bodies["ORIGINAL_ARTIFACT_CHECK.json"])
        require(original_check["status"] == "PASS_READ_ONLY" and original_check["totals"] == totals
                and original_check["host_rejections"] == 6 and original_check["new_native_calls"] == 0
                and sha(bodies["ORIGINAL_ARTIFACT_CHECK.json"]) == final["original_artifact_check_sha256"],
                "original artifact-only result identity")
        expected_science = {x["path"][len("qualification/"):]: x for x in science_rows}
        original_science = original_check["inspected_files"]
        require(len(original_science) == len(expected_science)
                and {x["path"] for x in original_science} == set(expected_science), "original science file inventory")
        for row in original_science:
            expected_row = expected_science[row["path"]]
            require(row["bytes"] == expected_row["bytes"] and row["sha256"] == expected_row["sha256"],
                    "original science file changed after checking")
        attestation = unique(retained["hepta-input-attestation.json"])
        require(attestation["all_file_bytes_verified_before_child"] is True
                and attestation["all_file_bytes_unchanged_after_child"] is True
                and attestation["router_binding"]["task_id"] == REQUEST
                and attestation["router_binding"]["intent_sha256"] == DIGEST
                and attestation["manifest_sha256"] == "4b56d7a61556a20f4345ebe927df0e8c31d5faf8fc3e4ce21696a18aa737cfa1"
                and attestation["files"] == record["intent"]["private_input_files"], "private input attestation")
        resources = unique(retained["hepta-process-resources.json"])
        require(resources["code_sha256"] == WRAPPER
                and resources["actual_rlimits"]["FSIZE"] == [4194304, 4194304]
                and resources["actual_rlimits"]["CPU"] == [550, 560]
                and resources["actual_rlimits"]["AS"] == [17179869184, 17179869184], "actual process profile")
        for name, raw in bodies.items():
            require(read(OUT / "raw" / name) == raw, "retained copy changed during check")
        result.update(status="PASS_READ_ONLY", artifacts=13, original_members=len(expected),
                      copied_logical_bytes=sum(len(x) for x in bodies.values()),
                      candidate_sources=17, original_application_f0=220, original_host_rejections=6,
                      reused_original_artifact_consistency=totals, scientific_files=len(science_rows),
                      scientific_logical_bytes=sum(x["bytes"] for x in science_rows),
                      archive={"bytes": len(archive), "sha256": sha(archive)},
                      library_sha256=LIBRARY, original_frame_review_incremental_stack_bytes=29232,
                      authoritative_release=record["receipts"]["release"])
    except BaseException:
        result["error"] = traceback.format_exc()
    doc(OUT / "ARTIFACT_CHECK_V1.json", result)
    print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if result["status"] == "PASS_READ_ONLY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
