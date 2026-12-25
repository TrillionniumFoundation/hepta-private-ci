"""Six real owned-file permission cases; no live /proc scan, child, model or compiler."""
import time
START = time.monotonic()
import json
import os
from pathlib import Path
import stat
import sys
import types
from hashlib import sha256

ROOT = Path("/home/qian-qi/.cache/ndu-worker-proc-cwd-diagnostic-fixture-282018167c22-v1")
BASE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v2/source_v1")
SOURCE, OUTPUT = ROOT / "source_v1", ROOT / "fixture_run_v1"
DEPENDENCIES = {"byte_inputs.py":{"bytes":9470,"sha256":"4187b4a41cdc7a3aa3bb4e3adb813921cfe981b968fb23fdb6a474b174fd8e75"},"worker_inputs.py":{"bytes":9161,"sha256":"ea76965400c96f63131dab801127c69cc0b701d81c15a9e46797db84cb798077"},"worker_cache_reuse.py":{"bytes":9882,"sha256":"c3e23c75a788b84291074482c211b4480ffb998157d77e7e096f3a4342d1513e"}}
CANDIDATE = {"bytes":7265,"sha256":"f23807e821200dea6cdcd6ae7c8e1d1155d23e96947e49dfae334cac3a4e4ad3"}
PYTHON = {"bytes": 7477160, "sha256": "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"}
READ = {"calls": 0, "bytes": 0}
CASES = [{"id": "P%02d" % i, "status": "not_run"} for i in range(1, 7)]


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def stamp(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def pinned(path, pin, deadline):
    need(time.monotonic() < deadline and path.resolve(strict=True) == path, "source_path_time")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
         before.st_size == pin["bytes"], "source_regular_size")
    raw = bytearray()
    with path.open("rb") as stream:
        need(stamp(before) == stamp(os.fstat(stream.fileno())), "source_open")
        while True:
            need(time.monotonic() < deadline and READ["calls"] < 64, "source_read_deadline_calls")
            amount = min(1048576, pin["bytes"] + 1 - len(raw))
            need(amount > 0 and amount <= 20 * 1024 ** 2 - READ["bytes"], "source_read_reservation")
            READ["calls"] += 1
            block = stream.read(amount)
            READ["bytes"] += len(block)
            raw.extend(block)
            need(len(raw) <= pin["bytes"], "source_extent")
            if not block:
                break
        need(stamp(before) == stamp(os.fstat(stream.fileno())), "source_open_after")
    need(stamp(before) == stamp(path.lstat()) and sha256(raw).hexdigest() == pin["sha256"], "source_full_identity")
    return bytes(raw)


def load(name, path, raw):
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def state():
    return {"matches": [], "cwd_coverage_complete": True, "cwd_permission_denied": 0,
            "cwd_unknown": [], "readlink_attempts": 0, "readlink_returns": 0,
            "readlink_bytes": 0, "cwd_read": 0}


def rejected(callback, kind, message=None):
    try:
        callback()
    except kind as exc:
        need(message is None or str(exc) == message, "specified_failure")
        return {"type": type(exc).__name__, "errno": getattr(exc, "errno", None), "message": str(exc)}
    raise RuntimeError("expected_rejection_missing")


def inventory():
    rows, total = {}, 0
    for directory, dirs, files in os.walk(OUTPUT, followlinks=False):
        need(not any((Path(directory) / n).is_symlink() for n in dirs), "no_fixture_directory_link")
        for name in sorted(files):
            path = Path(directory) / name
            st = path.lstat()
            if stat.S_ISLNK(st.st_mode):
                data, kind = os.fsencode(os.readlink(path)), "symlink_not_followed"
            else:
                need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_size <= 32768, "fixture_file")
                data, kind = path.read_bytes(), "regular"
            need(stamp(st) == stamp(path.lstat()), "fixture_after_identity")
            rows[path.relative_to(OUTPUT).as_posix()] = {"bytes": len(data),
                "sha256": sha256(data).hexdigest(), "kind": kind}
            total += len(data)
            need(len(rows) <= 16 and total <= 65536, "fixture_inventory_cap")
    return rows, total


