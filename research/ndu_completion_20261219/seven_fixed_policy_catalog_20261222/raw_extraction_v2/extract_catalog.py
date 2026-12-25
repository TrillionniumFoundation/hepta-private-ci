"""Fixed seven-column NPZ -> 42 raw payloads. No NumPy, Torch, model or LP."""
import argparse
import ast
import binascii
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import struct
import sys
import time
import zipfile

SOURCE = Path("/home/qian-qi/.cache/ndu-seven-policy-lp-extract-source-282018167c22-v2/extract_catalog.py")
OUTPUT = Path("/home/qian-qi/.cache/ndu-seven-policy-lp-extract-result-282018167c22-v2/result_v1")
RESCORE = Path("/home/qian-qi/.cache/ndu-seven-fixed-endpoint-rescore-282018167c22-v1")
FREEZE = dict(bytes=3017, sha256="50d329aa44215632f9321b1ee744994e4cb4dc977b4dc7d64d87ea55c6c2fe41")
PYTHON = dict(bytes=7477160, sha256="52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41")
ORDER = ("initial_baseline", "mean600", "full_root600", "raw_selected600", "cv_n1_600", "cv_n2_600", "same_mu600")
FIELDS = ("id", "metrics", "root_moment_eta5", "quality", "pixel", "macs", "utility", "route_mass")
WIDTH = dict(id=1, metrics=4, root_moment_eta5=1, quality=1, pixel=1, macs=1, utility=1, route_mass=5)
ID_SHA = {"P": "97a526e6d5ce46623589d3f6011e56f9ff39f3678794a16b25d27768baf6b864",
          "C": "7cad6a27ab0585a3270778f1074010cbe20817e7e434bbfac1aa36580fd38c83"}
H_KEYS = ("job_id", "request_digest", "exit_code", "complete", "durable", "terminal_confirmed", "stdout_bytes", "stderr_bytes")
START = time.monotonic()
FINAL = START + 27
IO = dict(opens=0, read_calls=0, reserved_bytes=0, returned_bytes=0, observations=[], cleanup_errors=[])
WORK = dict(archives_started=0, archives_complete=0, members_started=0, members_complete=0,
            member_read_calls=0, member_reserved_bytes=0, member_returned_bytes=0,
            ID_words=0, float_words=0, interface_ID_words=0, metric_join_words=0,
            copied_C_bytes=0, selected_bytes=0, hash_bytes=0)
OUT = dict(attempts=[], files={}, reserved_bytes=0, returned_bytes=0)
BEFORE = {}
FINAL_ERRORS = []


def need(ok, why):
    if not ok:
        raise ValueError(why)


def checkpoint(final=False):
    need(time.monotonic() < (FINAL if final else START + 20), "extract_deadline")


def pin(raw):
    WORK["hash_bytes"] += len(raw)
    need(WORK["hash_bytes"] <= 64 << 20, "hash_byte_cap")
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def valid_pin(p, cap):
    return (type(p) is dict and set(p) == {"bytes", "sha256"}
            and type(p["bytes"]) is int and 0 < p["bytes"] <= cap
            and type(p["sha256"]) is str and len(p["sha256"]) == 64
            and all(c in "0123456789abcdef" for c in p["sha256"]))


def stamp(s):
    return {k: getattr(s, k) for k in ("st_dev", "st_ino", "st_mode", "st_nlink",
                                      "st_size", "st_mtime_ns", "st_ctime_ns")}


