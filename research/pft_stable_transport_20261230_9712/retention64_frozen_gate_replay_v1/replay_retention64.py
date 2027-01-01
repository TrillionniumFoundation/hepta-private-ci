"""One fixed, read-only archive admission plus frozen Gate byte-selection replay."""
import argparse
import base64
import encodings.cp437
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parent
ARCHIVE_PIN = {"bytes": 26850365, "sha256": "1c908c6393934978ee0b18d0d3be9ee722f6442444a39f8ca2afed814f1db4c8"}
BODY_PIN = {"bytes": 7776, "sha256": "61ae99a3bbdfcab023833442ab3c9e2effd0cde38b4841c145db41a2661b8744"}
CAPSULE_PIN = {"bytes": 197278, "sha256": "ef04ccb5591c9b0f78fcb48127303a2dca0f210b251604b0bd643fac3a66c6cd"}
ACTUAL_PIN = {"bytes": 94744, "sha256": "e0fc386041e637dd8dd4b6f6ec034a8e4a6d4ff0297873141713150c226273f6"}
RULE_PIN = {"bytes": 2391, "sha256": "4d408add4bf6764dd6daeea5272c6fe1ca68f3900f3ee6f39b815ea152acad01"}
OP_PIN = {"bytes": 12988, "sha256": "33aa1795d08f687c6b056c32c38ec416834d9148109ee60d9d7c1091c9fec3ce"}
SCIENCE_FREEZE_PIN = {"bytes": 3431, "sha256": "8c3bf01919004ae859b3d190ecc7acc236f7d66163768ccd0586fc2e2b19e1fe"}
CORE_PIN = {"bytes": 12894, "sha256": "6f4698b89b4c859c2e3a31027198be0b4c9619aa8f0d3527cb74ee5d5309e7bb"}
REPLAY_PIN = {"bytes": 7812, "sha256": "fcdc0516ef8c4acf8b33705393a18f399a0cc59c59650c0cc0b220080532c8c8"}
FIXED_INPUTS = {"GATE_REPLAY_CAPSULE_V1.json": CAPSULE_PIN,
                "CONSTRUCTOR_ACTUAL.json": ACTUAL_PIN, "RULES_V1.json": RULE_PIN,
                "OPERATOR_RESULT.json": OP_PIN}
LIMITS = {"cpu_soft_seconds": 15, "cpu_hard_seconds": 20,
          "address_space_bytes": 536870912, "wall_seconds": 40,
          "single_output_bytes": 8388608, "receipt_bytes": 262144,
          "total_output_bytes": 13697088, "stdout_bytes": 262144}
PRIOR_TEACHER_EVIDENCE = {
    "tree": "8b4851d0cdbf64e5ce90cc4c24f87acbc6cd52a6",
    "actual_blob": "130b7bb0252788d8b2144e48081bcb5d709c9345",
    "actual_bytes": 144992,
    "actual_sha256": "1aa51ae1574997145711573e37077636e4befba27b8730fd3464e88a8a64faa8",
    "teacher_routes_one": 12, "old_development_routes_zero": 64,
    "scope": "previous independent completed byte queries; not rerun or reclassified here"}


class Failure(ValueError):
    pass


def need(ok, code):
    if not ok:
        raise Failure(code)


def identity(raw, work=None):
    if work is not None:
        work["hash_calls"] = work.get("hash_calls", 0) + 1
        work["hash_bytes"] = work.get("hash_bytes", 0) + len(raw)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "DUPLICATE_JSON_KEY")
            result[key] = value
        return result
    def invalid(_):
        raise Failure("NONFINITE_JSON")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=invalid)


def encode(value, cap):
    raw = (json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False,
                      separators=(",", ":")) + "\n").encode("ascii")
    need(len(raw) <= cap, "JSON_OUTPUT_CAP")
    return raw


def bump(work, key, amount=1):
    work[key] = work.get(key, 0) + amount