def main():
    OUTPUT.mkdir(mode=0o700)
    deadline, final = START + 20, START + 25
    result = {"schema": "ndu.worker.proc-cwd-owned-fixture.v1", "passed": False, "first_error": None,
              "cleanup_errors": [], "cases": CASES, "live_proc_scans": 0, "H_or_child_calls": 0,
              "historical_group_absence_proved": False, "real_file_permissions": True}
    sources, module, active = {}, None, None
    denied = OUTPUT / "denied"
    try:
        need(Path(sys.executable).resolve() == Path("/usr/bin/python3.14") and
             os.getuid() == os.geteuid() == 1000, "fixed_unprivileged_python")
        need(len(sys.argv) == 3 and sys.argv[1].isascii() and sys.argv[1].isdecimal() and
             0 < int(sys.argv[1]) <= 65536 and len(sys.argv[2]) == 64 and
             all(c in "0123456789abcdef" for c in sys.argv[2]), "fixed_runner_identity_arguments")
        need(Path(__file__).resolve(strict=True) == SOURCE / "run_proc_fixture.py", "fixed_runner_path")
        sources[SOURCE / "run_proc_fixture.py"] = {"bytes": int(sys.argv[1]), "sha256": sys.argv[2]}
        sources[Path("/usr/bin/python3.14")] = PYTHON
        sources.update({BASE / n: p for n, p in DEPENDENCIES.items()})
        sources[SOURCE / "worker_proc_observation.py"] = CANDIDATE
        raw = {p: pinned(p, pin, deadline) for p, pin in sources.items()}
        for name in ("byte_inputs", "worker_inputs", "worker_cache_reuse"):
            load(name, BASE / (name + ".py"), raw[BASE / (name + ".py")])
        module = load("worker_proc_observation", SOURCE / "worker_proc_observation.py",
                      raw[SOURCE / "worker_proc_observation.py"])
        denied.mkdir(mode=0o700)
        os.symlink(str(module.ROOTS[0]) + "/fixture", denied / "cwd")
        (denied / "cgroup").write_bytes(b"0::/unrelated.service\n")
        plain, unrelated = OUTPUT / "plain", OUTPUT / "unrelated.cgroup"
        plain.write_bytes(b"ordinary")
        unrelated.write_bytes(b"0::/unrelated.service\n")
        unit_files = []
        for i, unit in enumerate(module.UNITS):
            path = OUTPUT / ("unit%d.cgroup" % i)
            path.write_bytes(("0::/user.slice/" + unit + "\n").encode())
            unit_files.append(path)
        for i, case in enumerate(CASES):
            need(time.monotonic() < deadline, "fixture_work_deadline")
            active, case["status"] = case, "started"
            row = state()
            module.cgroup_scope(module.cgroup_bytes(unrelated, deadline), 9000 + i, row)
            if i in (0, 1, 4):
                os.chmod(denied, 0)
            primary = None
            try:
                if i == 0:
                    case["actual_error"] = rejected(lambda: os.readlink(denied / "cwd"), PermissionError)
                elif i == 1:
                    value = module.cwd_diagnostic(denied / "cwd", 9001, row, deadline)
                    need(value is None and row["cwd_coverage_complete"] is False and
                         row["readlink_attempts"] == 1 and row["readlink_returns"] == 0 and
                         row["readlink_bytes"] == 0 and row["cwd_permission_denied"] == 1 and
                         row["cwd_unknown"][0]["returned_bytes"] is None, "denied_is_recorded_unknown")
                elif i == 2:
                    value = module.cwd_diagnostic(denied / "cwd", 9002, row, deadline)
                    module.record_cwd_match(value, 9002, row)
                    case["actual_error"] = rejected(lambda: module.require(not row["matches"],
                        "no_observed_bound_unit_or_readable_same_uid_retained_root_match"), RuntimeError,
                        "no_observed_bound_unit_or_readable_same_uid_retained_root_match")
                elif i == 3:
                    case["unit_errors"] = [rejected(lambda path=p: module.cgroup_scope(
                        module.cgroup_bytes(path, deadline), 9003, row), RuntimeError,
                        "no_current_exact_bound_unit") for p in unit_files]
                    need(len(row["matches"]) == 2 and row["readlink_attempts"] == 0, "units_reject_before_cwd")
                elif i == 4:
                    case["actual_error"] = rejected(lambda: module.cgroup_bytes(denied / "cgroup", deadline), PermissionError)
                    need(row["cwd_coverage_complete"] and not row["cwd_unknown"], "cgroup_denial_not_diagnostic")
                else:
                    case["actual_error"] = rejected(lambda: module.cwd_diagnostic(plain, 9005, row, deadline), OSError)
                    need(case["actual_error"]["type"] != "PermissionError" and
                         row["cwd_coverage_complete"] and not row["cwd_unknown"], "other_readlink_errors_propagate")
            except BaseException as exc:
                primary = exc
                raise
            finally:
                if i in (0, 1, 4):
                    try:
                        os.chmod(denied, 0o700)
                    except BaseException as exc:
                        result["cleanup_errors"].append({"type": type(exc).__name__, "message": str(exc)})
                        if primary is None:
                            raise
            case.update(status="passed", observed=row)
            active = None
        need(not module.OBSERVATIONS and not module.bio.CLEANUP and
             module.IO["read_calls"] <= 64 and module.IO["read_bytes"] <= 16384, "finite_helper_IO_no_proc")
        result["passed"] = True
    except BaseException as exc:
        result["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        if active is not None:
            active["status"] = "incomplete"
    finally:
        for path, pin in sources.items():
            try:
                pinned(path, pin, final)
            except BaseException as exc:
                e = {"type": type(exc).__name__, "message": str(exc)}
                result["cleanup_errors"].append(e)
                result["first_error"] = result["first_error"] or e
                result["passed"] = False
        result["source_reads"] = READ
        result["helper_IO"] = None if module is None else dict(module.IO)
        result["passed_cases"] = sum(c["status"] == "passed" for c in CASES)
    if time.monotonic() >= final:
        result["passed"] = False
        result["first_error"] = result["first_error"] or {"type": "RuntimeError", "message": "final_deadline"}
    raw = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    need(len(raw) <= 32768, "result_bound")
    with (OUTPUT / "RESULT.json").open("xb") as stream:
        need(stream.write(raw) == len(raw), "result_complete_write")
        stream.flush()
        os.fsync(stream.fileno())
    need((OUTPUT / "RESULT.json").read_bytes() == raw, "result_full_readback")
    rows, _ = inventory()
    manifest = (json.dumps({"files": rows}, sort_keys=True, separators=(",", ":")) + "\n").encode()
    need(len(manifest) <= 8192, "manifest_bound")
    with (OUTPUT / "OUTPUT_MANIFEST.json").open("xb") as stream:
        need(stream.write(manifest) == len(manifest), "manifest_complete_write")
        stream.flush()
        os.fsync(stream.fileno())
    need((OUTPUT / "OUTPUT_MANIFEST.json").read_bytes() == manifest, "manifest_full_readback")
    final_rows, final_bytes = inventory()
    need(set(final_rows) == set(rows) | {"OUTPUT_MANIFEST.json"} and
         all(final_rows[k] == v for k, v in rows.items()), "final_complete_inventory")
    print(json.dumps({"passed": result["passed"], "cases": result["passed_cases"],
          "files": len(final_rows), "bytes": final_bytes,
          "result_bytes": len(raw), "result_sha256": sha256(raw).hexdigest()}), flush=True)
    need(time.monotonic() < final, "post_stdout_deadline")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