def read(path, expected, cap, role, phase):
    checkpoint(True)
    item = dict(role=role, phase=phase, path=str(path), expected=expected, before=None,
                after=None, returned=None, error=None)
    IO["observations"].append(item)
    stream, fd, primary, raw = None, None, None, None
    try:
        need(valid_pin(expected, cap) and path.is_absolute() and path.resolve(strict=True) == path,
             "absolute_exact_input")
        s = path.lstat(); item["before"] = stamp(s)
        need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size == expected["bytes"], "regular_input_size")
        need(IO["opens"] < 64 and IO["read_calls"] < 64
             and IO["reserved_bytes"] + s.st_size + 1 <= 40 << 20, "input_pre_read_cap")
        IO["opens"] += 1
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        stream = os.fdopen(fd, "rb"); fd = None
        need(stamp(os.fstat(stream.fileno())) == item["before"], "same_input_fd")
        IO["read_calls"] += 1; IO["reserved_bytes"] += s.st_size + 1
        raw = stream.read(s.st_size + 1)
        IO["returned_bytes"] += len(raw); item["returned"] = pin(raw)
        item["after"] = stamp(path.lstat())
        need(item["before"] == item["after"] == stamp(os.fstat(stream.fileno()))
             and item["returned"] == expected, "unchanged_exact_input")
        if phase == "before":
            need(role not in BEFORE, "one_first_read_per_role")
            BEFORE[role] = dict(path=str(path), expected=expected, cap=cap, natural=item["before"])
        elif phase == "after":
            need(BEFORE[role]["natural"] == item["before"], "same_current_metadata_before_after")
    except BaseException as error:
        primary = error; item["error"] = dict(type=type(error).__name__, message=str(error)[:1000])
    for close in ([lambda: os.close(fd)] if fd is not None else []) + ([stream.close] if stream is not None else []):
        try:
            close()
        except BaseException as error:
            IO["cleanup_errors"].append(dict(type=type(error).__name__, message=str(error)[:1000]))
            if primary is None:
                primary = error
    if primary is not None:
        raise primary
    return raw


def unique_object(pairs):
    result = {}
    for k, v in pairs:
        need(k not in result, "duplicate_JSON_key"); result[k] = v
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique_object,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError("nonfinite_JSON:" + x)))


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def put(name, raw, emergency=False):
    checkpoint(True)
    need(name in ("PAYLOADS.bin", "OFFSETS.json", "RESULT.json", "MANIFEST.json", "FINALIZATION_FAILED.json")
         and len(OUT["attempts"]) < 5, "fixed_output_name")
    need(len(raw) <= 1 << 20 and OUT["reserved_bytes"] + len(raw) <= (2 << 20) - (0 if emergency else 65536),
         "output_pre_write_cap")
    OUT["reserved_bytes"] += len(raw)
    event = dict(name=name, expected=pin(raw), returned=0, readback=False)
    OUT["attempts"].append(event)
    with (OUTPUT / name).open("xb") as stream:
        event["returned"] = stream.write(raw); OUT["returned_bytes"] += event["returned"]
        need(event["returned"] == len(raw), "complete_output_write")
        stream.flush(); os.fsync(stream.fileno())
    need(read(OUTPUT / name, event["expected"], 1 << 20, "output/" + name, "readback") == raw,
         "complete_output_readback")
    event["readback"] = True; OUT["files"][name] = event["expected"]


def npy(data, field, n):
    need(data[:6] == b"\x93NUMPY" and tuple(data[6:8]) in ((1, 0), (2, 0)), "fixed_NPY_version")
    start = 10 if data[6] == 1 else 12
    need(len(data) >= start, "NPY_prefix")
    length = struct.unpack("<H" if start == 10 else "<I", data[8:start])[0]
    need(0 < length <= 1024 and start + length <= len(data), "NPY_header_cap")
    header = ast.literal_eval(data[start:start + length].decode("latin1").strip())
    shape = (n, WIDTH[field]) if field in ("metrics", "route_mass") else (n,)
    dtype = "<i8" if field == "id" else "<f8"
    need(type(header) is dict and set(header) == {"descr", "fortran_order", "shape"}
         and type(header["descr"]) is str and header["descr"] == dtype
         and type(header["fortran_order"]) is bool and header["fortran_order"] is False
         and type(header["shape"]) is tuple and all(type(x) is int for x in header["shape"])
         and header["shape"] == shape, "exact_C_little_endian_NPY")
    payload = data[start + length:]
    need(len(payload) == n * WIDTH[field] * 8, "exact_member_payload")
    if field == "id":
        values = [x[0] for x in struct.iter_unpack("<q", payload)]
        WORK["ID_words"] += len(values)
        need(all(0 <= x < 1797 for x in values) and len(set(values)) == n, "unique_ID_domain")
    else:
        for (word,) in struct.iter_unpack("<Q", payload):
            WORK["float_words"] += 1
            need(((word >> 52) & 2047) != 2047, "finite_saved_f64")
            if field == "root_moment_eta5":
                need(0 < word < 0x7ff0000000000000, "positive_saved_moment")
    need(WORK["ID_words"] <= 11130 and WORK["float_words"] <= 155820, "whole_word_cap")
    return payload, dtype, list(shape)


