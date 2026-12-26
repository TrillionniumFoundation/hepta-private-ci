"""Reassemble and inspect retained original bytes only; imports only stdlib."""
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import tarfile
import time
import traceback

REQUEST = "cell-fcf2-mem-direct-quarter-build-v1"
DIGEST = "eb69b8b4dd26cf26e08abd8b1e289c79f09587e4df6bd420bf46afddfe52bb90"
COLLECT = Path("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/1a2a705f6a3-d253-19969/stdout.log")
COLLECT_SHA = "36b9bdabd1cad4923ac6b8da503bfcc80536d263a2f209c31b266bc03e98cbff"
SOURCE_SHA = "25326d9b008939fc615848ed321fe169b742fe6d87c823da6bd82beda255c51e"
PREPARED_SHA = "f90bda06e2956520699ba27b90486bd5b0e8a96c495cb754094c522b1fada0d8"
PROGRAM_SHA = "63a91f2c3ccc03de14f008190b11100180b68ac2acfa5d762cb0b97cb5e405ec"
B3_SHA = "8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"
ARCHIVE_SHA = "3dee106168542a1fb61e7e6fe6698a2e735d89a98586a42054fe284b27598218"
FIELDS = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
PARTS = [f"MEM_DIRECT_QUARTER_BUILD_RAW.part{i:03}" for i in range(8)]
FIXED = {
    "MEM_DIRECT_QUARTER_BUILD_ARCHIVE.json": (61438, "695a842007ae03ef8e742cfc934d709fe9aa2226f6cf4b9a0444489415c68406"),
    "MEM_DIRECT_QUARTER_BUILD_RESULT.json": (3386, "abeaa62bc668d8dfa45ca5b0d5098e239e7acf465d56440c53ddd7f8a7b623ea"),
    "MEM_DIRECT_QUARTER_BUILD_TERMINAL.json": (302, "7f3ab4deeadd2bb379c9300a36fd68fbb012a3014837d27362e11f6c1325f7e3"),
    "hepta-input-attestation.json": (1371, "2b989f3fc5fbefa48b7cf867f3e82fb7f7a29eddc0515c62299c77f22daa2eaa"),
    "hepta-process-resources.json": (1080, "c6db698a616f530268c39dc8b0efc897872a1823a341a74c2eda98c869a7fbfc"),
}
ACTUAL = {
    "build/BUILD_RESULT.json": (3625, "6d648b23bfa7a50c6e126fac4265ae47a066501a1d26fe8e9380934694f79509"),
    "build/libmem_direct_quarter.so": (17256, "aeeeaf8824a93a13626c59d3bc26d91c7485c9111919a6049e0f19c052830571"),
    "build/direct_quarter.o": (8016, "d4d54fbfc7dffae146e0f5f375c52260ea0044fe58b27c8141e81f4223fb1b11"),
}

def need(value, message):
    if not value:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def unique_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: need(False, "nonfinite JSON"))

def no_symlink(path):
    need(path.is_absolute() and ".." not in path.parts, "absolute normalized path")
    for item in (path, *path.parents):
        need(not item.is_symlink(), "symlink in path")

def read_pin(pin, maximum):
    path = Path(pin["path"])
    no_symlink(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "single-link regular file")
        need(type(pin["bytes"]) is int and 0 <= pin["bytes"] <= maximum
             and before.st_size == pin["bytes"], "file extent")
        raw = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    current = path.lstat()
    identity = tuple(getattr(before, key) for key in FIELDS)
    need(identity == tuple(getattr(after, key) for key in FIELDS)
         == tuple(getattr(current, key) for key in FIELDS), "original changed during read")
    need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "original byte identity")
    return raw, identity

def put(path, raw):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    no_symlink(path)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())

