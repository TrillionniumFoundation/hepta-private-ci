"""Archive explicitly frozen public evidence; never run Cargo, Native or tests."""
import hashlib
import io
import json
import lzma
import os
from pathlib import Path
import stat
import sys
import tarfile
import time

BASE = Path(__file__).resolve().parent
STAGES = Path("/home/qian-qi/.cache/ndu-native-state-reduced-profile-282018167c22-v2/execution_v1/stages")
OUTPUT = BASE / "public_results_v1"
START = time.monotonic()
DEADLINE = START + 50
WRITTEN = 0
LIMIT = 524288
TOTAL = 4194304
CASES = ("v3_adaptive_original", "v3_clean_original", "v3_committed_text_original",
         "v3_fee_variant", "deterministic_gain", "tiny_positive_gap")


def need(ok, rule):
    if not ok:
        raise ValueError(rule)


def clock():
    need(time.monotonic() < DEADLINE, "PACK_DEADLINE")


def digest(data):
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def state(s):
    return tuple(getattr(s, k) for k in ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid",
                 "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns"))


def read_pin(path, pin=None, keep=True, private=False, limit=LIMIT):
    clock()
    need(path.is_absolute() and path.resolve(strict=True) == path, "CANONICAL_INPUT")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= limit,
         "BOUNDED_SINGLE_LINK_REGULAR_INPUT")
    if private:
        need(stat.S_IMODE(before.st_mode) == 0o600, "PRIVATE_MODE_0600_REQUIRED")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    h, count, parts = hashlib.sha256(), 0, []
    try:
        need(state(os.fstat(fd)) == state(before), "OPEN_IDENTITY")
        while True:
            clock()
            block = os.read(fd, min(65536, limit + 1 - count))
            if not block:
                break
            count += len(block)
            need(count <= limit, "INPUT_BYTE_CAP")
            h.update(block)
            if keep:
                parts.append(block)
        need(state(os.fstat(fd)) == state(before) == state(path.lstat()), "INPUT_CHANGED")
    finally:
        os.close(fd)
    clock()
    identity = dict(bytes=count, sha256=h.hexdigest())
    need(count == before.st_size, "COMPLETE_INPUT")
    if pin is not None:
        need(identity == {k: pin[k] for k in ("bytes", "sha256")}, "EXACT_INPUT_PIN")
    return b"".join(parts) if keep else None, dict(**identity, stat=state(before))


def write_new(name, data):
    global WRITTEN
    clock()
    need(len(data) <= LIMIT and WRITTEN + len(data) <= TOTAL, "OUTPUT_BYTE_CAP")
    WRITTEN += len(data)
    with (OUTPUT / name).open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    clock()
    return dict(path=name, **digest(data))


def inventory(plan):
    actual = {}
    for p in sorted(STAGES.iterdir()):
        clock()
        s = p.lstat()
        if stat.S_ISDIR(s.st_mode):
            need(p.name in ("prepare_owned", "build_state_id", "readback_state_id"), "STAGE_DIRECTORY")
            paths = sorted(p.iterdir())
        else:
            paths = [p]
        for f in paths:
            s = f.lstat()
            need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1, "STAGE_REGULAR_SINGLE_LINK")
            actual[str(f.relative_to(STAGES))] = s.st_size
            need(len(actual) <= 75, "STAGE_FILE_COUNT")
    expected = {r["path"]: r["bytes"] for r in plan["public_files"] + plan["private_excluded"]}
    need(actual == expected, "EXACT_75_STAGE_FILES")
    return actual


