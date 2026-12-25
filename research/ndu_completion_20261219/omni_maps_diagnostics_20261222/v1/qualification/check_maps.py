"""SOURCE ONLY: fixed synthetic maps/IO checks; no native or model operation."""
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
import types

PLAN = {"cases": 16, "checks": 64, "accept": 3, "reject": 13,
        "maps_observations": 16, "whole_observe_calls": 2,
        "real_proc_maps_reads": 0, "network_calls": 0, "model_calls": 0}
METHODS = ("_write_diagnostic", "_snapshot_modules", "_record_module_rejection",
           "_snapshot_maps", "_record_maps_rejection", "_observe_maps", "diagnostics", "observe")
IDS = ("empty", "deleted_first", "ordinary_duplicate", "declared_device",
       "deleted_later", "deleted_space", "unowned_file", "undeclared_device",
       "read_failure", "invalid_utf8", "raw_cap", "mapping_cap",
       "snapshot_io", "rejection_io", "total_budget", "existing_output")
RealPath = Path


def need(ok, message):
    if not ok:
        raise ValueError(message)


def identity(path):
    path = RealPath(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "ordinary_single_link")
    raw = path.read_bytes()
    after = path.lstat()
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
         "identity_stable")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def verify(bindings):
    files = {row["path"]: {k: row[k] for k in ("bytes", "sha256")}
             for row in bindings["sources"].values()}
    files.update(bindings["runtime"]["files"])
    observed = {path: identity(path) for path in files}
    need(observed == files, "all_bound_source_and_runtime_bytes")
    return observed


def definition(path, name):
    tree = ast.parse(RealPath(path).read_bytes(), filename=str(path))
    nodes = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name == name]
    need(len(nodes) == 1, "one_bound_definition:" + name)
    return nodes[0]


def isolated_methods(bindings):
    sources = bindings["sources"]
    node = definition(sources["candidate_loaded_closure"]["path"], "LoadedClosure")
    methods = {n.name: n for n in node.body if isinstance(n, ast.FunctionDef)}
    need(set(METHODS) <= methods.keys(), "all_changed_methods_present")
    namespace = {"hashlib": hashlib, "json": json, "os": os, "Path": RealPath,
                 "sys": types.SimpleNamespace(modules={}), "TORCH_VIRTUAL_MODULES": {},
                 "time": time}
    for role, name in (("official_wheels", "require"), ("torch_overlay", "write_new")):
        function = definition(sources[role]["path"], name)
        exec(compile(ast.fix_missing_locations(ast.Module(body=[function], type_ignores=[])),
                     sources[role]["path"], "exec"), namespace)
    cls = ast.ClassDef(name="MapsCaseClosure", bases=[], keywords=[],
                       body=[methods[n] for n in METHODS], decorator_list=[])
    exec(compile(ast.fix_missing_locations(ast.Module(body=[cls], type_ignores=[])),
                 sources["candidate_loaded_closure"]["path"], "exec"), namespace)
    return namespace["MapsCaseClosure"], namespace


def fixture(case):
    ordinary = b"1000-2000 r--p 00000000 08:01 1 /lib/example.so\n"
    deleted = b"2000-3000 r-xp 00001000 08:01 2 /tmp/gone.so (deleted)\n"
    if case == "empty":
        return b""
    if case in ("deleted_first", "rejection_io"):
        return deleted
    if case == "ordinary_duplicate":
        return (b"1000-2000 r--p 00000000 08:01 1 /lib/a file.so\n"
                b"2000-3000 r-xp 00001000 08:01 1 /lib/a file.so\n"
                b"3000-4000 rw-p 00000000 00:00 0 [heap]\nshort line\n")
    if case == "declared_device":
        return b"1000-2000 rw-s 00000000 00:01 3 /dev/nvidia0\n"
    if case == "deleted_later":
        return ordinary + deleted
    if case == "deleted_space":
        return b"1000-2000 rw-p 00000000 08:01 1 /tmp/a file (deleted)\n"
    if case == "undeclared_device":
        return b"1000-2000 rw-s 00000000 00:01 3 /dev/not_allowed\n"
    if case == "invalid_utf8":
        return b"1000-2000 r--p 00000000 08:01 1 /lib/\xff.so\n"
    if case == "raw_cap":
        return b"x" * ((8 << 20) + 1)
    if case == "mapping_cap":
        return b"".join(("1000-2000 r--p 00000000 08:01 1 /lib/f%d.so\n" % i).encode()
                        for i in range(1025))
    return ordinary