def read_bound(path, expected, work):
    bump(work, "file_reads_attempted")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size == expected["bytes"],
             "REGULAR_FILE_SIZE")
        with os.fdopen(fd, "rb") as stream:
            fd = None
            raw = stream.read(expected["bytes"] + 1)
            bump(work, "file_reads_returned")
            bump(work, "file_bytes_returned", len(raw))
            after = os.fstat(stream.fileno())
        attrs = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        need(all(getattr(before, x) == getattr(after, x) for x in attrs),
             "FILE_CHANGED_DURING_READ")
        need(identity(raw, work) == expected, "FILE_IDENTITY")
        bump(work, "file_reads_validated")
        return raw
    finally:
        if fd is not None:
            os.close(fd)


def write_new(path, raw, work):
    need(len(raw) <= LIMITS["single_output_bytes"], "SINGLE_OUTPUT_CAP")
    need(work.get("output_bytes_returned", 0) + len(raw) <= LIMITS["total_output_bytes"],
         "TOTAL_OUTPUT_CAP")
    bump(work, "file_writes_attempted")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        position = 0
        while position < len(raw):
            written = os.write(fd, raw[position:])
            need(written > 0, "SHORT_OUTPUT_WRITE")
            position += written
            bump(work, "output_bytes_returned", written)
        os.fsync(fd)
    finally:
        os.close(fd)
    bump(work, "file_writes_completed")
    return identity(raw, work)


def zip_roster(z, cap):
    entries = z.infolist()
    need(len(entries) <= cap and len({e.filename for e in entries}) == len(entries)
         and not z.comment, "ZIP_ROSTER")
    for e in entries:
        need(0 < len(e.filename) <= 128 and e.filename.isascii()
             and not e.filename.startswith("/") and ".." not in e.filename.split("/")
             and not e.is_dir() and not e.extra and not e.comment and e.flag_bits == 0,
             "ZIP_METADATA")
        need(e.compress_type == zipfile.ZIP_STORED and e.file_size == e.compress_size,
             "ZIP_STORED_REQUIRED")
    return [e.filename for e in entries]


def member(z, name, expected, work):
    entry = z.getinfo(name)
    need(entry.file_size == expected["bytes"], "MEMBER_SIZE")
    bump(work, "zip_reads_attempted")
    raw = z.read(entry)
    bump(work, "zip_reads_returned")
    bump(work, "zip_bytes_returned", len(raw))
    need(identity(raw, work) == expected, "MEMBER_IDENTITY")
    bump(work, "zip_reads_validated")
    return raw


def npy_payload(raw, shape, descr, work):
    header = repr({"descr": descr, "fortran_order": False, "shape": tuple(shape)}).encode("ascii")
    header += b" " * ((-10 - len(header) - 1) % 16) + b"\n"
    prefix = b"\x93NUMPY\x01\x00" + struct.pack("<H", len(header)) + header
    size = 4 if descr == "<f4" else 8
    for dim in shape:
        size *= dim
    need(len(prefix) <= 128 and raw.startswith(prefix) and len(raw) == len(prefix) + size,
         "CANONICAL_NPY_HEADER_PAYLOAD")
    bump(work, "npy_headers_validated")
    return raw[len(prefix):]


def base64_bytes(text, expected, work):
    need(type(text) is str and text.isascii(), "BASE64_TEXT")
    raw = base64.b64decode(text, validate=True)
    need(base64.b64encode(raw).decode("ascii") == text
         and identity(raw, work) == expected, "BASE64_IDENTITY")
    return raw


def install_limits():
    need(sys.platform == "linux" and sys.flags.isolated == 1
         and sys.dont_write_bytecode, "LINUX_ISOLATED_B_REQUIRED")
    resource.setrlimit(resource.RLIMIT_CPU, (15, 20))
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8388608, 8388608))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    cpus = os.sched_getaffinity(0)
    need(bool(cpus), "NO_CPU")
    os.sched_setaffinity(0, {min(cpus)})
    current_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if current_nice < 15:
        os.nice(15 - current_nice)
    def timeout(_signum, _frame):
        raise TimeoutError("REPLAY_WALL_40S")
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(40)