def actual_h(data, plan):
    value = json.loads(data)
    need(set(value) == {"schema", "phases"} and
         value["schema"] == "ndu.native.state-v2.public-terminals.v1", "PUBLIC_H_SCHEMA")
    need(set(value["phases"]) == set(plan["phase_results"]), "FOUR_PHASES")
    required = {"job_id", "request_digest", "idempotency_key", "phase", "state", "exit_code",
                "output_complete", "output_durable", "terminal_publication_confirmed",
                "stdout_eof", "stderr_eof", "stdout_bytes", "stderr_bytes", "result"}
    allowed = required | {"stdout_sha256", "stderr_sha256"}
    for phase, row in value["phases"].items():
        need(required <= set(row) <= allowed and row["phase"] == phase, "PUBLIC_H_WHITELIST")
        need(type(row["exit_code"]) is int and row["exit_code"] == 0 and
             row["state"] == "succeeded" and isinstance(row["job_id"], str) and row["job_id"],
             "ACTUAL_H_SUCCEEDED")
        need(all(row[k] is True for k in ("output_complete", "output_durable",
             "terminal_publication_confirmed", "stdout_eof", "stderr_eof")), "ACTUAL_H_COMPLETE")
        need(type(row["request_digest"]) is str and len(row["request_digest"]) == 64 and
             all(c in "0123456789abcdef" for c in row["request_digest"]), "ACTUAL_REQUEST_DIGEST")
        need(row["idempotency_key"] == plan["phase_keys"][phase], "ACTUAL_PHASE_KEY")
        for k in ("stdout_bytes", "stderr_bytes"):
            need(type(row[k]) is int and row[k] >= 0, "ACTUAL_STREAM_COUNT")
        for k in ("stdout_sha256", "stderr_sha256"):
            if k in row:
                need(type(row[k]) is str and len(row[k]) == 64 and
                     all(ch in "0123456789abcdef" for ch in row[k]), "STREAM_DIGEST")
        need(row["result"] == plan["phase_results"][phase], "ACTUAL_RESULT_BINDING")
    return value


def saved_checks(raw, plan, h):
    docs = {name: json.loads(raw[name]) for name in plan["stage_results"]}
    for phase, d in docs.items():
        need(d["succeeded"] is True and d["failure"] is None, "SAVED_STAGE_RESULT")
        need(d["controller_source_sha256"] == plan["controller_manifest_sha256"], "CONTROLLER_PIN")
        for c in d["actual_commands"]:
            need(c["returncode"] == 0 and c["succeeded"] is True and not c["timed_out"]
                 and c["complete_double_eof"] is True and c["final_postcondition"]["passed"] is True,
                 "SAVED_COMMAND_COMPLETION")
            for stream in c["streams"].values():
                rel = str(Path(stream["path"]).relative_to(STAGES))
                need(stream["eof"] is True and stream["truncated"] is False and
                     stream["seen"] == stream["stored"] == stream["bytes"] and
                     digest(raw[rel]) == {k: stream[k] for k in ("bytes", "sha256")}, "FULL_STREAM_BYTES")
    rb = docs["readback_state_id/RESULT.json"]
    need(tuple(r["case"] for r in rb["cases"]) == CASES and
         all(r["status"] == "readback_verified" for r in rb["cases"]), "SIX_RECORDED_CASES")
    need(all(rb[k] is False for k in ("native_numeric_error_verified", "actual_backend_verified",
         "full_graph_model_materialized", "general_recursive_NDU_closed")), "SCOPE_FLAGS")
    checks = [r["checks"] for r in rb["cases"]]
    need(sum(c["native_ready_state_ids_verified"] for c in checks) == 103 and
         sum(c["native_action_ids_verified"] for c in checks) == 30 and
         all(c["owner_initial_state_verified"] is True and c["native_policy_executed"] is False
             and c["backend_verified"] is False for c in checks), "SAVED_INTEROP_COUNTS")
    receipt = json.loads(raw["COMPILE_RECEIPT_state_id.json"])
    anchor = json.loads(raw["readback_state_id/RESERVATION.json"])["authorization"]
    for phase, saved in (("prepare_owned", anchor["owned_prepare"]),
                         ("build_state_id", receipt["actual_outer_h"]),
                         ("seal_state_id", anchor["seal_h"])):
        need(all(h["phases"][phase].get(k) == v for k, v in saved.items()), "SAVED_H_ANCHOR")
    need(receipt["tests_executed"] is False and receipt["native_sources_unchanged"] is True and
         receipt["locked_dependency_identity_verified"] is True, "COMPILE_ACTUAL_H")
    need({k: receipt[k] for k in ("binary_path", "binary_bytes", "binary_sha256", "native_commit")}
         == plan["binary_observation"], "COMPILE_BINARY_PIN")
    return docs, rb, receipt


