"""Exact Root-accepted fractions observation consumer; no runtime discovery/import.
Called only after every local source byte is admitted. Parent owns all read I/O.
The old182 map is copied intact; only explicitly approved observed extras are added.
"""
import hashlib
import json

SOURCE_PIN = {"bytes":14453,"sha256":"d4a2792ee4331345e298d09f0761c575c8633904871a862ac2f74a70467af2ac"}
BASE_PIN = {"bytes":47926,"sha256":"10ad19597036d648b8cfca414bda258329c6842c55dfd26fb2f6ef91d1e3d47c"}
FILES = {"FRACTIONS_OBSERVATION.json": 2 << 20,
         "FRACTIONS_H_STATUS.json": 32768, "FRACTIONS_H_READ.json": 8 << 20}
FIELDS = {"schema", "accepted_by_Root", "publication", "H", "inputs", "approved_files"}


def need(ok, rule):
    if not ok:
        raise ValueError(rule)


def unique(pairs):
    out = {}
    for k, value in pairs:
        need(k not in out, "duplicate fractions evidence key")
        out[k] = value
    return out


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite fractions evidence")))


def hexword(value, width):
    return type(value) is str and len(value) == width and set(value) <= set("0123456789abcdef") and value != "0" * width


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def validate_slot(slot):
    need(type(slot) is dict and set(slot) == FIELDS
         and slot["schema"] == "hepta.english384.approved-fractions-extension.v1"
         and slot["accepted_by_Root"] is True and hexword(slot["publication"], 40),
         "explicit_Root_extension_acceptance")
    h = slot["H"]
    need(type(h) is dict and set(h) == {"job_id", "request_digest", "exit_code",
         "complete", "durable", "terminal", "stdout_eof", "stderr_eof"}
         and type(h["job_id"]) is str and 1 <= len(h["job_id"]) <= 128
         and hexword(h["request_digest"], 64) and type(h["exit_code"]) is int
         and h["exit_code"] == 0 and all(h[k] is True for k in
             ("complete", "durable", "terminal", "stdout_eof", "stderr_eof")),
         "original_extension_H0_complete")
    need(type(slot["inputs"]) is dict and set(slot["inputs"]) == set(FILES),
         "exact_three_original_extension_files")
    for name, cap in FILES.items():
        b = slot["inputs"][name]
        need(type(b) is dict and set(b) == {"bytes", "sha256"}
             and type(b["bytes"]) is int and 0 < b["bytes"] <= cap
             and hexword(b["sha256"], 64), "explicit_extension_input_pin:" + name)
    extra = slot["approved_files"]
    need(type(extra) is dict and 1 <= len(extra) <= 32,
         "bounded_explicit_extension_file_catalog")
    for path, b in extra.items():
        need(type(path) is str and path.startswith("/") and "\x00" not in path
             and len(path) <= 1024 and type(b) is dict and set(b) == {"bytes", "sha256"}
             and type(b["bytes"]) is int and 0 < b["bytes"] <= 64 << 20
             and hexword(b["sha256"], 64), "extension_file_identity")
    need(sum(b["bytes"] for b in extra.values()) <= 64 << 20,
         "extension_total_byte_cap")


