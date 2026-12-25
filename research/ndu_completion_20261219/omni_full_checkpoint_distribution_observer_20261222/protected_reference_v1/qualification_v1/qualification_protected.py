"""Thirty new finite cases; genuine wheel bytes, explicitly synthetic FS and transport."""
import copy
import struct
import time
import traceback
from fixture_fs import patched
from fixture_reference import CreateFS, ReferenceFS, OUTPUT
from fixture_records import record_fixture
from qualification_cases import base_objects, narrow_owner

IDS = ["P01", "P02"] + ["N" + str(i).zfill(2) for i in range(1, 29)]
CREATE_FAULTS = {"P01": "short_write", "N11": "output_missing", "N12": "output_symlink",
    "N13": "output_uid", "N14": "reference_exists", "N15": "file_race", "N16": "zero_write",
    "N17": "fsync_error", "N18": "creation_parent_changed", "N19": "protected_extra",
    "N20": "write_and_close", "N21": "close_only", "N28": "write_and_close"}


def need(ok, name):
    if not ok:
        raise ValueError("qualification_" + name)


def malformed(case, raw):
    data = bytearray(raw)
    if case == "N03":
        data[100] ^= 1
    elif case == "N05":
        struct.pack_into("<H", data, 2235009 + 8, 8)  # descriptor bit; full SHA rejects first
    elif case == "N06":
        struct.pack_into("<L", data, 2235009 + 38, 0o120777 << 16)
    elif case == "N07":
        struct.pack_into("<L", data, len(data) - 6, 2235010)
    elif case == "N08":
        data[1660864 + 61] ^= 1
    else:
        raise ValueError("unknown_malformed_case")
    return data


def verify(helper, fs, official, observation, change=None):
    fixed, dist, known, regions = base_objects(helper, fs, official)
    registered = fs.registered()
    if change == "root":
        fixed["protected_reference"]["output_root"] = "/another/owner"
    return helper.verify_copy(fixed, dist, known, regions, 1.0, observation, registered)


def action(case, helper, fs, raw, body, official, closure_text, official_text, observation, extra):
    if case in {"N01", "N02", "N03", "N04", "N05", "N06", "N07", "N08"}:
        receipt, rows = copy.deepcopy(official["receipt"]), copy.deepcopy(official["rows"])
        supplied = raw
        if case == "N01":
            receipt["url"] = "https://invalid.example/not_requested"
        elif case == "N02":
            supplied = raw[:-1]
        elif case == "N04":
            rows[helper.MEMBER]["sha256"] = "0" * 64
        elif case in {"N03", "N05", "N06", "N07", "N08"}:
            supplied = malformed(case, raw)
            extra["format_guard_reached"] = False
            extra["rejection_scope"] = "production_whole_SHA_gate; deeper format guard not separately executed"
        observation["zip_members_checked"] = 0
        return helper.extract_fixed_member(supplied, receipt, rows, 1.0, observation)
    if case in {"P02", "N09", "N28"}:
        rec, dist = record_fixture(helper, fs, raw, official, official_text,
                                   "emit_and_response" if case == "N28" else "")
        extra["record_fixture"] = rec
        if case == "N09":
            rec.retained_record_bytes = (32 << 20) - 704288 - 9697 + 1
        first = rec.record(dist)
        before = (len(fs.write_calls), len(fs.opened), len(rec.requests), len(rec.protected_reference_attempts))
        second = rec.record(dist)
        extra.update(cached_same_object=first is second, cached_no_extra_io=before ==
            (len(fs.write_calls), len(fs.opened), len(rec.requests), len(rec.protected_reference_attempts)))
        return second
    if case == "N10":
        return helper.prepare_reference(raw, official["receipt"], official["rows"], "relative/output", 1.0, observation)
    if case in CREATE_FAULTS:
        proof = helper.prepare_reference(raw, official["receipt"], official["rows"], OUTPUT, 1.0, observation)
        if case == "P01":
            fs.proof = proof
            extra["verify_observation"] = {}
            extra["verified"] = verify(helper, fs, official, extra["verify_observation"])
        return proof
    if case == "N22":
        fs.nodes[helper.REFERENCE].st_nlink = 2
    elif case == "N24":
        fs.nodes[fs.protected].st_ino += 1
    elif case == "N25":
        fs.nodes[fs.protected].st_ino = fs.nodes[helper.REFERENCE].st_ino
        fs.proof["reference"]["stat"] = helper.node(fs.nodes[fs.protected])
    elif case == "N26":
        fs.contents[helper.PROVIDER] = bytes([body[0] ^ 1]) + body[1:]
    elif case == "N27":
        owner, regions = narrow_owner(helper, fs, official, closure_text)
        owner._loaded(helper.PROVIDER, False, {"stage": "mapped_file", "mapped_regions": regions})
        fs.fault = "close_installed_late"
        return owner.close()
    return verify(helper, fs, official, observation, "root" if case == "N23" else None)