def archive(raw):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.USTAR_FORMAT) as tf:
        for name in sorted(raw):
            clock()
            info = tarfile.TarInfo("evidence/stages/" + name)
            info.size, info.mode, info.uid, info.gid, info.mtime = len(raw[name]), 0o644, 0, 0, 0
            info.uname = info.gname = ""
            tf.addfile(info, io.BytesIO(raw[name]))
    plain = buffer.getvalue()
    need(len(plain) <= 1048576, "TAR_BYTE_CAP")
    clock()
    packed = lzma.compress(plain, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC64, preset=3)
    clock()
    dec = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=67108864)
    reopened = dec.decompress(packed, max_length=1048577)
    need(dec.eof and not dec.unused_data and reopened == plain, "COMPLETE_XZ_ROUNDTRIP")
    seen = []
    with tarfile.open(fileobj=io.BytesIO(reopened), mode="r:") as tf:
        for m in tf:
            clock()
            key = m.name.removeprefix("evidence/stages/")
            need(m.isfile() and key in raw and m.name == "evidence/stages/" + key and
                 key not in seen and m.size == len(raw[key]), "EXACT_TAR_MEMBER")
            with tf.extractfile(m) as f:
                need(f.read(LIMIT + 1) == raw[key], "EXACT_TAR_BYTES")
            seen.append(key)
    need(seen == sorted(raw) and len(seen) == 71, "ALL_71_PUBLIC_MEMBERS")
    return packed, digest(plain)


