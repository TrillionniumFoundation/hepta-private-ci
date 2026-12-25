"""Read-only compiler-profile diagnosis; no Cargo, compiler or model invocation."""
import time
START = time.monotonic()
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
import sys
import types

ROOT = Path("/home/qian-qi/.cache/ndu-worker-compiler-profile-diagnostic-282018167c22-v1")
SOURCE = ROOT / "source_v1"
OUTPUT = ROOT / "diagnostic_run_v1"
ORIGINAL = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v7/source_v1")
WORK_END, FINAL_END = START + 30, START + 50
BOOT = {"read_calls": 0, "returned_bytes": 0, "cleanup_errors": []}
WRITES, FILES = [], {}
WRITE_RESERVED = 0
bio = None
STAMP_NAMES = ("dev", "ino", "mode", "uid", "gid", "nlink", "size", "mtime_ns", "ctime_ns")


def require(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def checkpoint(deadline=WORK_END):
    require(time.monotonic() < deadline, "diagnostic_deadline")


def stamp(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def boot_read(path, limit):
    checkpoint(FINAL_END)
    require(path.resolve(strict=True) == path, "bootstrap_canonical_path")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
            0 <= before.st_size <= limit, "bootstrap_regular_size")
    require(before.st_size + 1 <= 4194304 - BOOT["returned_bytes"] and
            BOOT["read_calls"] < 64, "bootstrap_read_budget")
    stream = os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb")
    primary = None
    try:
        require(stamp(os.fstat(stream.fileno())) == stamp(before), "bootstrap_opened_identity")
        BOOT["read_calls"] += 1
        data = stream.read(before.st_size + 1)
        BOOT["returned_bytes"] += len(data)
        require(len(data) == before.st_size and
                stamp(os.fstat(stream.fileno())) == stamp(before), "bootstrap_complete_identity")
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            stream.close()
        except BaseException as exc:
            BOOT["cleanup_errors"].append({"type": type(exc).__name__, "message": str(exc)})
            if primary is None:
                raise
    require(stamp(path.lstat()) == stamp(before), "bootstrap_final_identity")
    return data


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def save(name, raw, limit):
    global WRITE_RESERVED
    checkpoint(FINAL_END)
    require(name in ("ORIGINAL_PROFILE.json", "CURRENT_PROFILE_1.json", "CURRENT_PROFILE_2.json",
            "DIFFERENCES.json", "RESULT.json", "OUTPUT_MANIFEST.json"), "fixed_output_name")
    require(len(raw) <= limit and len(raw) <= 8388608 - WRITE_RESERVED, "diagnostic_write_reservation")
    WRITE_RESERVED += len(raw)
    row = {"name": name, "reserved_bytes": len(raw), "returned_write_bytes": 0,
           "readback_complete": False, "error": None}
    WRITES.append(row)
    try:
        with (OUTPUT / name).open("xb") as stream:
            row["returned_write_bytes"] = stream.write(raw)
            require(row["returned_write_bytes"] == len(raw), "complete_diagnostic_write")
        reread = (bio.raw_file(OUTPUT / name, FINAL_END, limit) if bio is not None
                  else boot_read(OUTPUT / name, limit))
        require(reread == raw, "whole_diagnostic_readback")
        row["readback_complete"] = True
        FILES[name] = pin(raw)
    except BaseException as exc:
        row["error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise


def load_exact(name, path, raw):
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module

def differences(before, after, state):
    rows = []
    def visit(a, b, path):
        state["node_visits"] += 1
        require(state["node_visits"] <= 65536, "structural_difference_node_cap")
        checkpoint()
        if type(a) is type(b) and a == b:
            return
        if type(a) is dict and type(b) is dict and set(a) == set(b):
            for key in sorted(a):
                visit(a[key], b[key], path + [key])
            return
        if type(a) is list and type(b) is list and len(a) == len(b):
            for i, (left, right) in enumerate(zip(a, b)):
                visit(left, right, path + [i])
            return
        state["difference_rows"] += 1
        require(state["difference_rows"] <= 8192, "structural_difference_row_cap")
        row = {"path": path, "before_type": type(a).__name__, "after_type": type(b).__name__,
               "before_json": encoded(a).decode().rstrip("\n"),
               "after_json": encoded(b).decode().rstrip("\n")}
        if len(path) >= 2 and path[-2] == "metadata" and type(path[-1]) is int and 0 <= path[-1] < 9:
            row["metadata_field"] = STAMP_NAMES[path[-1]]
        rows.append(row)
    visit(before, after, [])
    return rows


def without_metadata(profile):
    expected = {"schema", "toolchain", "target", "rows", "objects", "bytes", "scope", "snapshot_executes_compiler"}
    require(type(profile) is dict and set(profile) == expected, "original_profile_schema_keys")
    value = {k: v for k, v in profile.items() if k not in ("rows", "objects")}
    for section, keys in (("rows", {"resolved", "link_target", "metadata"}),
                          ("objects", {"pin", "metadata"})):
        require(type(profile[section]) is dict and len(profile[section]) <= 97, "fixed_profile_member_cap")
        value[section] = {}
        for path, row in profile[section].items():
            require(type(path) is str and type(row) is dict and set(row) == keys and
                    type(row["metadata"]) is list and len(row["metadata"]) == 9 and
                    all(type(v) is int for v in row["metadata"]), "profile_metadata_shape")
            value[section][path] = {k: v for k, v in row.items() if k != "metadata"}
    return value


def main():
    global bio
    require(ROOT.resolve(strict=True) == ROOT, "owned_diagnostic_root")
    OUTPUT.mkdir(mode=0o700)
    result = {"schema": "ndu.worker.compiler-profile-diagnostic.v1", "diagnostic_complete": False,
        "first_error": None, "cleanup_errors": [], "phase": "bootstrap", "historical_v7_gate_passed": False,
        "failed_snapshot_reconstructed": False, "compiler_invocations": 0, "Cargo_invocations": 0,
        "new_model_calls": 0, "identity_gate_changed": False, "current_profiles": [],
        "current_observations_are_after_failed_v7": True, "old_gate_still_requires_whole_profile_equal": True}
    binding = None
    source_before, source_after, original_pin_after = {}, {}, None
    try:
        require(len(sys.argv) == 2, "one_fixed_binding_sha_argument")
        binding_raw = boot_read(SOURCE / "SOURCE_BINDINGS.json", 65536)
        require(sha256(binding_raw).hexdigest() == sys.argv[1], "diagnostic_binding_sha")
        binding = json.loads(binding_raw)
        require(binding["schema"] == "ndu.worker.compiler-profile-diagnostic.binding.v1" and
                binding["root"] == str(ROOT) and binding["original_module_root"] == str(ORIGINAL) and
                set(binding["sources"]) == {str(SOURCE / "run_compiler_profile.py"),
                    *(str(ORIGINAL / name) for name in ("byte_inputs.py", "build_profile.py", "TOOL_PLAN.json"))},
                "fixed_diagnostic_binding")
        contents = {}
        for path, expected in binding["sources"].items():
            contents[path] = boot_read(Path(path), 1048576)
            source_before[path] = pin(contents[path])
            require(source_before[path] == expected, "exact_source_before:" + path)
        bio = load_exact("byte_inputs", ORIGINAL / "byte_inputs.py",
                         contents[str(ORIGINAL / "byte_inputs.py")])
        bio.READ_CAP -= BOOT["returned_bytes"]
        bio.READ_CALL_CAP -= BOOT["read_calls"]
        profile = load_exact("build_profile", ORIGINAL / "build_profile.py",
                             contents[str(ORIGINAL / "build_profile.py")])
        require(Path(sys.executable).resolve() == Path(binding["python"]["path"]) and
                bio.file_identity(binding["python"]["path"], WORK_END) == binding["python"]["pin"],
                "same_fixed_python")
        result["phase"] = "original_profile"
        old = binding["original_profile"]
        raw = bio.raw_file(old["path"], WORK_END, 1048576)
        require(pin(raw) == old["pin"], "fixed_original_profile")
        original = json.loads(raw)
        save("ORIGINAL_PROFILE.json", raw, 1048576)
        current = []
        for i in (1, 2):
            result["phase"] = "current_profile_" + str(i)
            began = time.monotonic()
            observed = profile.snapshot(WORK_END)
            elapsed = time.monotonic() - began
            save("CURRENT_PROFILE_" + str(i) + ".json", encoded(observed), 1048576)
            current.append(observed)
            result["current_profiles"].append({"number": i, "elapsed_seconds": elapsed,
                                               "returned": True, "profile_bytes": observed["bytes"]})
        result["phase"] = "structural_differences"
        state = {"node_visits": 0, "difference_rows": 0}
        pairs = (("old_to_current_1", original, current[0]),
                 ("old_to_current_2", original, current[1]),
                 ("current_1_to_current_2", current[0], current[1]))
        report = {"schema": "ndu.worker.compiler-profile-differences.v1", "pairs": {},
                  "integer_comparison": "Python exact integers; before_json/after_json preserve numeric tokens",
                  "omitting_metadata_is_diagnostic_only": True}
        for name, left, right in pairs:
            report["pairs"][name] = {"whole_profile_equal": left == right,
                "without_metadata_equal": without_metadata(left) == without_metadata(right),
                "differences": differences(left, right, state)}
        report["work"] = state
        save("DIFFERENCES.json", encoded(report), 4194304)
        result["comparison"] = {k: {n: v for n, v in row.items() if n != "differences"}
                                 for k, row in report["pairs"].items()}
        result["structural_work"] = state
        result["diagnostic_complete"] = True
        result["phase"] = "complete"
    except BaseException as exc:
        result["first_error"] = {"type": type(exc).__name__, "message": str(exc), "phase": result["phase"]}
    if binding is not None and bio is not None:
        try:
            for path, expected in binding["sources"].items():
                source_after[path] = bio.file_identity(path, FINAL_END, 1048576)
                require(source_after[path] == expected, "exact_source_after:" + path)
            require(bio.file_identity(binding["python"]["path"], FINAL_END) == binding["python"]["pin"],
                    "fixed_python_after")
            original_pin_after = bio.file_identity(binding["original_profile"]["path"], FINAL_END, 1048576)
            require(original_pin_after == binding["original_profile"]["pin"], "original_profile_after")
            require(pin(bio.raw_file(SOURCE / "SOURCE_BINDINGS.json", FINAL_END, 65536)) == pin(binding_raw),
                    "binding_after")
            require(not bio.CLEANUP and not BOOT["cleanup_errors"], "read_cleanup_complete")
        except BaseException as exc:
            error = {"type": type(exc).__name__, "message": str(exc), "phase": "final_identity"}
            result["cleanup_errors"].append(error)
            result["first_error"] = result["first_error"] or error
            result["diagnostic_complete"] = False
    result.update(source_before=source_before, source_after=source_after,
        source_before_after_equal=bool(source_before) and source_before == source_after,
        original_pin_after=original_pin_after, bootstrap_IO=dict(BOOT),
        original_reader_IO=None if bio is None else dict(bio.IO),
        original_reader_cleanup=[] if bio is None else list(bio.CLEANUP),
        writes_before_result=list(WRITES), artifacts_before_result=dict(FILES),
        elapsed_seconds=time.monotonic() - START)
    save("RESULT.json", encoded(result), 1048576)
    manifest = {"schema": "ndu.worker.compiler-profile-output.v1", "files": dict(FILES),
                "write_reserved_before_manifest": WRITE_RESERVED, "writer_records_before_manifest": list(WRITES)}
    save("OUTPUT_MANIFEST.json", encoded(manifest), 1048576)
    checkpoint(FINAL_END)
    print(json.dumps({"diagnostic_complete": result["diagnostic_complete"],
          "first_error": result["first_error"], "files": len(FILES),
          "compiler_invocations": 0, "elapsed_seconds": time.monotonic() - START},
          sort_keys=True, separators=(",", ":")), flush=True)
    return 0 if result["diagnostic_complete"] and result["first_error"] is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