def prepare_pairs(archive, capsule, op, work):
    need(op["completed"] is True and op["scientific_completed"] is True
         and op["terminal_unknown"] is False and op["retention_gate_passed"] is False,
         "ORIGINAL_OPERATOR_TERMINAL")
    need(capsule["source_outer_archive"] == ARCHIVE_PIN
         and capsule["source_operator"] == OP_PIN
         and capsule["source_freeze"] == SCIENCE_FREEZE_PIN, "CAPSULE_SOURCE_PINS")
    with zipfile.ZipFile(io.BytesIO(archive), "r") as top:
        names = zip_roster(top, 8)
        need(set(names) == set(op["archive_entries"]) | {"ARCHIVE_MANIFEST.json"},
             "TRANSPORT_ROSTER")
        top_manifest = parse(member(top, "ARCHIVE_MANIFEST.json",
                                    op["transport_manifest_identity"], work))
        need(top_manifest["members"] == op["archive_entries"]
             and top_manifest["all_outputs_complete"] is True
             and top_manifest["native_raw_inventory_complete"] is True,
             "TRANSPORT_INVENTORY")
        outer_raw = member(top, "native/OUTER_RECEIPT.json",
                           capsule["source_outer_receipt"], work)
        need(op["native_receipt_identity"] == capsule["source_outer_receipt"],
             "OP_OUTER_BINDING")
        outer = parse(outer_raw)
        need(outer["completed"] is True and outer["scientific_completed"] is True
             and outer["inventory_complete"] is True and outer["terminal_unknown"] is False
             and outer["child_exit_code"] == 0 and outer["errors"] == []
             and outer["cleanup_errors"] == [], "ORIGINAL_OUTER_TERMINAL")
        need(outer["source_freeze_sha256"] == SCIENCE_FREEZE_PIN["sha256"],
             "OUTER_SOURCE_FREEZE")
        native = member(top, "native/RESULTS_ARCHIVE.zip", outer["archive_identity"], work)
    captures = {}
    with zipfile.ZipFile(io.BytesIO(native), "r") as z:
        names = zip_roster(z, 32)
        manifest = parse(member(z, "ARCHIVE_MANIFEST.json",
                                outer["archive_manifest_identity"], work))
        need(set(names) == set(manifest["members"]) | {"ARCHIVE_MANIFEST.json"}
             and manifest["raw_inventory_complete"] is True
             and manifest["complete_native_arrays_retained"] is True
             and manifest["all_observed_outputs_retained_including_gate_failures"] is True
             and manifest["partial_inventory_failures"] == [], "NATIVE_INVENTORY")
        def get(name, expected):
            need(manifest["members"][name] == expected, "NATIVE_MEMBER_BINDING")
            return member(z, name, expected, work)
        get("SOURCE_FREEZE_V1.json", SCIENCE_FREEZE_PIN)
        science = parse(get("science/RETENTION64_RESULTS.json", capsule["source_results"]))
        need(science["status"] == "completed_negative" and science["completed"] is True
             and science["all_measurements_completed"] is True
             and science["parent_restored_bitwise"] is True
             and science.get("failure") is None and science["cleanup_errors"] == [],
             "ORIGINAL_SCIENCE_COMPLETE_NEGATIVE")
        need(science["measurement_records"] == capsule["original_measurements"]
             and science["aggregate"] == capsule["original_aggregate"]
             and science["candidate_identity"] == capsule["candidate_rows"]
             and science["source_freeze_sha256"] == SCIENCE_FREEZE_PIN["sha256"]
             and science["source_before"] == science["source_after"] == outer["source_before"]
             and science["input_before"] == science["input_after"], "SCIENCE_CAPSULE_BINDING")
        token_pin = science["new_inputs_before_model"]["identity"]
        need(token_pin["path"] == "RETENTION_INPUTS.json", "TOKEN_PATH")
        tokens = parse(get("science/RETENTION_INPUTS.json",
                           {key: token_pin[key] for key in ("bytes", "sha256")}))
        need(tokens["prefixes"] == capsule["prefixes"] and tokens["candidate_outputs_used"] is False
             and tokens["model_forwards_before_freeze"] == 0, "TOKEN_FREEZE_BINDING")
        expected_names = ["parent_a", "parent_b", "candidate_a", "candidate_b"]
        need(len(science["captures"]) == len(capsule["captures"]) == 4
             and len(science["forward_records"]) == 128
             and len(capsule["original_measurements"]) == len(capsule["prefixes"]) == 64,
             "FIXED_RECORD_COUNTS")
        for number, (record, captured) in enumerate(zip(science["captures"], capsule["captures"])):
            spec = captured["spec"]
            need(spec == record["spec"] and spec["name"] == expected_names[number]
                 and spec["count"] == 32 and spec["start"] == 32*(number % 2)
                 and spec["role"] == ("parent" if number < 2 else "candidate"),
                 "CAPTURE_SPEC")
            art = record["artifacts"][spec["legacy_tag"]]
            need({key: art[key] for key in ("bytes", "sha256")} == captured["npz_identity"]
                 and art["arrays"] == captured["array_identities"], "CAPTURE_IDENTITIES")
            path = "science/" + spec["path"]
            need(z.getinfo(path).CRC == captured["npz_crc32"], "CAPTURE_CRC_BINDING")
            npz = get(path, captured["npz_identity"])
            arrays = {}
            with zipfile.ZipFile(io.BytesIO(npz), "r") as nz:
                need(zip_roster(nz, 3) == ["call_ids.npy", "hidden.npy", "logits.npy"],
                     "FIXED_NPZ_ROSTER")
                bump(work, "npz_archives_entered")
                for name, shape, dtype, descr in (
                        ("call_ids", [32], "int64", "<i8"),
                        ("hidden", [32, 128], "float32", "<f4"),
                        ("logits", [32, 50304], "float32", "<f4")):
                    raw = member(nz, name + ".npy", captured["npy_identities"][name], work)
                    payload = npy_payload(raw, shape, descr, work)
                    need(captured["array_identities"][name] ==
                         {"shape": shape, "dtype": dtype, **identity(payload, work)},
                         "RAW_ARRAY_IDENTITY")
                    arrays[name] = payload
                need(list(struct.unpack("<32q", arrays["call_ids"])) ==
                     captured["call_ids"] == list(range(1, 33)), "LOCAL_CALL_IDS")
            need(len(record["records"]) == 32, "CAPTURE_RECORDS")
            for j, row in enumerate(record["records"]):
                prefix = capsule["prefixes"][spec["start"] + j]
                need(row["call_id"] == j+1 and row["label"] == prefix["id"]
                     and row["input_ids"] == prefix["input_ids"]
                     and row["validated"] is True and row["returned"] is True
                     and row["hidden_sha256"] == captured["row_payload_sha256"]["hidden"][j]
                     and row["logits_sha256"] == captured["row_payload_sha256"]["logits"][j],
                     "CAPTURE_FORWARD_METADATA")
            captures[spec["name"]] = (arrays, captured)
            bump(work, "npz_archives_completed")
    all_hidden = captures["parent_a"][0]["hidden"] + captures["parent_b"][0]["hidden"]
    need(all_hidden == base64_bytes(capsule["parent_hidden_base64"],
                                   capsule["parent_hidden_identity"], work),
         "FULL_CAPSULE_HIDDEN_EQUAL")
    pairs, bindings = [], []
    for index in range(64):
        j = index % 32
        parent_name, candidate_name = ("parent_a", "candidate_a") if index < 32 else ("parent_b", "candidate_b")
        p, pcap = captures[parent_name]
        c, ccap = captures[candidate_name]
        prefix, metric = capsule["prefixes"][index], capsule["original_measurements"][index]
        parent_record = science["forward_records"][index]
        candidate_record = science["forward_records"][64+index]
        need(metric["id"] == prefix["id"] == parent_record["label"] == candidate_record["label"]
             and metric["input_ids"] == prefix["input_ids"] == parent_record["input_ids"]
             == candidate_record["input_ids"] and metric["hidden_bitwise_equal"] is True
             and metric["parent_capture"] == parent_name and metric["capture"] == candidate_name
             and metric["parent_local_call_id"] == metric["candidate_local_call_id"] == j+1
             and parent_record["global_call_id"] == index+1
             and candidate_record["global_call_id"] == index+65, "GLOBAL_PREFIX_METRIC_BINDING")
        pair = {"parent_hidden": p["hidden"][j*512:(j+1)*512],
                "candidate_hidden": c["hidden"][j*512:(j+1)*512],
                "parent_logits": p["logits"][j*201216:(j+1)*201216],
                "candidate_logits": c["logits"][j*201216:(j+1)*201216]}
        raw_pins = {}
        for role, captured in (("parent", pcap), ("candidate", ccap)):
            for name, size in (("hidden", 512), ("logits", 201216)):
                digest = captured["row_payload_sha256"][name][j]
                raw_pins[role+"_"+name] = {"bytes": size, "sha256": digest}
        need(raw_pins["parent_hidden"]["sha256"] == raw_pins["candidate_hidden"]["sha256"]
             == capsule["parent_hidden_row_sha256"][index] == parent_record["hidden_sha256"]
             == candidate_record["hidden_sha256"]
             and raw_pins["parent_logits"]["sha256"] == metric["parent_logits_sha256"]
             == parent_record["logits_sha256"]
             and raw_pins["candidate_logits"]["sha256"] == metric["candidate_logits_sha256"]
             == candidate_record["logits_sha256"], "ROW_HASH_BINDING")
        pairs.append(pair)
        bindings.append({"index": index, "id": prefix["id"], "input_ids": prefix["input_ids"],
                         "raw": raw_pins, "original_candidate_gate": {
                            "strict_difference_at_most_1_over_5000":
                                metric["max_difference_at_most_1_over_5000"],
                            "argmax_unchanged": metric["argmax_unchanged"],
                            "passed": metric["passed"]}})
    work["archive_admission_completed"] = True
    return pairs, bindings


