"""SOURCE ONLY: original 28 cases plus 8 bounded read/EOF/close cases."""
import argparse
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

PLAN = {"cases": 36, "checks": 62, "pure_cases": 24, "integration_cases": 3,
        "io_cases": 8, "io_checks": 24, "mock_read_calls": 4364,
        "real_mmap_cases": 1, "owned_mmap_calls": 2, "owned_mmap_bytes": 2101248,
        "model_calls": 0, "network_calls": 0, "capability_changes": 0}

def need(ok, why):
    if not ok:
        raise ValueError(why)

def identity(path):
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "ordinary_pinned_file")
    raw = path.read_bytes()
    after = path.lstat()
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(stamp(before) == stamp(after), "stable_pinned_file")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def gate(freeze):
    need(freeze["schema"] == "hepta.shared-anonymous.qualification-freeze.v1", "freeze_schema")
    need(list(sys.version_info[:3]) == freeze["python"]["version"], "python_version")
    need(str(Path(sys.executable).resolve()) == freeze["python"]["executable"], "python_path")
    need(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode and
         not sys.flags.optimize, "isolated_no_site_no_bytecode")
    cache = Path(sys.pycache_prefix or "/ABSENT_CACHE_NOT_DECLARED")
    need(cache.is_dir() and not any(cache.iterdir()), "new_empty_cache")
    need(set(freeze["sources"]) == {"shared_anonymous", "loaded_closure", "check_shared_anonymous"},
         "exact_qualification_sources")
    need(str(Path(sys.executable).resolve()) in freeze["files"], "executable_pinned")
    for name in freeze["sources"].values():
        need(name in freeze["files"], "source_pinned")
    observed = {name: identity(name) for name in freeze["files"]}
    need(observed == freeze["files"], "source_runtime_identity")
    return observed

def write(out, name, value, binary=False):
    raw = value if binary else (json.dumps(value, sort_keys=True, allow_nan=False,
                                           separators=(",", ":")) + "\n").encode()
    need(len(raw) <= 8 << 20, "qualification_output_item_bound")
    need(sum(p.stat().st_size for p in out.iterdir() if p.is_file()) + len(raw) <= 32 << 20,
         "qualification_total_output_bound")
    with (out / name).open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())

