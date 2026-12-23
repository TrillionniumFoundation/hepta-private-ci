"""SOURCE ONLY: fixed offline jieba provenance qualification, not package execution."""
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace
import official_wheels as ow
from fixtures import (DIST, META, WHEEL, ROOT, Dist, closure, edit_then, fixture,
                      ident, link_then, missing_then, official, simple_entries, tar_bytes)

PLAN = {"cases": 36, "accept": 4, "reject": 32, "named_verdicts": 36,
        "parser_cases": 15, "transport_cases": 8, "local_closure_cases": 13,
        "offline_opener_calls": 5, "official_package_files": 54, "official_python_files": 23,
        "external_network": 0, "package_imports": 0, "setup_build_install": 0, "model_operations": 0}


def must(value, code):
    if not value:
        raise AssertionError(code)


def run(output, archive, deadline, record):
    output = Path(output)
    output.mkdir(exist_ok=False)
    cases, wheels_used = [], []
    def case(name, action, expected=None):
        started, value, error = time.monotonic_ns(), None, None
        try:
            value = action()
        except BaseException as exc:
            error = {"type": type(exc).__name__, "message": str(exc)}
        passed = error is None if expected is None else (
            error is not None and error["type"] == expected[0] and
            (expected[1] is None or error["message"] == expected[1]))
        row = {"case": name, "expected": "accept" if expected is None else "reject",
               "expected_error": expected, "observed_error": error, "passed": passed,
               "elapsed_ns": time.monotonic_ns() - started, "returned": value}
        cases.append(row)
        record(row)
        must(passed, "qualification_case_failed:" + name)
    def reject(name, action, code):
        case(name, action, ("ValueError", code))
    entries = simple_entries()
    def parse(value):
        a, p, i = ow.jieba_tar_members(value, deadline)
        return {"entries": len(a), "package": len(p), "pkg_info": ident(i)}
    case("tar_regular_literal", lambda: parse(tar_bytes(entries)))
    for name in (ROOT + "/../escape", "/absolute", "other-0.42.1/jieba/x.py", ROOT + "/jieba\\x.py"):
        reject("tar_name_" + str(len(cases)), lambda n=name: parse(tar_bytes(
            entries[:1] + [(n, b"x", b"0", "", None)])), "jieba_tar_safe_member_name")
    reject("tar_duplicate", lambda: parse(tar_bytes(entries + [entries[-1]])),
           "jieba_tar_unique_nonconflicting_path")
    for kind, name in ((b"2", "symlink"), (b"1", "hardlink")):
        reject("tar_" + name, lambda k=kind: parse(tar_bytes(entries + [
            (ROOT + "/jieba/link", b"", k, "jieba/x.py", None)])), "jieba_tar_no_extensions_or_links")
    for kind, name in ((b"3", "device"), (b"x", "pax")):
        reject("tar_" + name, lambda k=kind: parse(tar_bytes(entries + [
            (ROOT + "/jieba/special", b"", k, "", None)])), "jieba_tar_regular_or_directory")
    malformed = bytearray(tar_bytes(entries))
    malformed[0] ^= 1
    reject("tar_checksum", lambda: parse(bytes(malformed)), "jieba_tar_checksum")
    reject("tar_file_cap", lambda: parse(tar_bytes(entries[:1] + [
        (ROOT + "/jieba/x.py", b"", b"0", "", (12 << 20) + 1)])), "jieba_tar_file_bound")
    reject("tar_missing_terminator", lambda: parse(tar_bytes(entries)[:-1024]),
           "jieba_tar_complete_source_layout")
    padding = bytearray(tar_bytes(entries))
    padding[512 + len(entries[0][1])] = 1
    reject("tar_nonzero_padding", lambda: parse(bytes(padding)), "jieba_tar_body_extent_and_padding")
    reject("tar_parent_file", lambda: parse(tar_bytes(entries[:1] + [
        (ROOT + "/jieba", b"x", b"0", "", None), entries[-1]])),
        "jieba_tar_unique_nonconflicting_path")
    must(len(cases) == PLAN["parser_cases"], "parser_case_count")
    raw = Path(archive).read_bytes()
    must(ident(raw) == {"bytes": ow.JIEBA_SOURCE["size"], "sha256": ow.JIEBA_SOURCE["sha256"]},
         "fixed_official_archive_input")
    dist = SimpleNamespace(metadata={"Name": "jieba"}, version="0.42.1")
    def make(raw=raw, size=None, limit=deadline):
        result = official(output / ("http_" + str(len(wheels_used))), raw, limit, record, size)
        wheels_used.append(result)
        return result
    good = make()
    def actual_source():
        result = good.record(dist)
        must(len(result["rows"]) == 54 and result["receipt"]["official_wheel_claimed"] is False and
             result["receipt"]["full_sha_verified"] and good.wire_bytes == len(raw),
             "actual_official_archive_complete_source_only")
        return result["receipt"]
    case("actual_fixed_official_sdist", actual_source)
    wrong = SimpleNamespace(metadata={"Name": "jieba"}, version="0.42.2")
    reject("source_version", lambda: make().record(wrong), "jieba_fixed_source_version")
    reject("source_deadline", lambda: make(limit=time.monotonic() - 1).record(dist),
           "official_admission_deadline_or_request_cap")
    def request_cap():
        value = make()
        value.requests = [{} for _ in range(256)]
        return value.record(dist)
    reject("source_request_cap", request_cap, "official_admission_deadline_or_request_cap")
    def wire_cap():
        value = make()
        value.wire_bytes = ow.TOTAL_CAP - 1
        return value.record(dist)
    reject("source_wire_cap", wire_cap, "official_total_wire_cap")
    reject("source_length", lambda: make(size=len(raw) - 1).record(dist), "jieba_http_exact_source_length")
    changed = raw[:-1] + bytes([raw[-1] ^ 1])
    reject("source_sha256", lambda: make(raw=changed).record(dist), "jieba_complete_archive_sha256")
    reject("source_extra_body", lambda: make(raw=raw + b"x", size=len(raw)).record(dist), "official_extra_body")
    must(len(cases) == 23, "transport_case_count")
    base = output / "installed_fixture"
    package = good.cache[("jieba", "0.42.1")]["rows"]
    fixture(base, raw, package)
    files_before = {n: ident((base / n).read_bytes()) for n in package}
    old_path = sys.path[:]
    sys.path.insert(0, str(base))
    try:
        installed = Dist(base)
        def closed():
            value = closure(good, deadline)
            value.distribution(installed, fetch=False)
            result = value.close()
            item = result["official_distributions"]["jieba"]
            must(item["verified_code_files"] == 23 and item["verified_record_files"] == 54 and
                 len(item["local_build_metadata"]) == 3 and item["official_wheel_claimed"] is False,
                 "all_package_members_and_separate_local_metadata")
            return {"official_source_files": 54, "local_metadata_files": 3}
        case("complete_installed_source_and_close", closed)
        case("same_cached_source_after_network_close", closed)
        for name in ("jieba/_compat.py", "jieba/dict.txt"):
            path = base / name
            original = path.read_bytes()
            case("changed_" + name, lambda p=path, b=original: edit_then(p, b"!" + b[1:], closed),
                 ("ValueError", "official_distribution_member_bytes:" + str(path)))
        case("missing_data", lambda: missing_then(base / "jieba/dict.txt", closed),
             ("FileNotFoundError", None))
        reject("symlink_parent", lambda: link_then(base / "jieba/finalseg", closed),
               "jieba_source_member_regular_origin")
        for label, data in (("name", META.replace(b"Name: jieba", b"Name: other")),
                            ("version", META.replace(b"0.42.1", b"0.42.2")),
                            ("requirements", META + b"Requires-Dist: unexpected\n")):
            reject("local_metadata_" + label, lambda b=data: edit_then(base / DIST / "METADATA", b, closed),
                   "jieba_local_name_version_no_new_requirements")
        reject("non_pure_wheel", lambda: edit_then(base / DIST / "WHEEL",
               WHEEL.replace(b"true", b"false"), closed), "jieba_local_pure_python_layout")
        record_path = base / DIST / "RECORD"
        bad_record = record_path.read_bytes().replace(b"jieba/_compat.py,sha256=", b"jieba/_compat.py,sha256=x", 1)
        reject("local_record_disagrees", lambda: edit_then(record_path, bad_record, closed),
               "official_record_digest_extent")
        reject("new_source_after_network_close", lambda: closure(make(), deadline).distribution(installed, fetch=False),
               "new_unattested_distribution_after_network_close")
        def changed_metadata_at_close():
            value = closure(good, deadline)
            value.distribution(installed, fetch=False)
            return edit_then(base / DIST / "METADATA", META + b"\n", value.close)
        reject("metadata_changed_at_close", changed_metadata_at_close, "jieba_local_build_metadata_changed_at_close")
    finally:
        sys.path[:] = old_path
    must(files_before == {n: ident((base / n).read_bytes()) for n in package}, "fixture_source_restored")
    must(len(cases) == 36 and sum(r["expected"] == "accept" for r in cases) == 4 and
         sum(len(w.opener.calls) for w in wheels_used) == 5, "complete_fixed_plan")
    must(not any(n == "jieba" or n.startswith("jieba.") or n == "torch" or n.startswith("torch.")
                 for n in sys.modules), "no_jieba_or_torch_import")
    return {"passed": True, "plan": PLAN, "cases": cases, "fixture_source_restored": True,
            "observed_offline_opener_calls": 5, "official_package_identity": package,
            "qualification_scope": "fixed parser/transport/loaded-source guards; not complete cloud closure or model"}