def archive(raw, name, domain, members):
    checkpoint(); n = 1078 if domain == "P" else 512
    WORK["archives_started"] += 1
    need(WORK["archives_started"] <= 14, "fourteen_archives")
    table = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        need(len(infos) == 8 and {x.filename for x in infos} == {f + ".npy" for f in FIELDS}
             and len({x.filename for x in infos}) == 8, "all_eight_unique_members")
        for field in FIELDS:
            checkpoint(); info = z.getinfo(field + ".npy")
            size = n * WIDTH[field] * 8
            need(not info.is_dir() and not info.flag_bits & 1
                 and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                 and size + 10 <= info.file_size <= size + 1036
                 and stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG), "bounded_regular_zip_member")
            WORK["members_started"] += 1
            need(WORK["members_started"] <= 112, "all_member_cap")
            event = dict(archive=name, member=field, advertised_bytes=info.file_size,
                         returned=0, CRC_expected=info.CRC, CRC_actual=None, complete=False)
            members.append(event)
            data = bytearray()
            with z.open(info, "r") as stream:
                while True:
                    checkpoint(); count = min(65536, info.file_size - len(data) + 1)
                    need(count > 0 and WORK["member_read_calls"] < 448
                         and WORK["member_reserved_bytes"] + count <= 2 << 20, "member_pre_read_cap")
                    WORK["member_read_calls"] += 1; WORK["member_reserved_bytes"] += count
                    part = stream.read(count); WORK["member_returned_bytes"] += len(part)
                    event["returned"] += len(part); data.extend(part)
                    need(len(data) <= info.file_size, "member_overrun")
                    if not part:
                        break
            need(len(data) == info.file_size, "whole_member_EOF")
            event["CRC_actual"] = binascii.crc32(data) & 0xffffffff
            need(event["CRC_actual"] == info.CRC, "whole_member_CRC")
            payload, dtype, shape = npy(data, field, n)
            table[field] = bytes(payload)
            event.update(complete=True, NPY=pin(data), payload=pin(payload), dtype=dtype, shape=shape)
            WORK["members_complete"] += 1
    need(pin(table["id"]) == dict(bytes=n * 8, sha256=ID_SHA[domain]), "frozen_P_C_ID_bytes")
    for i in range(n):
        checkpoint()
        for col, field in ((0, "root_moment_eta5"), (2, "pixel")):
            need(table["metrics"][32*i+8*col:32*i+8*(col+1)] == table[field][8*i:8*(i+1)], "metric_payload_join")
        WORK["metric_join_words"] += 2
        need(WORK["metric_join_words"] <= 22260, "metric_join_word_cap")
        quality = struct.unpack_from("<Q", table["quality"], 8*i)[0]
        negative = struct.unpack_from("<Q", table["metrics"], 32*i+8)[0]
        need(negative == (quality ^ (1 << 63)), "negative_quality_word_join")
    WORK["archives_complete"] += 1
    return table