def pure_cases(module):
    row = module.parse("205600000-205800000 rw-s 00000000 00:01 9 /dev/zero (deleted)")
    ref = {"row": module.parse("10000000-10001000 rw-s 00000000 00:01 123 /dev/zero (deleted)"),
           "page_size": 4096, "constructor":
           "mmap(-1,PAGE,MAP_SHARED|MAP_ANONYMOUS,PROT_READ|PROT_WRITE)", "link": module.SENTINEL}
    observed = {"first_link": module.SENTINEL, "second_link": module.SENTINEL,
                "link_lstat_mode": stat.S_IFLNK | 0o600, "later_row": dict(row)}
    cases = [
        ("accept_two_mib", None, None, None),
        ("accept_one_page", ("row", "end"), row["start"] + 4096, None),
        ("wrong_path", ("row", "pathname"), "/tmp/lib.so (deleted)", "shared_anon_exact_pseudo_name"),
        ("executable", ("row", "permissions"), "rwxs", "shared_anon_shared_readwrite_nonexecute"),
        ("private", ("row", "permissions"), "rw-p", "shared_anon_shared_readwrite_nonexecute"),
        ("read_only", ("row", "permissions"), "r--s", "shared_anon_shared_readwrite_nonexecute"),
        ("offset", ("row", "offset"), 4096, "shared_anon_zero_offset"),
        ("other_backing_device", ("row", "dev"), [0, 72], "shared_anon_same_internal_device_distinct_live_inode"),
        ("zero_inode", ("row", "inode"), 0, "shared_anon_backing_inode"),
        ("unaligned_start", ("row", "start"), row["start"] + 1, "shared_anon_page_extent"),
        ("unaligned_end", ("row", "end"), row["end"] - 1, "shared_anon_page_extent"),
        ("extent_cap", ("row", "end"), row["end"] + (16 << 20), "shared_anon_page_extent"),
        ("race_device", ("observed", "later_row", "dev"), [0, 2], "shared_anon_range_metadata_stable"),
        ("race_inode", ("observed", "later_row", "inode"), 10, "shared_anon_range_metadata_stable"),
        ("race_execute", ("observed", "later_row", "permissions"), "rwx s".replace(" ", ""), "shared_anon_range_metadata_stable"),
        ("first_link", ("observed", "first_link"), "/tmp/f (deleted)", "shared_anon_live_exact_map_files_links"),
        ("second_link", ("observed", "second_link"), "/tmp/f (deleted)", "shared_anon_live_exact_map_files_links"),
        ("not_symlink", ("observed", "link_lstat_mode"), stat.S_IFREG | 0o600, "shared_anon_map_files_is_link"),
        ("reference_path", ("reference", "row", "pathname"), "/memfd:dev/zero (deleted)", "shared_anon_exact_pseudo_name"),
        ("reference_extent", ("reference", "row", "end"), 0x10002000, "shared_anon_controlled_reference_extent"),
        ("reference_device", ("reference", "row", "dev"), [1, 1], "shared_anon_pseudo_device"),
        ("reference_link", ("reference", "link"), "/dev/zero", "shared_anon_controlled_reference_link"),
        ("non_ascii_number", ("parse",), "1٠00-2000 rw-s 00000000 00:01 9 /dev/zero (deleted)", "shared_anon_maps_grammar"),
        ("overflow_inode", ("parse",), "1000-2000 rw-s 00000000 00:01 18446744073709551616 /dev/zero (deleted)", "shared_anon_numeric_bounds"),
    ]
    results = []
    for name, path, value, expected in cases:
        bundle = json.loads(json.dumps({"row": row, "reference": ref, "observed": observed}))
        caught = None
        try:
            if path == ("parse",):
                module.parse(value)
            else:
                if path is not None:
                    item = bundle
                    for key in path[:-1]:
                        item = item[key]
                    item[path[-1]] = value
                if name == "accept_one_page":
                    bundle["observed"]["later_row"] = dict(bundle["row"])
                module.validate(bundle["row"], bundle["reference"], bundle["observed"])
        except Exception as error:
            caught = str(error) if type(error) is ValueError else type(error).__name__ + ":" + str(error)
        results.append({"case": name, "expected_rule": expected, "observed_rule": caught,
                        "checks": {"exact_outcome": caught == expected}})
    return results

def integration_cases(module, path):
    tree = ast.parse(Path(path).read_text())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "LoadedClosure")
    method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "_observe_shared_anonymous")
    definition = ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[]))
    results = []
    for fail_validation, fail_log in ((False, False), (True, True), (False, True)):
        class FakeReference:
            def __init__(self, deadline):
                self.record, self.raw, self.closed = {"fixture": True}, b"fixture\n", False
            def __enter__(self):
                return self
            def __exit__(self, *args):
                self.closed = True
        def fake_observe(*args):
            if fail_validation:
                raise ValueError("sentinel_primary")
            return [{"fixture": True}], b"fixture\n"
        class Owner:
            def __init__(self):
                self.shared_anonymous_observations, self.diagnostic_errors = [], []
                self.deadline, self.writes = time.monotonic() + 10, []
            def _write_diagnostic(self, name, raw):
                self.writes.append(name)
                if fail_log and name.endswith(".shared_anonymous.json"):
                    raise OSError("sentinel_log_failure")
        scope = {"Reference": FakeReference, "observe_many": fake_observe, "require": module.need,
                 "json": json}
        exec(compile(definition, path, "exec"), scope)
        owner, caught = Owner(), None
        try:
            scope["_observe_shared_anonymous"](owner, "fixture", [{}])
        except Exception as error:
            caught = (type(error).__name__, str(error))
        expected = ("ValueError", "sentinel_primary") if fail_validation else (
                   ("OSError", "sentinel_log_failure") if fail_log else None)
        record = owner.shared_anonymous_observations[0]
        results.append({"case": "integration_" + str(int(fail_validation)) + str(int(fail_log)),
            "checks": {"first_exception_preserved": caught == expected,
                       "cleanup_and_log_latch": record["probe_closed"] is True and
                       len(owner.diagnostic_errors) == int(fail_log)}})
    return results