def main():
    need(len(sys.argv) == 1, "NO_DYNAMIC_ARGUMENTS")
    binding_raw, binding_id = read_pin(BASE / "transport_v1/EXECUTION_BINDING.json")
    binding = json.loads(binding_raw)
    need(set(binding) == {"schema", "source_manifest_sha256", "actual_public"} and
         binding["schema"] == "ndu.native.state-v2.pack-binding.v1", "EXECUTION_BINDING")
    mfraw, mfid = read_pin(BASE / "SOURCE_MANIFEST.json")
    need(mfid["sha256"] == binding["source_manifest_sha256"], "PUBLISHED_PACKER_SOURCE")
    source_rows = json.loads(mfraw)["files"]
    before_sources = {}
    for row in source_rows:
        p = BASE / row["path"]
        need(p.parent == BASE, "FLAT_SOURCE_SET")
        _, before_sources[row["path"]] = read_pin(p, row, keep=False)
    plan_raw, _ = read_pin(BASE / "PACK_PLAN.json")
    plan = json.loads(plan_raw)
    need(plan["stages_root"] == str(STAGES), "FIXED_STAGES")
    _, runtime = read_pin(Path(plan["python"]["path"]), plan["python"], keep=False, limit=8388608)
    need(Path(sys.executable).resolve() == Path(plan["python"]["path"]), "FIXED_PYTHON")
    ap = binding["actual_public"]
    need(ap["path"] == str(BASE / "transport_v1/ROOT_H_PUBLIC.json"), "FIXED_H_PROJECTION_PATH")
    hraw, hid = read_pin(Path(ap["path"]), ap)
    h = actual_h(hraw, plan)
    inventory(plan)
    raw, before = {}, {}
    for row in plan["public_files"]:
        raw[row["path"]], before[row["path"]] = read_pin(STAGES / row["path"], row)
    for row in plan["private_excluded"]:
        _, before[row["path"]] = read_pin(STAGES / row["path"], row, keep=False, private=True)
    docs, rb, receipt = saved_checks(raw, plan, h)
    need(not OUTPUT.exists(), "CREATE_ONLY_OUTPUT")
    OUTPUT.mkdir(mode=0o700)
    try:
        records = []
        packed, tar_id = archive(raw)
        records.append(write_new("evidence.tar.xz", packed))
        records.append(write_new("RAW_IDENTITIES.json", encoded({"public_originals": plan["public_files"],
            "archive_members": 71, "public_original_bytes": 331465, "archive_plaintext": tar_id})))
        records.append(write_new("EXCLUSIONS.json", encoded({"private_identity_only": plan["private_excluded"],
            "private_raw_copied": False, "target_cache_binary_read_or_copied": False,
            "binary_from_actual_compile_receipt": plan["binary_observation"],
            "historical_roots_included": False})))
        records.append(write_new("ACTUAL_EXECUTION.json", hraw))
        summary = dict(schema="ndu.native.state-v2.public-summary.v1",
            saved_results={k: plan["phase_results"][k] for k in plan["phase_results"]},
            recorded_sealing_usage=receipt["sealing_usage"],
            recorded_cases=rb["cases"], recorded_usage={k: d["usage"] for k, d in docs.items()},
            native_commit=receipt["native_commit"], ready_states=103, action_ids=30, initial_constructors=6,
            public_original_files=71, private_excluded_files=4, complete_original_streams=30,
            native_numeric_error_verified=False, actual_backend_verified=False,
            native_policy_executed=False, general_recursive_NDU_closed=False,
            new_Cargo_Native_tests=0, source_publication=plan["controller_source_publication"])
        records.append(write_new("SUMMARY.json", encoded(summary)))
        readme = ("# Native v2 saved interoperation evidence\n\n"
            "This package retains all 71 public files (331465 bytes) from the three actual stages, "
            "including all 30 command streams, four public profile snapshots and the sealed compile receipt. "
            "The four private profile originals remain in place at mode 0600; only their identities are published. "
            "No target/cache tree or 61025952-byte executable is read or archived.\n\n"
            "The saved six cases verify 103 ready-state IDs, 30 action IDs and six initial Host constructors. "
            "Numeric error, actual backend, Native policy execution and general recursive NDU remain unverified. "
            "The prior core result is a prerequisite only; no previous execution is substituted for this run.\n\n"
            "The recorded usage windows are per original stage and include different parent/child scopes. "
            "Storage observations cover only the new owned execution root; historical failed roots are additional. "
            "This packing invocation performs only file identity checks and deterministic archive roundtrip checks. "
            "Its success is not a scientific rerun or a new Native qualification.\n")
        records.append(write_new("README.md", readme.encode()))
        after = {}
        for row in plan["public_files"] + plan["private_excluded"]:
            _, after[row["path"]] = read_pin(STAGES / row["path"], row, keep=False,
                                            private=row in plan["private_excluded"])
        need(after == before, "ORIGINAL_BYTES_OR_METADATA_CHANGED")
        inventory(plan)
        for row in source_rows:
            _, current = read_pin(BASE / row["path"], row, keep=False)
            need(current == before_sources[row["path"]], "PACKER_SOURCE_CHANGED")
        _, runtime_after = read_pin(Path(plan["python"]["path"]), plan["python"], keep=False, limit=8388608)
        _, h_after = read_pin(Path(ap["path"]), ap)
        _, binding_after = read_pin(BASE / "transport_v1/EXECUTION_BINDING.json")
        _, mf_after = read_pin(BASE / "SOURCE_MANIFEST.json")
        need(runtime_after == runtime and h_after == hid and binding_after == binding_id
             and mf_after == mfid, "FINAL_IDENTITY")
        result = dict(schema="ndu.native.state-v2.byte-packing-result.v1", succeeded=True,
            original_identity_before=before, original_identity_after=after, original_files=75,
            originals_unchanged=True, public_archive_members=71, private_raw_copied=False,
            source_manifest_sha256=mfid["sha256"], binding_identity=binding_id,
            actual_public_identity=hid, runtime_identity=runtime, archive_roundtrip_exact=True,
            packed_file_bytes_before_result=WRITTEN, elapsed_before_result=time.monotonic()-START,
            Cargo_Native_test_invocations=0)
        records.append(write_new("RESULT.json", encoded(result)))
        records.append(write_new("PACKAGE_MANIFEST.json", encoded({"schema":"ndu.native.state-v2.package.v1",
            "files":records, "complete_public_originals":True})))
        for row in records:
            read_pin(OUTPUT / row["path"], row, keep=False)
        clock()
        print(json.dumps({"succeeded":True,"package_files":len(records),"public_originals":71,
            "total_output_bytes":WRITTEN,"elapsed_seconds":time.monotonic()-START,
            "manifest":records[-1],"Cargo_Native_test_invocations":0},sort_keys=True),flush=True)
        clock()
    except Exception as error:
        try:
            write_new("FAILED.json", encoded({"succeeded":False,"type":type(error).__name__,
                "message":str(error),"partial_retained":True,"automatic_retry":False}))
        except Exception:
            pass
        raise


if __name__ == "__main__":
    main()