def admitted_result(plan, result, manifest, freeze):
    need(plan["ready"] is True and plan["automatic_retry"] is False
         and plan["source_path"] == str(SOURCE) and plan["output"] == str(OUTPUT)
         and plan["actual_root"] == str(RESCORE / "run_v4"), "Root_completed_exact_plan")
    h = plan["original_H"]
    need(type(h) is dict and type(h["exit_code"]) is int and h["exit_code"] == 0
         and all(h[k] is True for k in ("complete", "durable", "terminal_confirmed", "stdout_eof", "stderr_eof"))
         and type(h["job_id"]) is str and 0 < len(h["job_id"]) <= 100
         and type(h["request_digest"]) is str and len(h["request_digest"]) == 64
         and all(c in "0123456789abcdef" for c in h["request_digest"])
         and all(type(h[k]) is int and 0 <= h[k] < 1 << 53 for k in ("stdout_bytes", "stderr_bytes")),
         "Root_terminal_projection_not_status_query")
    need(result["schema"] == "hepta.seven-fixed-endpoint-rescore.result.v1"
         and result["source_revision"] == freeze["source_revision"] == 4 and result["passed"] is True
         and result["first_error"] is None and result["final_errors"] == []
         and result["runtime_preflight_status"] == "complete_in_this_H", "closed_rescore_result")
    need(result["authorization"]["source_freeze"] == FREEZE and freeze["source_root"] == str(RESCORE / "source_v4")
         and len(freeze["files"]) == 23 and result["source_before"] == result["source_after"] == freeze["files"]
         and result["input_before"] == result["input_after"] == result["profile"]["input_files"]
         and len(result["input_before"]) == 25, "rescore_source_input_join")
    ep = result["current_epoch"]
    before, after = ep["snapshots"]["before"], ep["snapshots"]["after"]
    need(before["complete"] is True and after["complete"] is True
         and ep["cleanup_errors"] == [] and all(r["cleanup_errors"] == [] for r in ep["readers"])
         and before["files"] == after["files"] and before["modules"] == after["modules"]
         and before["maps"]["files"] == after["maps"]["files"]
         and before["maps"]["kernel_executable"] == after["maps"]["kernel_executable"],
         "closed_recorded_epoch")
    for row in (before, after):
        need(row["maps"]["files"] == row["maps_after"]["files"]
             and row["maps"]["kernel_executable"] == row["maps_after"]["kernel_executable"],
             "each_recorded_snapshot_closed")
    study = result["study"]
    need(tuple(study["completed"]) == ORDER and tuple(study["attempted"]) == ORDER
         and study["training_updates"] == study["reverse_calls"] == study["random_draws"] == study["root_log_calls"] == 0
         and all(study[k]["passed"] is True and study[k]["first_error"] is None
                 for k in ("layout_qualification", "module_qualification")), "seven_completed_columns")
    outputs = result["outputs"]
    need(len(outputs) == 22 and manifest == dict(outputs, **{"RESULT.json": plan["result"]}), "exact_original_manifest")
    expected_names = [a + "." + d + ".npz" for a in ORDER for d in ("P1078", "C512")]
    need(set(plan["archives"]) == set(expected_names)
         and all(plan["archives"][n] == outputs[n] and valid_pin(outputs[n], 1 << 18) for n in expected_names),
         "fourteen_fixed_archive_pins")
    return ep, study