def io_cases(module):
    """Run the production reader against explicit same-fd byte streams, then restore globals."""
    original_os, original_clock = module.os, module.check_time
    line = b"1000-2000 rw-s 00000000 00:01 9 /dev/zero (deleted)\n"
    fixtures = [
        ("short_reads_to_eof", None, 5),
        ("exact_raw_cap_eof", None, 129),
        ("raw_cap_exceeded", ("ValueError", "shared_anon_complete_maps_bound"), 129),
        ("empty_eof", ("ValueError", "shared_anon_complete_maps_line"), 1),
        ("read_count_exceeded", ("ValueError", "shared_anon_maps_read_count"), 4096),
        ("read_and_close_fail", ("OSError", "read_sentinel"), 1),
        ("close_fails_after_eof", ("OSError", "close_sentinel"), 2),
        ("deadline_after_read", ("ValueError", "shared_anon_deadline"), 1),
    ]
    records = []
    for name, expected, expected_reads in fixtures:
        if name == "exact_raw_cap_eof":
            head = b"1000-2000 rw-s 00000000 00:01 9 /"
            payload = head + b"x" * (module.MAX_RAW - len(head) - 1) + b"\n"
        elif name == "raw_cap_exceeded":
            payload = b"x" * (module.MAX_RAW + 1)
        elif name == "read_count_exceeded":
            payload = b"x" * (module.MAX_READS + 1)
        else:
            payload = b"" if name == "empty_eof" else line
        class FakeOS:
            O_RDONLY, O_CLOEXEC = original_os.O_RDONLY, original_os.O_CLOEXEC
            def __init__(self):
                self.opens, self.reads, self.closes = [], [], []
                self.offset, self.clock_calls = 0, 0
            def open(self, path, flags):
                self.opens.append((path, flags))
                return 88
            def read(self, fd, count):
                self.reads.append((fd, count))
                if name == "read_and_close_fail":
                    raise OSError("read_sentinel")
                spans = (5, 2, 11, len(payload))
                span = spans[min(len(self.reads) - 1, 3)] if name == "short_reads_to_eof" else count
                if name == "read_count_exceeded":
                    span = 1
                end = min(len(payload), self.offset + min(span, count))
                chunk, self.offset = payload[self.offset:end], end
                return chunk
            def close(self, fd):
                self.closes.append(fd)
                if name in ("read_and_close_fail", "close_fails_after_eof"):
                    raise OSError("close_sentinel")
            def clock(self, deadline):
                self.clock_calls += 1
                if name == "deadline_after_read" and self.clock_calls == 3:
                    raise ValueError("shared_anon_deadline")
        fake, caught, notes, returned = FakeOS(), None, [], None
        try:
            module.os, module.check_time = fake, fake.clock
            returned = module.read_maps(1.0)
        except Exception as error:
            caught, notes = (type(error).__name__, str(error)), getattr(error, "__notes__", [])
        finally:
            module.os, module.check_time = original_os, original_clock
        expected_notes = (["shared_anon_maps_close_failed: OSError('close_sentinel')"]
                          if name == "read_and_close_fail" else [])
        checks = {
            "exact_outcome_and_bytes": caught == expected and
                (expected is not None or (returned[0] == payload and len(returned[1]) == 1)),
            "one_fd_exact_read_plan": fake.opens == [("/proc/self/maps", original_os.O_RDONLY | original_os.O_CLOEXEC)]
                and len(fake.reads) == expected_reads and
                all(fd == 88 and 0 < size <= 65536 for fd, size in fake.reads),
            "close_first_error_and_restore": fake.closes == [88] and notes == expected_notes
                and module.os is original_os and module.check_time is original_clock,
        }
        records.append({"case": name, "checks": checks, "observed_error": caught,
                        "notes": notes, "read_calls": len(fake.reads),
                        "returned_stream_bytes": fake.offset})
    return records