def evidence(case, helper, fs, observation, extra, error):
    if case == "P01":
        v = extra["verified"]
        return (observation["completed"] and observation["work"]["write_returned_bytes"] == 704288 and
            observation["work"]["write_calls"] > 11 and len(fs.fsync_calls) == 3 and
            observation["readback"]["returned_bytes"] == 704288 and observation["readback"]["eof"] and
            v["official_reference"]["stat"]["inode"] != v["installed_reference"]["stat"]["inode"])
    if case == "P02":
        rec = extra["record_fixture"]
        return (extra["cached_same_object"] and extra["cached_no_extra_io"] and len(rec.requests) == 1 and
            len(rec.protected_reference_attempts) == 1 and rec.retained_reference_bytes == 704288 and
            rec.retained_record_bytes == 9697)
    if case in {"N01", "N02", "N04"}:
        return not fs.opened and observation["zip_members_checked"] == 0
    if case in {"N03", "N05", "N06", "N07", "N08"}:
        return not fs.opened and observation["zip_members_checked"] == 0 and extra["format_guard_reached"] is False
    if case == "N09":
        rec = extra["record_fixture"]
        return (not rec.protected_reference_attempts and rec.retained_reference_bytes == 0 and
            fs.write_bytes == 9697 and fs.reference_parent not in fs.nodes)
    if case == "N10":
        return not fs.opened
    if case in {"N11", "N12"}:
        return observation["work"]["mkdir_returns"] == 0 and observation["work"]["write_returned_bytes"] == 0
    if case == "N13":
        return (observation["directory_check"]["path"] == OUTPUT and
            observation["directory_check"]["stat"]["uid"] == 1000 and not fs.mkdirs)
    if case in {"N14", "N15"}:
        return observation["work"]["write_calls"] == 0 and not observation["completed"]
    if case == "N16":
        return observation["work"]["write_calls"] == 1 and observation["work"]["write_returned_bytes"] == 0
    if case == "N17":
        return observation["work"]["fsync_attempts"] == 1 and observation["work"]["fsync_returns"] == 0
    if case == "N18":
        return observation["directory_check"]["path"] == OUTPUT and not observation["completed"]
    if case == "N19":
        return observation["readback"]["returned_bytes"] == 704289 and observation["completed"] is False
    if case == "N20":
        return (observation["work"]["write_calls"] == 2 and observation["work"]["write_returned_bytes"] == 1000 and
            len(observation["cleanup_errors"]) == 1 and
            any("protected_reference_close" in n for n in error["notes"]))
    if case == "N21":
        return observation["work"]["write_returned_bytes"] == 704288 and len(observation["cleanup_errors"]) == 1
    if case == "N22":
        return observation["installed_reference"]["stat"]["links"] == 2 and "reference" not in observation
    if case == "N23":
        return "reference" not in observation
    if case in {"N24", "N25"}:
        return observation["reference"]["returned_bytes"] == 704288 and "provider" not in observation
    if case == "N26":
        return observation["provider"]["returned_bytes"] == 704288
    if case == "N27":
        return fs.legacy_calls == 3
    if case == "N28":
        rec = extra["record_fixture"]
        notes = error["notes"]
        return (rec.response_close_attempts == 1 and len(rec.protected_reference_attempts) == 1 and
            rec.protected_reference_attempts[0]["work"]["write_returned_bytes"] == 1000 and
            any("protected_reference_close" in n for n in notes) and
            any("official_wheel_failure_emit" in n for n in notes) and
            any("official_wheel_response_close" in n for n in notes))
    return False