def construction_projection(actual, capsule, work):
    need(actual["schema"] == "pft.cell-gated-head.v8-owning-run.v1"
         and actual["attempts"] == 1 and actual["thrown"] is None
         and actual["source_blob"] == "a765da58cc439521b2a5a52e272480b09eb39406"
         and actual["source_sha256"] == "9c68125df1d07df13be4d84ed168951abd0ed4f7048de03fb7176b0d71cd9301"
         and actual["old_rule_commit"] == "6b3a5c9a147a8da05e23883e0dad0291989ae8a4",
         "V8_CONSTRUCTION_SOURCE")
    result = actual["output"]["result"]
    need(result["schema"] == "pft.cell-gated-head.v8-construction.v1"
         and result["completed"] is True and result["status"] == "completed"
         and result["rule_sha256"] == RULE_PIN["sha256"]
         and result["numeric_body"] == capsule["gate_body_identity"] == BODY_PIN,
         "V8_COMPLETED_BODY_BINDING")
    body = base64_bytes(result["numeric_body_base64"], BODY_PIN, work)
    view = {"schema": "pft.cell-gated-head.construction.v1", "completed": True,
            "rule_sha256": result["rule_sha256"], "numeric_body": result["numeric_body"],
            "minimum_distances_decimal": result["minimum_distances_decimal"],
            "radii_decimal": result["radii_decimal"]}
    return body, view


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--freeze-bytes", type=int, required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    wall0 = time.monotonic()
    record = {"schema": "pft.retention64.frozen-gate-local-byte-replay.v1",
              "status": "entered", "completed": False, "errors": [], "io": {},
              "replay_trace": {}, "replay_entered": False, "replay_returned": False,
              "selection_byte_comparisons": 0, "outputs": {},
              "model_calls": 0, "tokenizer_calls": 0, "native_gated_forward": False,
              "old_teacher_or_protection_query_rerun": False, "new64_rule_tuning": False,
              "prior_teacher_evidence": PRIOR_TEACHER_EVIDENCE,
              "limits": LIMITS, "whole_process_cost": None}
    out = Path(args.out)
    owned = False
    before = {}
    expected_files = {}
    freeze_pin = None
    try:
        install_limits()
        need(out.parent.resolve() == ROOT and out.name == "actual_v1", "CREATE_ONLY_OUTPUT_LOCATION")
        out.mkdir(mode=0o700, exist_ok=False)
        owned = True
        need(0 < args.freeze_bytes <= 16384 and len(args.freeze_sha256) == 64
             and all(c in "0123456789abcdef" for c in args.freeze_sha256),
             "FREEZE_CLI_PIN")
        freeze_pin = {"bytes": args.freeze_bytes, "sha256": args.freeze_sha256}
        freeze = parse(read_bound(ROOT/"SOURCE_FREEZE_V1.json", freeze_pin, record["io"]))
        expected_files = freeze["files"]
        need(freeze["schema"] == "pft.retention64.frozen-gate-replay-source.v1"
             and set(expected_files) == set(FIXED_INPUTS) | {
                 "cell_gate_core.py", "cell_gate_replay.py", "replay_retention64.py",
                 "PROTOCOL_V1_ZH.md", "DRAFT_STATIC_REVIEW_V1_ZH.md"},
             "EXACT_SOURCE_AND_DATA_ROSTER")
        need(expected_files["cell_gate_core.py"] == CORE_PIN
             and expected_files["cell_gate_replay.py"] == REPLAY_PIN
             and all(expected_files[name] == pin for name, pin in FIXED_INPUTS.items()),
             "ORIGINAL_CORE_AND_DATA_PINS")
        inputs = {}
        for name, pin in expected_files.items():
            need(type(pin["bytes"]) is int and 0 < pin["bytes"] <= 262144, "SOURCE_FILE_CAP")
            raw = read_bound(ROOT/name, pin, record["io"])
            before[name] = pin
            if name in FIXED_INPUTS:
                inputs[name] = raw
        record["source_and_inputs_before"] = before
        capsule = parse(inputs["GATE_REPLAY_CAPSULE_V1.json"])
        actual = parse(inputs["CONSTRUCTOR_ACTUAL.json"])
        op = parse(inputs["OPERATOR_RESULT.json"])
        need(capsule["schema"] == "pft.retention64.fixed-gate-replay-input.v1"
             and capsule["gate_rule_commit"] == actual["old_rule_commit"]
             and capsule["rule_changed"] is False and capsule["candidate_changed"] is False
             and capsule["new64_gate_replay_executed"] is False
             and capsule["parent_candidate_hidden_bitwise_equal"] is True,
             "FIXED_REPLAY_CAPSULE")
        body, view = construction_projection(actual, capsule, record["io"])
        record["construction_projection"] = {
            "source": ACTUAL_PIN, "source_schema": actual["output"]["result"]["schema"],
            "load_gate_schema": view["schema"], "projection": view,
            "body": BODY_PIN, "old_python_constructor_called": False}
        archive = read_bound(Path(args.archive), ARCHIVE_PIN, record["io"])
        record["archive_before"] = ARCHIVE_PIN
        pairs, bindings = prepare_pairs(archive, capsule, op, record["io"])
        del archive
        record["original_archive_admission_completed"] = True
        record["original_negative_aggregate"] = capsule["original_aggregate"]
        sys.path.insert(0, str(ROOT))
        import cell_gate_core
        import cell_gate_replay
        need(Path(cell_gate_core.__file__).resolve() == ROOT/"cell_gate_core.py"
             and Path(cell_gate_replay.__file__).resolve() == ROOT/"cell_gate_replay.py",
             "IMPORTED_ORIGINAL_MODULE_PATH")
        record["replay_entered"] = True
        payloads, report = cell_gate_replay.replay_raw_pairs(
            body, BODY_PIN, view, pairs, bindings, record["replay_trace"])
        record["replay_returned"] = True
        need(set(payloads) == {"SELECTED_A_LOGITS.f32le", "SELECTED_B_LOGITS.f32le",
                              "SELECTED_HIDDEN.f32le"}, "EXACT_OUTPUT_ROSTER")
        for index, row in enumerate(report["records"]):
            route = row["gate"]["route"]
            expected = pairs[index]["candidate_logits" if route else "parent_logits"]
            selected = payloads["SELECTED_A_LOGITS.f32le" if index < 32 else
                                "SELECTED_B_LOGITS.f32le"]
            j = index % 32
            need(selected[j*201216:(j+1)*201216] == expected,
                 "FULL_SERIALIZED_SELECTED_ROW_CHANGED")
            record["selection_byte_comparisons"] += 1
        need(payloads["SELECTED_HIDDEN.f32le"] == base64_bytes(
            capsule["parent_hidden_base64"], capsule["parent_hidden_identity"], record["io"]),
             "SERIALIZED_HIDDEN_CHANGED")
        for name, raw in payloads.items():
            record["outputs"][name] = write_new(out/name, raw, record["io"])
        report["adapter_archive_admission"] = {
            "completed": True, "original_archive": ARCHIVE_PIN,
            "capsule": CAPSULE_PIN, "sources": SCIENCE_FREEZE_PIN,
            "scope": "original pure API does not perform archive admission; this driver did"}
        report["prior_teacher_evidence"] = PRIOR_TEACHER_EVIDENCE
        report["new64_scope"] = "fixed previously unfit inputs, now exposed; offline full-row byte selection"
        report_raw = encode(report, LIMITS["receipt_bytes"])
        record["outputs"]["REPLAY_REPORT_V1.json"] = write_new(
            out/"REPLAY_REPORT_V1.json", report_raw, record["io"])
        record["candidate_routes"] = report["candidate_routes"]
        record["selected_retention_passes"] = report["selected_retention_passes"]
        record["all_selected_retention"] = report["all_selected_retention"]
        record["status"] = report["status"]
        record["completed"] = True
    except BaseException as error:
        record["errors"].append({"phase": "main", "type": type(error).__name__,
                                 "message": str(error)[:1024]})
        record["status"] = "failed"
        record["completed"] = False
    finally:
        after = {}
        for name, pin in before.items():
            try:
                read_bound(ROOT/name, pin, record["io"])
                after[name] = pin
            except BaseException as error:
                record["errors"].append({"phase": "source_input_after", "path": name,
                                         "type": type(error).__name__, "message": str(error)[:256]})
        if freeze_pin is not None:
            try:
                read_bound(ROOT/"SOURCE_FREEZE_V1.json", freeze_pin, record["io"])
                record["freeze_after"] = freeze_pin
            except BaseException as error:
                record["errors"].append({"phase": "freeze_after", "type": type(error).__name__,
                                         "message": str(error)[:256]})
        if "archive_before" in record:
            try:
                read_bound(Path(args.archive), ARCHIVE_PIN, record["io"])
                record["archive_after"] = ARCHIVE_PIN
            except BaseException as error:
                record["errors"].append({"phase": "archive_after", "type": type(error).__name__,
                                         "message": str(error)[:256]})
        record["source_and_inputs_after"] = after
        if record["errors"] or time.monotonic()-wall0 >= LIMITS["wall_seconds"]:
            if time.monotonic()-wall0 >= LIMITS["wall_seconds"]:
                record["errors"].append({"phase": "late_terminal", "type": "WallBudget",
                                         "message": "normal terminal observed outside 40 seconds"})
            record["completed"] = False
            record["status"] = "failed"
        signal.alarm(0)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        record["cost_before_final_receipt"] = {
            "wall_seconds": time.monotonic()-wall0, "user_seconds": usage.ru_utime,
            "system_seconds": usage.ru_stime, "max_rss_KiB": usage.ru_maxrss,
            "scope": "this process through source/input after checks; excludes final receipt I/O and exit"}
        record["receipt_io_scope"] = "io snapshot excludes this final receipt write/fsync and stdout"
        raw = encode(record, LIMITS["receipt_bytes"])
        receipt_pin = None
        if owned:
            try:
                need(record["io"].get("output_bytes_returned", 0) + len(raw) <=
                     LIMITS["total_output_bytes"], "FINAL_TOTAL_OUTPUT_CAP")
                receipt_pin = write_new(out/"RUN_RECEIPT_V1.json", raw, {})
            except BaseException as error:
                record["completed"] = False
                record["status"] = "failed"
                record["errors"].append({"phase": "receipt_write", "type": type(error).__name__,
                                         "message": str(error)[:256]})
        if receipt_pin is None:
            raw = encode(record, LIMITS["receipt_bytes"])
            sys.stdout.buffer.write(raw)
        else:
            brief = {"completed": record["completed"], "status": record["status"],
                     "receipt": receipt_pin, "candidate_routes": record.get("candidate_routes"),
                     "selected_retention_passes": record.get("selected_retention_passes"),
                     "errors": record["errors"], "model_calls": 0, "native_gated_forward": False}
            sys.stdout.buffer.write(encode(brief, LIMITS["stdout_bytes"]))
        sys.stdout.buffer.flush()
    return 0 if record["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