def live_case(module, out, deadline):
    sample, reference, data, primary = None, None, {}, None
    try:
        sample = module.mmap.mmap(-1, 2 << 20, flags=module.mmap.MAP_SHARED | module.mmap.MAP_ANONYMOUS,
                                  prot=module.mmap.PROT_READ | module.mmap.PROT_WRITE)
        cell = module.ctypes.c_ubyte.from_buffer(sample)
        address = module.ctypes.addressof(cell)
        del cell
        with module.Reference(deadline) as reference:
            raw, rows = module.read_maps(deadline)
            matches = [r for r in rows if r["start"] == address and r["end"] == address + (2 << 20)]
            need(len(matches) == 1, "qualification_owned_candidate_range")
            accepted, checked = module.observe_many(matches, reference.record, deadline)
            write(out, "live_reference.maps.raw", reference.raw, True)
            write(out, "live_candidate.maps.raw", raw, True)
            write(out, "live_checked.maps.raw", checked, True)
            data = {"reference": reference.record, "accepted": accepted}
            write(out, "LIVE_METADATA.json", data)
    except BaseException as error:
        primary = error
        raise
    finally:
        if sample is not None:
            try:
                sample.close()
            except BaseException as cleanup_error:
                if primary is None:
                    raise
                primary.add_note("qualification_sample_cleanup_failed: " + repr(cleanup_error))
    row, ref = data["accepted"][0], data["reference"]
    checks = {"constructor": ref["constructor"] ==
        "mmap(-1,PAGE,MAP_SHARED|MAP_ANONYMOUS,PROT_READ|PROT_WRITE)",
        "page_size": ref["page_size"] == 4096,
        "permissions": row["row"]["permissions"] == "rw-s",
        "same_device": row["row"]["dev"] == ref["row"]["dev"],
        "distinct_inode": row["row"]["inode"] > 0 and row["row"]["inode"] != ref["row"]["inode"],
        "two_links": row["live_observation"]["first_link"] ==
                     row["live_observation"]["second_link"] == module.SENTINEL,
        "classification": row["classification"] == "sampled_shared_anonymous_data",
        "owned_closed": sample.closed and reference.closed}
    return {"case": "real_shared_anonymous_pair", "checks": checks}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=False)
    started = time.monotonic()
    result = {"schema": "hepta.shared-anonymous.qualification-result.v1", "plan": PLAN,
              "passed": False, "cases": [], "first_failure": None}
    freeze = None
    try:
        freeze_identity = identity(args.freeze)
        freeze = json.loads(args.freeze.read_text())
        result["before"] = gate(freeze)
        source = freeze["sources"]["shared_anonymous"]
        spec = importlib.util.spec_from_file_location("fixed_shared_anonymous", source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        result["cases"].extend(pure_cases(module))
        result["cases"].extend(integration_cases(module, freeze["sources"]["loaded_closure"]))
        result["cases"].extend(io_cases(module))
        result["cases"].append(live_case(module, args.out, started + 45))
        need(len(result["cases"]) == 36 and sum(len(r["checks"]) for r in result["cases"]) == 62,
             "fixed_case_check_count")
        need(all(all(r["checks"].values()) for r in result["cases"]), "all_checks")
        need(not any(n.split(".")[0] in {"torch", "numpy", "transformers"} for n in sys.modules),
             "no_model_packages_imported")
        result["after"] = gate(freeze)
        need(identity(args.freeze) == freeze_identity, "freeze_unchanged")
        need(time.monotonic() < started + 45, "qualification_deadline")
        result["passed"] = True
    except BaseException as error:
        result["first_failure"] = {"type": type(error).__name__, "message": str(error),
                                   "traceback": traceback.format_exc()}
        if freeze is not None:
            try:
                result["after"] = gate(freeze)
            except BaseException as final_error:
                result["final_identity_error"] = {"type": type(final_error).__name__, "message": str(final_error)}
    result["elapsed_before_result_seconds"] = time.monotonic() - started
    write(args.out, "RESULT.json", result)
    inventory = {p.name: identity(p) for p in args.out.iterdir() if p.is_file()}
    write(args.out, "MANIFEST.json", {"files": inventory, "logical_bytes": sum(r["bytes"] for r in inventory.values())})
    print(json.dumps({"passed": result["passed"], "cases_observed": len(result["cases"]),
                      "checks_observed": sum(len(r["checks"]) for r in result["cases"])}, separators=(",", ":")))
    return 0 if result["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