def run_case(case, helper, raw, body, official, closure_text, official_text):
    key = case["id"]
    created = key in CREATE_FAULTS or key in {"P02", "N09", "N10"}
    fs = CreateFS(helper, body, CREATE_FAULTS.get(key, "")) if created else ReferenceFS(helper, body)
    original = helper.os, helper.Path, helper.time
    observation, extra, error, detail = {}, {}, None, None
    try:
        with patched(helper, fs):
            action(key, helper, fs, raw, body, official, closure_text, official_text, observation, extra)
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "notes": getattr(exc, "__notes__", [])}
        if case["accept"] or error["type"] != case["error_type"] or not error["message"].startswith(case["error_rule"]):
            detail = traceback.format_exc()
    try:
        particular = bool(evidence(key, helper, fs, observation, extra, error))
        evidence_error = None
    except BaseException:
        particular, evidence_error = False, traceback.format_exc()
    accepted = error is None
    rule = accepted if case["accept"] else (error is not None and error["type"] == case["error_type"] and
                                            error["message"].startswith(case["error_rule"]))
    checks = {"expected_classification": accepted == case["accept"], "first_error_rule": bool(rule),
        "bounded_mock_descriptor_lifecycle": fs.lifecycle(),
        "helper_globals_restored": all(a is b for a, b in zip(original, (helper.os, helper.Path, helper.time))),
        "specific_evidence": particular, "no_real_provider_or_transport": True}
    rec = extra.pop("record_fixture", None)
    if rec is not None:
        extra["record"] = {"synthetic_requests": rec.requests, "response_close_attempts": rec.response_close_attempts,
            "reference_attempts": rec.protected_reference_attempts, "events": rec.events,
            "reserved_reference_bytes": rec.retained_reference_bytes, "record_bytes": rec.retained_record_bytes}
    return {"case": key, "name": case["name"], "accepted": accepted, "checks": checks, "error": error,
        "unexpected_traceback": detail, "evidence_error": evidence_error, "observed": observation, "extra": extra,
        "mock_read_calls": fs.reads, "mock_opened": len(fs.opened), "mock_close_attempts": len(fs.close_attempts),
        "mock_unclosed_after_injected_failure": len(fs.fds), "mock_writes": getattr(fs, "write_calls", []),
        "mock_write_returned_bytes": getattr(fs, "write_bytes", 0), "mock_fsync": getattr(fs, "fsync_calls", []),
        "actual_provider_files_opened": 0, "actual_network_requests": 0, "native_library_loaded": False}


def run_all(helper, raw, body, official, closure_text, official_text, plan, deadline, records):
    need(plan["cases"] == 30 and plan["checks"] == 180 and plan["expected_accepts"] == 2 and
         plan["expected_rejects"] == 28 and [r["id"] for r in plan["items"]] == IDS, "protected_fixed_case_plan")
    for row in plan["items"]:
        need(time.monotonic() < deadline, "protected_program_deadline")
        records.append(run_case(row, helper, raw, body, official, closure_text, official_text))
    need(time.monotonic() < deadline, "protected_return_deadline")
    return {"cases": len(records), "checks": sum(len(r["checks"]) for r in records),
        "accepted": sum(r["accepted"] for r in records), "rejected": sum(not r["accepted"] for r in records),
        "all_checks_true": all(all(r["checks"].values()) for r in records),
        "real_directory_admission": False, "model_calls": 0, "provider_files_opened": 0,
        "native_library_loads": 0, "actual_network_requests": 0}