def main():
    record = dict(schema="hepta.seven-policy.raw-extraction.result.v1", passed=False, first_error=None,
                  source_revision=2, producer_revision=4,
                  final_errors=FINAL_ERRORS, work=WORK, IO=IO, members=[], original_H=None,
                  accounting_scope="snapshot before RESULT serialization; terminal stdout has final accounting",
                  status_query_performed=False, numpy=False, Torch=False, model_calls=0,
                  AD_calls=0, exp_calls=0, log_calls=0, LP_calls=0)
    made, plan, blocks, offsets, packet_plan = False, None, [], [], None
    try:
        parser = argparse.ArgumentParser(__doc__)
        parser.add_argument("--plan", type=Path, required=True)
        parser.add_argument("--plan-sha256", required=True)
        args = parser.parse_args()
        need(__debug__ and sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1
             and sys.executable == "/usr/bin/python3.14" and Path(__file__).resolve() == SOURCE
             and sys.version_info[:2] == (3, 14) and sys.byteorder == "little", "fixed_stdlib_startup")
        plan_pin = dict(bytes=args.plan.lstat().st_size, sha256=args.plan_sha256)
        plan = parse(read(args.plan, plan_pin, 65536, "plan", "before"))
        need(plan["schema"] == "hepta.seven-policy.raw-extraction.plan.v1" and plan["ready"] is True,
             "completed_plan_only")
        read(SOURCE, plan["source"], 65536, "source", "before")
        read(Path(sys.executable), PYTHON, 8 << 20, "interpreter", "before")
        need(plan["output"] == str(OUTPUT) and OUTPUT.parent.resolve(strict=True) == OUTPUT.parent, "fixed_new_output_parent")
        OUTPUT.mkdir(exist_ok=False); made = True
        freeze = parse(read(RESCORE / "source_v4/SOURCE_FREEZE.json", FREEZE, 65536, "producer_freeze", "before"))
        result = parse(read(RESCORE / "run_v4/RESULT.json", plan["result"], 6 << 20, "producer_result", "before"))
        manifest = parse(read(RESCORE / "run_v4/MANIFEST.json", plan["manifest"], 131072, "producer_manifest", "before"))
        ep, study = admitted_result(plan, result, manifest, freeze)
        record["original_H"] = plan["original_H"]
        columns, first_ids = [], {}
        for a in ORDER:
            tables = {}
            for domain, suffix in (("P", "P1078"), ("C", "C512")):
                name = a + "." + suffix + ".npz"
                raw = read(RESCORE / "run_v4" / name, plan["archives"][name], 1 << 18, name, "before")
                tables[domain] = archive(raw, name, domain, record["members"])
                WORK["interface_ID_words"] += 1078 if domain == "P" else 512
                need(WORK["interface_ID_words"] <= 11130, "interface_ID_word_cap")
                ids = [v[0] for v in struct.iter_unpack("<q", tables[domain]["id"])]
                if domain not in first_ids:
                    first_ids[domain] = ids
                need(ids == first_ids[domain], "same_ID_order_all_seven")
                for field in ("id", "metrics", "macs"):
                    payload = tables[domain][field]
                    offsets.append(dict(column=a, domain=domain, member=field, offset=WORK["selected_bytes"], **pin(payload)))
                    WORK["selected_bytes"] += len(payload); need(WORK["selected_bytes"] <= 534240, "selected_payload_cap")
                    blocks.append(payload)
            need(first_ids["C"] == first_ids["P"][:512] and first_ids["P"][:2] == [1059, 205], "original_training_ID_prefix")
            for field in FIELDS:
                width = WIDTH[field] * 8
                need(tables["C"][field] == tables["P"][field][:512*width], "all_eight_C_members_are_P_prefix")
                WORK["copied_C_bytes"] += len(tables["C"][field])
            e = study["endpoints"][a]
            need(e["score_completed"] is True and e["parameter_before"] == e["parameter_after"]
                 and len(e["parameter_before"]) == 18 and e["buffers_before"] == e["buffers_after"]
                 and len(e["buffers_before"]) == 3, "original_parameters_and_buffers_unchanged")
            if columns:
                need(e["buffers_before"] == columns[0]["provenance"]["buffers"], "same_buffers_all_columns")
            columns.append(dict(name=a, provenance=dict(P_npz=plan["archives"][a+".P1078.npz"],
                C_npz=plan["archives"][a+".C512.npz"], parameter_identity=e["parameter_before"], buffers=e["buffers_before"])))
        need(WORK["archives_complete"] == 14 and WORK["members_complete"] == 112
             and WORK["ID_words"] == 11130 and WORK["float_words"] == 155820
             and WORK["interface_ID_words"] == 11130 and WORK["metric_join_words"] == 22260
             and WORK["copied_C_bytes"] == 430080 and WORK["selected_bytes"] == 534240, "complete_exact_extraction")
        source = dict(mode="saved_catalog_actual", evaluation_layer="continuous_F64_soft_law_saved_tables",
            eta=5, epsilon_numerator=1, epsilon_denominator=512,
            metric_order=["M","negative_quality","pixel","saved_normalized_MAC"], dispatcher=None,
            epoch_sha256=pin(encoded(ep))["sha256"], producer_source_sha256=FREEZE["sha256"],
            producer_result_sha256=plan["result"]["sha256"], producer_manifest_sha256=plan["manifest"]["sha256"],
            original_H={k: plan["original_H"][k] for k in H_KEYS}, parameter_bytes_unchanged=True,
            source_bytes_unchanged=True, input_bytes_unchanged=True)
        packet_plan = dict(mode="saved_catalog_actual", payload_sha256=None, source=source,
                           P_ids=first_ids["P"], C_ids=first_ids["C"], columns=columns)
        checkpoint()
    except BaseException as error:
        record["first_error"] = dict(type=type(error).__name__, message=str(error)[:2000])
    for role, old in list(BEFORE.items()):
        try:
            read(Path(old["path"]), old["expected"], old["cap"], role, "after")
        except BaseException as error:
            FINAL_ERRORS.append(dict(role=role, type=type(error).__name__, message=str(error)[:1000]))
    success = record["first_error"] is None and not FINAL_ERRORS and not IO["cleanup_errors"] and packet_plan is not None
    if not made:
        print(json.dumps(record, sort_keys=True, allow_nan=False), flush=True)
        return 1
    try:
        if success:
            joined = b"".join(blocks); need(len(joined) == 534240 and len(offsets) == 42, "contiguous_selected_payloads")
            put("PAYLOADS.bin", joined)
            index = dict(schema="hepta.seven-policy.raw-offsets.v1", payload=pin(joined), segments=offsets,
                all_members=record["members"], packet_plan=packet_plan, source=plan["source"],
                input_plan=BEFORE["plan"]["expected"], original_result=plan["result"], original_manifest=plan["manifest"],
                epoch_hash_format="UTF-8 json.dumps(current_epoch,sort_keys=True,separators=(',',':'),allow_nan=False) + LF",
                original_H_scope="Root-authenticated terminal projection; this extractor queries no H API",
                physical_dispatcher=None, actual_LP_solution=None)
            put("OFFSETS.json", encoded(index))
        record["passed"] = success
        record["outputs_before_RESULT"] = dict(OUT["files"])
        record["elapsed_before_RESULT"] = time.monotonic() - START
        put("RESULT.json", encoded(record))
        put("MANIFEST.json", encoded(OUT["files"]))
        checkpoint(True)
        print(json.dumps(dict(passed=success, files=OUT["files"], work=WORK,
                              final_input_IO={k:IO[k] for k in ("opens","read_calls","reserved_bytes","returned_bytes")},
                              wall_seconds=time.monotonic()-START), sort_keys=True, allow_nan=False), flush=True)
        checkpoint(True)
        return 0 if success else 1
    except BaseException as error:
        failure = dict(passed=False, first_error=record["first_error"], final_errors=FINAL_ERRORS,
                       late_error=dict(type=type(error).__name__, message=str(error)[:2000]),
                       files=OUT["files"], work=WORK, output_attempts=OUT["attempts"])
        try:
            put("FINALIZATION_FAILED.json", encoded(failure), True)
        except BaseException as late:
            failure["failure_artifact_error"] = str(late)[:1000]
        print(json.dumps(failure, sort_keys=True, allow_nan=False), flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