def run_case(case, output, cls, namespace):
    raw = fixture(case)
    output.mkdir(exist_ok=False)
    obj = object.__new__(cls)
    obj.output, obj.observation_bytes, obj.diagnostic_reserved_bytes = output, 0, 0
    for name in ("module_snapshots", "module_rejections", "maps_snapshots", "maps_rejections",
                 "diagnostic_errors", "observations"):
        setattr(obj, name, [])
    for name in ("known", "checked", "distributions", "virtual_modules", "official_source_members",
                 "provider_system", "provider_devices"):
        setattr(obj, name, {})
    obj.wheels = types.SimpleNamespace(wire_bytes=0, requests=[])
    calls, reads, events = [], [], []
    obj.emit = events.append
    def loaded(filename, fetch, context=None):
        calls.append(["file", filename, fetch])
        if case == "unowned_file":
            raise ValueError("fixture_unowned_file")
    def device(filename):
        calls.append(["device", filename])
        if case == "undeclared_device":
            raise ValueError("fixture_undeclared_device")
        return {"fixture_only": True}
    obj._loaded, obj._device = loaded, device
    original_write = namespace["write_new"]
    class Source(io.BytesIO):
        def read(self, size=-1):
            reads.append(size)
            return super().read(size)
    class Proc:
        def open(self, mode):
            need(mode == "rb", "only_fixed_proc_read_mode")
            if case == "read_failure":
                raise OSError("fixture_maps_read")
            return Source(raw)
    def paths(value):
        return Proc() if value == "/proc/self/maps" else RealPath(value)
    def writer(path, body):
        if case == "snapshot_io" and path.name.endswith(".maps.raw"):
            original_write(path, body[:7])
            raise OSError("fixture_snapshot_io")
        if case == "rejection_io" and path.name.endswith(".maps.rejection.json"):
            raise OSError("fixture_rejection_io")
        return original_write(path, body)
    if case == "total_budget":
        obj.observation_bytes = (32 << 20) - len(raw) + 1
    if case == "existing_output":
        original_write(output / "case.maps.raw", b"occupied")
    namespace["Path"], namespace["write_new"] = paths, writer
    error = None
    try:
        if case in ("empty", "deleted_first"):
            obj.observe("case", True)
        else:
            obj._observe_maps("case", True)
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        namespace["Path"], namespace["write_new"] = RealPath, original_write
    accepted = case in ("empty", "ordinary_duplicate", "declared_device")
    rules = {"deleted_first": ("ValueError", "no_deleted_loaded_native_file"),
             "deleted_later": ("ValueError", "no_deleted_loaded_native_file"),
             "deleted_space": ("ValueError", "no_deleted_loaded_native_file"),
             "unowned_file": ("ValueError", "fixture_unowned_file"),
             "undeclared_device": ("ValueError", "fixture_undeclared_device"),
             "read_failure": ("OSError", "fixture_maps_read"),
             "invalid_utf8": ("UnicodeDecodeError", None),
             "raw_cap": ("ValueError", "native_maps_raw_byte_bound"),
             "mapping_cap": ("ValueError", "native_mapping_count_bound"),
             "snapshot_io": ("OSError", "fixture_snapshot_io"),
             "rejection_io": ("ValueError", "no_deleted_loaded_native_file"),
             "total_budget": ("ValueError", "complete_loaded_observations_fit_artifact_contract"),
             "existing_output": ("FileExistsError", None)}
    outcome = error is None if accepted else (error is not None and error["type"] == rules[case][0]
              and (rules[case][1] is None or error["message"] == rules[case][1]))
    snap = obj.maps_snapshots[0] if len(obj.maps_snapshots) == 1 else {}
    no_full_file = case in ("read_failure", "raw_cap", "snapshot_io", "total_budget", "existing_output")
    target = output / "case.maps.raw"
    disk = target.read_bytes() if target.exists() else None
    expected_disk = b"occupied" if case == "existing_output" else raw[:7] if case == "snapshot_io" else (
                    None if case in ("read_failure", "raw_cap", "total_budget") else raw)
    snapshot = (disk == expected_disk and snap.get("persisted") is (not no_full_file) and
                snap.get("read_complete") is (case not in ("read_failure", "raw_cap")))
    wanted_identity = ({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
                       if case not in ("read_failure", "raw_cap") else None)
    snapshot = snapshot and snap.get("identity") == wanted_identity
    snapshot = snapshot and snap.get("observed_bytes") == (None if case == "read_failure" else len(raw))
    rejections = obj.maps_rejections
    details = not rejections if accepted else (len(rejections) == 1 and
        rejections[0]["failure_type"] == error["type"] and rejections[0]["failure_rule"] == error["message"]
        and rejections[0]["module_loop_completed"] is True)
    if not accepted and details:
        row = rejections[0]
        details = row["rejection_record_persisted"] is (case not in ("rejection_io", "total_budget"))
        if row["rejection_record_persisted"]:
            stored = (output / "case.maps.rejection.json").read_bytes()
            body = {k: v for k, v in row.items() if k not in
                    ("rejection_record_persisted", "rejection_record_identity")}
            details = details and json.loads(stored) == body and row["rejection_record_identity"] == {
                "bytes": len(stored), "sha256": hashlib.sha256(stored).hexdigest()}
        else:
            details = details and not (output / "case.maps.rejection.json").exists()
        if case in ("deleted_first", "deleted_later", "deleted_space", "rejection_io"):
            number = 2 if case == "deleted_later" else 1
            line = raw.decode().splitlines()[number - 1]
            details = details and row["stage"] == "maps_parse" and row["line_number"] == number
            details = details and row["line_text"] == line and row["parsed_fields"] == line.split(maxsplit=5)
            details = details and row["original_filename"] == line.split(maxsplit=5)[5] and row["resolved_path"] is None
    expected_calls = ([["file", "/lib/a file.so", True]] if case == "ordinary_duplicate" else
                      [["file", "/lib/example.so", True]] if case == "unowned_file" else
                      [["device", "/dev/nvidia0"]] if case == "declared_device" else
                      [["device", "/dev/not_allowed"]] if case == "undeclared_device" else [])
    effects = calls == expected_calls and reads == ([] if case == "read_failure" else [(8 << 20) + 1])
    effects = effects and obj.observations == (["case"] if case == "empty" else [])
    effects = effects and bool(obj.diagnostic_errors) == (case in ("rejection_io", "total_budget"))
    effects = effects and len(events) == (1 if case == "empty" else 0)
    if case == "ordinary_duplicate":
        effects = effects and len(calls) == 1
    return {"id": case, "expected_accept": accepted, "actual_error": error, "calls": calls,
            "snapshot": snap, "maps_rejections": rejections, "io_errors": obj.diagnostic_errors,
            "checks": {"outcome": bool(outcome), "raw_snapshot": bool(snapshot),
                       "first_error_details": bool(details), "routing_and_latch": bool(effects)}}


def main():
    need(len(sys.argv) == 4, "arguments_binding_sha_output")
    binding_path, expected_sha, output = RealPath(sys.argv[1]), sys.argv[2], RealPath(sys.argv[3])
    output.mkdir(exist_ok=False)
    result = {"schema": "hepta.omni.maps-diagnostic-qualification.v1", "passed": False,
              "plan": PLAN, "case_records": [], "scientific_execution": False}
    bindings = before = None
    started = time.monotonic()
    try:
        need(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode
             and sys.flags.optimize == 0, "isolated_nosite_no_optimization")
        need(identity(binding_path)["sha256"] == expected_sha, "binding_identity")
        bindings = json.loads(binding_path.read_text())
        need(str(output) == bindings["locations"]["output"], "fixed_owned_output")
        need(list(sys.version_info[:3]) == bindings["runtime"]["version"] and
             str(RealPath(sys.executable).resolve()) == bindings["runtime"]["executable"], "runtime_version")
        cache = RealPath(sys._xoptions["pycache_prefix"])
        need(str(cache) == bindings["locations"]["cache"], "fixed_fresh_cache")
        cache.mkdir(exist_ok=False)
        before = verify(bindings)
        cls, namespace = isolated_methods(bindings)
        for case in IDS:
            need(time.monotonic() - started < 100, "qualification_deadline")
            row = run_case(case, output / case, cls, namespace)
            result["case_records"].append(row)
            save(output / (case + ".json"), row)
        checks = [v for row in result["case_records"] for v in row["checks"].values()]
        need(len(result["case_records"]) == 16 and len(checks) == 64 and all(checks), "all_16_64")
        result.update(passed=True, actual_cases=16, actual_checks=64,
                      expected_accept=3, expected_reject=13)
    except BaseException as exc:
        result.update(passed=False, failure_type=type(exc).__name__, failure=str(exc),
                      traceback=traceback.format_exc())
    finally:
        try:
            need(bindings is not None and before is not None, "precheck_completed")
            result["identities_before"] = before
            result["identities_after"] = verify(bindings)
            need(result["identities_after"] == before and not any(cache.iterdir()), "final_identity_cache")
            need(time.monotonic() - started < 100, "qualification_completed_before_deadline")
        except BaseException:
            result["passed"] = False
            result["final_identity_error"] = traceback.format_exc()
        result["elapsed_seconds"] = time.monotonic() - started
        save(output / "RESULT.json", result)
        files = {p.relative_to(output).as_posix(): identity(p)
                 for p in sorted(output.rglob("*")) if p.is_file()}
        need(sum(x["bytes"] for x in files.values()) <= 16 << 20, "qualification_output_bound")
        save(output / "MANIFEST.json", {"files": files, "schema": result["schema"] + ".manifest"})
    print(json.dumps({"passed": result["passed"], "cases": len(result["case_records"]),
                      "checks": sum(len(r["checks"]) for r in result["case_records"])}, separators=(",", ":")))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