def admit_extension(original, slot, raws):
    validate_slot(slot)
    need(type(raws) is dict and set(raws) == set(FILES), "three_complete_extension_inputs")
    for name in FILES:
        need(type(raws[name]) is bytes and pin(raws[name]) == slot["inputs"][name],
             "extension_full_input_pin:" + name)
    report = decode(raws["FRACTIONS_OBSERVATION.json"])
    status = decode(raws["FRACTIONS_H_STATUS.json"])
    read = decode(raws["FRACTIONS_H_READ.json"])
    h = slot["H"]
    need(status["job_id"] == read["job_id"] == h["job_id"]
         and status["exit_code"] == 0 and status["state"] == "succeeded"
         and all(status[k] is True for k in
             ("output_complete", "output_durable", "terminal_publication_confirmed"))
         and all(status[k] is False for k in ("timed_out", "cancelled", "automatic_retry")),
         "actual_fractions_terminal_status")
    need(type(read) is dict and set(read) == {"schema", "host", "job_id",
         "stdout_bytes", "stdout_sha256", "pages"}
         and read["schema"] == "hepta.english384.fractions-original-read-pages.v1"
         and read["host"] == "rog" and read["stdout_bytes"] == 143816
         and read["stdout_bytes"] == len(raws["FRACTIONS_OBSERVATION.json"])
         and read["stdout_sha256"] == pin(raws["FRACTIONS_OBSERVATION.json"])["sha256"]
         and type(read["pages"]) is list and len(read["pages"]) == 9,
         "nine_real_read_pages_complete_container")
    chunks, cursor = [], 0
    empty = {"bytes_hex": "", "eof": True, "next_offset": 0,
             "offset": 0, "size": 0, "text": ""}
    stream_fields = set(empty)
    for i, page in enumerate(read["pages"]):
        need(type(page) is dict and set(page) == {"audit_recorded", "job_id", "stderr", "stdout"}
             and page["audit_recorded"] is True and page["job_id"] == h["job_id"]
             and page["stderr"] == empty, "original_page_identity_and_empty_stderr")
        row = page["stdout"]
        count = min(16384, 143816 - cursor)
        need(type(row) is dict and set(row) == stream_fields
             and type(row["bytes_hex"]) is str and len(row["bytes_hex"]) == 2 * count
             and row["offset"] == cursor and row["next_offset"] == cursor + count
             and row["size"] == 143816 and row["eof"] is (i == 8),
             "exact_contiguous_original_stdout_page")
        raw = bytes.fromhex(row["bytes_hex"])
        need(len(raw) == count and type(row["text"]) is str
             and row["text"].encode("utf-8") == raw, "original_hex_text_page_bytes")
        chunks.append(raw)
        cursor += count
    streams = {"stdout": b"".join(chunks), "stderr": b""}
    need(cursor == 143816 and streams["stdout"] == raws["FRACTIONS_OBSERVATION.json"],
         "whole_stdout_equals_nine_original_pages_no_late_notice")
    for name, raw in streams.items():
        need(status["log_bytes"][name]["seen"] == status["log_bytes"][name]["stored"] == len(raw)
             and status["log_errors"][name] is None and status["log_synced"][name] is True
             and status["log_truncated"][name] is False, "full_paged_stream_terminal_log:" + name)
    need(report["schema"] == "hepta.english384.fractions-closure-observation.v1"
         and report["complete"] is report["passed"] is True and report["first_error"] is None
         and report["errors"] == report["cleanup_errors"] == []
         and report["source"] == SOURCE_PIN and report["base_binding"] == BASE_PIN
         and report["interpreter"] == original["python"]
         and report["import_attempts"] == report["import_returns"] == 1
         and all(report[k] == 0 for k in ("Fraction_arithmetic_calls", "models", "teacher", "fits",
             "network", "subprocesses", "non_stdio_writes"))
         and report["old_catalog_changed"] is False
         and report["extension_automatically_approved"] is False
         and report["new_numeric_epoch_qualified"] is False
         and report["all182_files_read"] is False and report["loaded_files_only_hashed"] is True
         and report["io"]["opens"] == report["io"]["closes"],
         "one_readonly_import_no_science_or_cleanup_failure")
    base, after, final = (report[name] for name in ("baseline", "after_import", "final"))
    old = original["files"]
    need(len(old) == 182 and original["actual"] is True
         and all(row["complete"] is True for row in (base, after, final))
         and "fractions" not in base["modules"] and after["modules"]["fractions"]["kind"] == "file"
         and after["modules"] == final["modules"] and after["files"] == final["files"]
         and after["maps"]["files"] == final["maps"]["files"]
         and after["executable"] == final["executable"],
         "complete_three_snapshot_fraction_origin")
    need(all(after["modules"].get(k) == v for k, v in base["modules"].items())
         and all(after["files"].get(k) == v for k, v in base["files"].items()),
         "old_observed_origins_and_metadata_preserved")
    need(all(row["pin"] == old[path] for path, row in after["files"].items() if path in old),
         "all_intersecting_old182_pins_unchanged")
    delta = {path: row["pin"] for path, row in after["files"].items() if path not in old}
    need(delta == report["observed_extension"] == slot["approved_files"]
         and set(delta) == set(after["extra_over_old_catalog"]) == set(final["extra_over_old_catalog"])
         and report["extension_before_import_identity"] ==
             {path: base["files"].get(path) for path in delta},
         "only_exact_Root_approved_observed_extension")
    roots = [original["python"]["prefix"], "/usr/lib", "/usr/bin"]
    need(all(any(path == root or path.startswith(root + "/") for root in roots) for path in delta),
         "extension_within_original_public_runtime_roots")
    need(after["modules"]["fractions"]["file"] in delta
         and all(row["file"] in after["files"] for row in after["modules"].values()
                 if row["kind"] == "file")
         and set(after["maps"]["files"]) <= set(after["files"]),
         "observed_module_and_DSO_file_union")
    runtime = dict(original)
    runtime["files"] = dict(old)
    runtime["files"].update(delta)
    need(len(runtime["files"]) == 182 + len(delta)
         and all(runtime["files"][k] == v for k, v in old.items()),
         "old182_not_replaced_or_weakened")
    receipt = {"schema": "hepta.english384.fractions-extension-admission.v1",
        "complete": True, "publication": slot["publication"], "H": dict(h),
        "input_pins": dict(slot["inputs"]), "old_files": 182,
        "approved_extra_files": delta, "old_catalog_changed": False,
        "observer_is_not_numeric_qualification": True,
        "current_full_preflight_before_fraction_import_required": True,
        "current_before_after_complete_epoch_required": True}
    return runtime, receipt