def document(path, value):
    put(path, (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode())

def relative(name):
    need(type(name) is str and name and "\\" not in name and "\0" not in name, "member name")
    path = PurePosixPath(name)
    need(not path.is_absolute() and name == path.as_posix()
         and all(part not in ("", ".", "..", "__pycache__") for part in path.parts)
         and path.suffix != ".pyc", "safe normalized member name")
    return path

def actual_pin(path, raw):
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    need(__debug__, "unoptimized Python")
    os.umask(0o077)
    out = args.output
    no_symlink(out)
    need(not out.exists(), "create-only output")
    out.mkdir(mode=0o700)
    started = time.monotonic_ns()
    deadline = started + 60_000_000_000
    answer = {"schema": "hepta.mem.direct-quarter.retained-collection.v1",
              "status": "FAIL", "new_compiler_calls": 0, "new_application_calls": 0,
              "candidate_imports": 0, "scientific_execution": False,
              "authority_scope": "Original root-checked SDK receipt; no cryptographic provider attestation claim."}
    try:
        collect_pin = {"path": str(COLLECT), "bytes": 24637, "sha256": COLLECT_SHA}
        collect_raw, collect_identity = read_pin(collect_pin, 65536)
        envelope = unique_json(collect_raw)
        need(envelope["ok"] is True, "SDK collection failed")
        record = envelope["result"]
        need(record["request_id"] == REQUEST and record["digest"] == DIGEST
             and record["state"] == "COLLECTED" and record["provider"] == "colab"
             and record["outcome"]["compute_succeeded"] is True, "actual collection scope")
        observation = record["receipts"]["observation"]
        need(observation["job_id"] == "aef9eff5-9a34-4fd9-a41c-c2a8ecf8441a"
             and observation["state"] == "succeeded" and observation["submit_attempts"] == 1
             and observation["cloud_execution_stopped"] is True
             and record["receipts"]["release"]["phase"] == "released"
             and record["effects"]["release"]["status"] == "confirmed", "provider/release terminal")
        need(record["input_verification"]["state"] == "all_private_bytes_verified_before_and_after_child"
             and record["outputs"]["missing_expected_artifacts"] == [], "private input and artifact gates")
        rows = record["outputs"]["files"]
        need(len(rows) == 13 and {r["name"] for r in rows} == set(PARTS) | set(FIXED), "exact 13 artifacts")
        artifacts, identities, pins = {}, {}, {}
        artifact_root = Path(record["outputs"]["directory"]) / "artifacts"
        for row in rows:
            name = row["name"]
            need(Path(row["path"]) == artifact_root / name, "collected artifact location")
            body, identity = read_pin(row, 4 << 20)
            if name in FIXED:
                need((len(body), sha(body)) == FIXED[name], "root actual artifact pin")
            artifacts[name], identities[name], pins[name] = body, identity, row
        need(sum(map(len, artifacts.values())) == 2839864, "actual collected byte sum")
        document(out / "ORIGINAL_PINS.json", {"collection": collect_pin, "artifacts": rows})
        put(out / "collection.stdout.json", collect_raw)
        for name, body in artifacts.items():
            put(out / "artifacts" / name, body)
        log_pins = record["outputs"]["logs"]
        need(set(log_pins) == {"stdout", "stderr"}, "exact SDK log streams")
        log_before = {}
        for name, pin in log_pins.items():
            need(pin["complete"] is True, "complete cloud log")
            body, identity = read_pin(pin, 65536)
            log_before[name] = (body, identity)
            put(out / "logs" / (name + ".log"), body)
        archive = unique_json(artifacts["MEM_DIRECT_QUARTER_BUILD_ARCHIVE.json"])
        need([r["path"] for r in archive["parts"]] == PARTS, "part order")
        for row in archive["parts"]:
            need((len(artifacts[row["path"]]), sha(artifacts[row["path"]]))
                 == (row["bytes"], row["sha256"]), "part inventory mismatch")
        compressed = b"".join(artifacts[name] for name in PARTS)
        need(len(compressed) == archive["bytes"] == 2772287
             and sha(compressed) == archive["sha256"] == ARCHIVE_SHA, "whole compressed archive")
        put(out / "BUILD_RAW_V1.tar.gz", compressed)
        expected = archive["members"]
        need(len(expected) == 324 and len({r["path"] for r in expected}) == 324
             and sum(r["bytes"] for r in expected) == 8343286, "actual member inventory")
        for row in expected:
            relative(row["path"])
            need(type(row["bytes"]) is int and 0 <= row["bytes"] <= (4 << 20), "member extent")
        with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode="rb") as stream:
            tar_raw = stream.read((64 << 20) + 1)
        need(len(tar_raw) <= (64 << 20), "bounded gzip expansion including headers")
        payloads = {}
        with tarfile.open(fileobj=io.BytesIO(tar_raw), mode="r:") as tar:
            for member in tar:
                need(len(payloads) < 324, "extra archive member")
                name = member.name
                relative(name)
                need(member.isfile() and not member.issparse() and not member.pax_headers
                     and member.linkname == "" and 0 <= member.size <= (4 << 20)
                     and name not in payloads, "ordinary unique archive member")
                stream = tar.extractfile(member)
                need(stream is not None, "missing member body")
                body = stream.read((4 << 20) + 1)
                need(len(body) == member.size, "member body extent")
                payloads[name] = body
        need(set(payloads) == {r["path"] for r in expected}, "whole member set")
        for row in expected:
            body = payloads[row["path"]]
            need((len(body), sha(body)) == (row["bytes"], row["sha256"]), "member byte identity")
            put(out / "raw" / relative(row["path"]), body)
        for name, pin in ACTUAL.items():
            need((len(payloads[name]), sha(payloads[name])) == pin, "actual build result/object/library pin")
        need(sha(payloads["candidate/SOURCE_MANIFEST_V1.json"]) == SOURCE_SHA, "candidate manifest")
        source = unique_json(payloads["candidate/SOURCE_MANIFEST_V1.json"])["source_files"]
        need(len(source) == 23, "scientific source count")
        for pin in source:
            name = "candidate/" + str(relative(pin["path"]))
            need((len(payloads[name]), sha(payloads[name])) == (pin["bytes"], pin["sha256"]), "scientific source byte identity")
        recovery = payloads["compiler/compiler_bootstrap_round3/RECOVERY_BUILD_RESULT.json"]
        need(sha(recovery) == "785f230c6c259db086d93242549bb21e2658496413d4fd770e9995e80e6f1fda", "original compiler recovery")
        compiler_sources = unique_json(recovery)["source_manifest"]
        need(len(compiler_sources) == 254, "compiler source count")
        for name, digest in compiler_sources.items():
            need(sha(payloads["compiler/compiler_source/" + str(relative(name))]) == digest, "compiler source identity")
        need(sha(payloads["compiler/compiler_bootstrap_round3/B3.image.bin"]) == B3_SHA, "original B3 bytes")
        build = unique_json(payloads["build/BUILD_RESULT.json"])
        returned = unique_json(payloads["build/COMPILER.stdout"])
        data = payloads["build/compiler.output.bin"]
        full, size = returned["result_u64"], returned["core_u32"]
        need(build["status"] == "PASS" and build["stage"] == "build"
             and build["source_manifest_sha256"] == SOURCE_SHA
             and build["compiler_f0_call_interval"] == [1, 1] and build["application_f0_calls"] == 0,
             "retained actual build receipt")
        need(returned["status"] == "returned" and type(full) is int and 0 <= full < (1 << 64)
             and full >> 32 == returned["abi_status"] == 0
             and type(size) is int and size == (full & 0xffffffff) == 8016
             and len(data) == 1048576 and sha(data) == returned["output_sha256"]
             and returned["image_sha256"] == B3_SHA and returned["source_sha256"] == PREPARED_SHA
             and returned["source_unchanged"] is True and returned["forbidden_compiler_modules_loaded"] == []
             and data[:size] == payloads["build/direct_quarter.o"], "full original compiler return")
        need(sha(payloads["build/prepared.hepta"]) == PREPARED_SHA
             and sha(payloads["rendered/program.json"]) == PROGRAM_SHA, "original rendered input")
        result = unique_json(artifacts["MEM_DIRECT_QUARTER_BUILD_RESULT.json"])
        terminal = unique_json(artifacts["MEM_DIRECT_QUARTER_BUILD_TERMINAL.json"])
        need(result["status"] == terminal["status"] == "PASS"
             and result["compiler_f0_call_interval"] == [1, 1] and result["application_f0_calls"] == 0
             and terminal["result_sha256"] == sha(artifacts["MEM_DIRECT_QUARTER_BUILD_RESULT.json"])
             and terminal["observed_monotonic_ns"] < terminal["original_deadline_ns"]
             and result["build_result_sha256"] == sha(payloads["build/BUILD_RESULT.json"]),
             "original wrapper/terminal receipt")
        frame_files = {"object": "build/direct_quarter.o", "library": "build/libmem_direct_quarter.so",
                       "disassembly": "OBJECT_DISASSEMBLY.stdout", "program": "rendered/program.json",
                       "build_result": "build/BUILD_RESULT.json"}
        frame = {"schema": "hepta.mem.direct-quarter.actual-frame-input.v1",
                 "decision": "ACTUAL_BYTES_VERIFIED_PENDING_ROOT_FRAME_GO",
                 "source_manifest_sha256": SOURCE_SHA,
                 "build_authoritative_terminal_checked_by_root": False,
                 "actual_build_job": "1a2a6ff0aa9-d253-1984a",
                 "actual_collection_pin": collect_pin,
                 "files": {key: actual_pin(out / "raw" / name, payloads[name]) for key, name in frame_files.items()},
                 "required_program_sha256": PROGRAM_SHA,
                 "scope": "Root must bind its authoritative h review before single read-only frame analysis."}
        for row in expected:
            body, _ = read_pin(actual_pin(out / "raw" / row["path"], payloads[row["path"]]), 4 << 20)
            need(body == payloads[row["path"]], "extracted member readback")
        for name, pin in pins.items():
            body, identity = read_pin(pin, 4 << 20)
            need(body == artifacts[name] and identity == identities[name], "collected original changed")
        for name, pin in log_pins.items():
            need(read_pin(pin, 65536) == log_before[name], "original log changed")
        need(read_pin(collect_pin, 65536) == (collect_raw, collect_identity), "collection receipt changed")
        need(time.monotonic_ns() < deadline, "read-only 60 second bound")
        document(out / "ACTUAL_FRAME_INPUT_PENDING_ROOT_V1.json", frame)
        put(out / "ARCHIVE_MANIFEST_ORIGINAL.json", artifacts["MEM_DIRECT_QUARTER_BUILD_ARCHIVE.json"])
        answer.update(status="PASS_RETAINED_BYTES_ONLY", source_manifest_sha256=SOURCE_SHA,
                      archive={"path": str(out / "BUILD_RAW_V1.tar.gz"), "bytes": len(compressed), "sha256": sha(compressed)},
                      original_artifacts=13, members=324, member_bytes=8343286,
                      source_files_verified=23, compiler_sources_verified=254,
                      retained_compiler_call_interval=[1, 1], retained_application_calls=0,
                      release_state="confirmed", collection_pin=collect_pin, actual_frame_files=frame["files"],
                      elapsed_ns_before_final_receipt=time.monotonic_ns()-started,
                      all_original_before_after_pins_equal=True,
                      scope_limit="Byte custody and retained receipt consistency; no machine ABI, numeric or application qualification.")
    except BaseException:
        answer["error"] = traceback.format_exc()
    document(out / "COLLECTION_CHECK_V1.json", answer)
    print(json.dumps(answer, sort_keys=True), flush=True)
    return 0 if answer["status"] == "PASS_RETAINED_BYTES_ONLY" else 1

if __name__ == "__main__":
    raise SystemExit(main())
