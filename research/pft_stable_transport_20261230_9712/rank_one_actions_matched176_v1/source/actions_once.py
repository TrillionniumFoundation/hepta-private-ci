"""New matched176 Actions run: unchanged V5 supply; one reviewed matched science outer."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import re
import resource
import signal
import stat
import subprocess
import sys
import time
import zipfile

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE))
import actions_owned_children as OWN

REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
REF = "refs/heads/research/pft-joint-transport-20261229-9712"
NAMESPACE = "pft971240-rankone-actions-matched176-v1"
LOCK_SHA = "49a7279c9cfd8158008eee9587c2f02f15302126257685ed25cc2e269fb19059"
LOCK_BYTES = 69357
SCIENCE_FREEZE_SHA = "30ce92db90b202415855f09d7a880a752b9e7ca6cd7af8998cccb986a88a6047"
LOG_CAP = 4 << 20
LOG_TOTAL = 4 << 20
SCIENCE_ARCHIVE_CAP = 52 << 20
PUBLIC_TOTAL = 64 << 20
RECEIPT_CAP = 512 << 10
TASK_DISK_CAP = 4 << 30
PIP_BOOT = ("import runpy,sys;w=sys.argv.pop(1);sys.path.insert(0,w);"
            "runpy.run_module('pip',run_name='__main__')")
RESULT = {"schema": "pft.rankone.actions-matched176.owner.v1", "completed": False,
          "scientific_completed": False, "scientific_gates_passed": False,
          "matched_scientific_gates_passed": False, "historical_gates_passed": False,
          "combined_gates_passed": False, "errors": [],
          "phases": [], "io": {}, "automatic_retry": False, "provider": "github_actions",
          "normal_hepta_compute_request": False, "old_cloud_request_replayed": False,
          "environment_package_model_imports_by_owner": 0, "source_unchanged": False,
          "terminal_unknown": False, "inventory_complete": False,
          "provisioning_outside_scientific_600_seconds": True,
          "setup_python_cpu_rss_download_attempts": None,
          "provider_cost_or_monetary_cost": None}
OUT = ROOT = ART = None
STAGE_DEADLINE = None
SCIENTIFIC_DEADLINE = None
START = time.monotonic()

def need(ok, code):
    if not ok:
        raise ValueError(code)

def tick(deadline):
    need(time.monotonic() < deadline, "DEADLINE")

def encoded(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=True, allow_nan=False,
                       separators=(",", ":")) + "\n").encode("ascii")

def parse(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            need(k not in out, "DUPLICATE_JSON")
            out[k] = v
        return out
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: need(False, "NONFINITE_JSON"))

def bump(key, n=1):
    RESULT["io"][key] = RESULT["io"].get(key, 0) + n

def failure(where, error):
    item = {"stage": where, "type": type(error).__name__}
    if isinstance(error, ValueError):
        item["code"] = str(error)[:128]
    if isinstance(error, OSError):
        item["errno"] = error.errno
    RESULT["errors"].append(item)

def write_new(path, raw, cap):
    need(len(raw) <= cap, "WRITE_CAP")
    bump("write_open_attempted")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    bump("write_open_returned")
    try:
        part = memoryview(raw)
        while part:
            bump("writes_attempted")
            n = os.write(fd, part)
            bump("writes_returned")
            bump("write_bytes_returned", n)
            need(n > 0, "SHORT_WRITE")
            part = part[n:]
        os.fsync(fd)
        bump("file_fsync_returned")
    finally:
        os.close(fd)
        bump("write_close_returned")
    d = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(d)
        bump("directory_fsync_returned")
    finally:
        os.close(d)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def read(path, cap, pin=None, keep=True, deadline=None):
    if deadline is not None:
        tick(deadline)
    bump("read_open_attempted")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    bump("read_open_returned")
    try:
        a = os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_size <= cap, "READ_TYPE_SIZE")
        digest, data, total = hashlib.sha256(), [], 0
        while True:
            if deadline is not None:
                tick(deadline)
            bump("reads_attempted")
            chunk = os.read(fd, min(65536, cap - total + 1))
            bump("reads_returned")
            bump("read_bytes_returned", len(chunk))
            if not chunk:
                break
            total += len(chunk)
            need(total <= cap, "READ_CAP")
            digest.update(chunk)
            if keep:
                data.append(chunk)
        b = os.fstat(fd)
        key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(key(a) == key(b) and total == a.st_size, "READ_CHANGED")
        seen = {"bytes": total, "sha256": digest.hexdigest()}
        if pin is not None:
            need(seen == pin, "READ_PIN")
        bump("reads_validated")
        return b"".join(data) if keep else None, seen
    finally:
        os.close(fd)
        bump("read_close_returned")


def read_os_release(entry, vendor):
    """Only the fixed OS-release regular file or its approved vendor link."""
    need(entry.is_absolute() and vendor.is_absolute() and
         entry == Path(os.path.normpath(entry)) and vendor == Path(os.path.normpath(vendor)),
         "OS_RELEASE_PATH")
    record = {"entry": str(entry), "vendor": str(vendor), "completed": False,
              "generic_read_nofollow_unchanged": True}
    RESULT["os_release_resolution"] = record

    def observe(path, field):
        bump("os_release_lstat_attempted")
        observed = os.lstat(path)
        bump("os_release_lstat_returned")
        key = [observed.st_dev, observed.st_ino, observed.st_mode, observed.st_size,
               observed.st_mtime_ns, observed.st_ctime_ns]
        record[field] = key
        return observed, key

    original, original_key = observe(entry, "entry_before")
    link = stat.S_ISLNK(original.st_mode)
    if link:
        bump("os_release_readlink_attempted")
        target = os.readlink(entry)
        bump("os_release_readlink_returned")
        record["link_before"] = target[:256]
        need(len(target) <= 256 and target in (os.path.relpath(vendor, entry.parent), str(vendor)),
             "OS_RELEASE_LINK_TARGET")
        bump("os_release_resolve_attempted")
        selected = entry.resolve(strict=True)
        bump("os_release_resolve_returned")
        need(selected == vendor, "OS_RELEASE_RESOLVED_TARGET")
    else:
        need(stat.S_ISREG(original.st_mode), "OS_RELEASE_ENTRY_TYPE")
        selected = entry
    record["resolved_path"] = str(selected)
    selected_stat, selected_key = observe(selected, "target_before")
    need(stat.S_ISREG(selected_stat.st_mode) and selected_stat.st_size <= 65536,
         "OS_RELEASE_TARGET_TYPE_SIZE")
    raw, pin = read(selected, 65536)
    _, after_key = observe(selected, "target_after")
    need(after_key == selected_key, "OS_RELEASE_TARGET_CHANGED")
    _, entry_after = observe(entry, "entry_after")
    need(entry_after == original_key, "OS_RELEASE_ENTRY_CHANGED")
    if link:
        bump("os_release_readlink_attempted")
        after_target = os.readlink(entry)
        bump("os_release_readlink_returned")
        record["link_after"] = after_target[:256]
        need(after_target == target, "OS_RELEASE_LINK_CHANGED")
        bump("os_release_resolve_attempted")
        after_selected = entry.resolve(strict=True)
        bump("os_release_resolve_returned")
        need(after_selected == selected, "OS_RELEASE_RESOLVED_CHANGED")
    record.update(completed=True, identity=pin)
    return raw, pin

def source_check(freeze, deadline):
    observed = {}
    for rel, pin in sorted(freeze["files"].items()):
        p = Path(rel)
        need(not p.is_absolute() and ".." not in p.parts and "\\" not in rel and
             str(p) == rel, "SOURCE_RELATIVE")
        _, observed[rel] = read(SOURCE / rel, 1 << 20, pin, False, deadline)
    return observed

def all_objects(lock):
    items = [{"id": "wheel:" + w["name"], "path": ROOT / "wheelhouse" / w["filename"],
              "bytes": w["bytes"], "sha256": w["sha256"]} for w in lock["wheels"]]
    p = lock["python_source"]
    items.append({"id": "python_source", "path": ROOT / "downloads" / p["filename"],
                  "bytes": p["bytes"], "sha256": p["sha256"]})
    items.extend({"id": "asset:" + x["name"], "path": ROOT / "assets" / x["name"],
                  "bytes": x["bytes"], "sha256": x["sha256"]} for x in lock["assets"])
    need(len(items) == 52 and sum(x["bytes"] for x in items) == 335617260, "52_OBJECTS")
    return items

def hash_objects(lock, deadline):
    result = []
    for x in all_objects(lock):
        _, pin = read(x["path"], x["bytes"], {"bytes": x["bytes"], "sha256": x["sha256"]},
                      False, deadline)
        result.append({"id": x["id"], **pin})
    return result

def environment(base, prefix):
    home = OUT / "home"
    tmp = OUT / "tmp"
    return {"PATH": str(base.parent) + ":/usr/bin:/bin", "HOME": str(home),
        "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "TZ": "UTC",
        "LD_LIBRARY_PATH": str(prefix / "lib"), "TMPDIR": str(tmp),
        "PIP_CONFIG_FILE": "/dev/null", "CONFIG_SITE": "/dev/null",
        "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1",
        "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1",
        "TOKENIZERS_PARALLELISM": "false",
        "HF_HOME": str(OUT / "home/huggingface")}

def constrain_child(cpu, address_space, file_cap):
    def apply():
        resource.setrlimit(resource.RLIMIT_CPU, cpu)
        resource.setrlimit(resource.RLIMIT_AS, (address_space, address_space))
        resource.setrlimit(resource.RLIMIT_FSIZE, (file_cap, file_cap))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        if os.nice(0) < 15:
            os.nice(15 - os.nice(0))
    return apply

def disk_usage():
    total, count, pending = 0, 0, [OUT]
    while pending:
        folder = pending.pop()
        with os.scandir(folder) as entries:
            for e in entries:
                count += 1
                need(count <= 150000, "DISK_ENTRY_CAP")
                st = e.stat(follow_symlinks=False)
                if stat.S_ISDIR(st.st_mode):
                    pending.append(Path(e.path))
                elif stat.S_ISREG(st.st_mode):
                    total += st.st_size
                elif stat.S_ISLNK(st.st_mode):
                    need(Path(e.path).resolve(strict=False).is_relative_to(OUT), "DISK_SYMLINK_SCOPE")
                else:
                    need(False, "DISK_FILE_TYPE")
                need(total <= TASK_DISK_CAP, "TASK_DISK_CAP")
    return {"logical_bytes": total, "entries": count, "hard_aggregate_quota": False}

def log_usage():
    total = 0
    for p in (ART / "logs").iterdir():
        st = os.lstat(p)
        need(stat.S_ISREG(st.st_mode) and st.st_size <= LOG_CAP, "PER_LOG_CAP")
        total += st.st_size
    need(total <= LOG_TOTAL, "ALL_LOG_CAP")
    return total

def phase(name, argv, env, deadline, cpu, address_space, file_cap,
          stdout_cap=LOG_CAP, stderr_cap=LOG_CAP):
    need(len(RESULT["phases"]) < 7 and not OWN.children(), "PHASE_OR_CHILD_COUNT")
    record = {"name": name, "argv": argv, "start_attempted": False, "handle_returned": False,
        "primary_terminal_received": False, "terminal_unknown": False, "wait4": [],
        "errors": [], "limits": {"cpu_seconds": list(cpu), "address_space_bytes": address_space,
        "per_file_bytes": file_cap, "one_affinity_cpu": True, "nice_at_least": 15},
        "stdout_cap": stdout_cap, "stderr_cap": stderr_cap, "automatic_retry": False}
    RESULT["phases"].append(record)
    outpath, errpath = ART / "logs" / (name + ".stdout"), ART / "logs" / (name + ".stderr")
    process = outstream = errstream = None
    begun = time.monotonic()
    try:
        tick(deadline)
        outstream, errstream = outpath.open("xb"), errpath.open("xb")
        record["start_attempted"] = True
        process = subprocess.Popen(argv, cwd=SOURCE, stdin=subprocess.DEVNULL,
            stdout=outstream, stderr=errstream, env=env, close_fds=True, start_new_session=True,
            preexec_fn=constrain_child(cpu, address_space, file_cap))
        record["handle_returned"] = True
        record["pid"] = process.pid
        poll, last_disk = 0, 0.0
        while True:
            tick(deadline)
            poll += 1
            need(poll <= 14000, "WAIT_POLL_CAP")
            waited = os.wait4(process.pid, os.WNOHANG)
            terminal = OWN.retain_wait(record, waited, "normal_poll")
            tick(deadline)
            need(outpath.stat().st_size <= stdout_cap and errpath.stat().st_size <= stderr_cap,
                 "PHASE_LOG_CAP")
            log_usage()
            now = time.monotonic()
            if now - last_disk >= 1.0:
                record["disk_last"] = disk_usage()
                last_disk = now
            tick(deadline)
            if terminal:
                process.returncode = record["primary_exit_code"]
                need(not OWN.children(), "UNEXPECTED_ADOPTED_CHILD_AFTER_PRIMARY")
                break
            time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
        need(record["primary_exit_code"] == 0, "CHILD_EXIT")
    except BaseException as error:
        record["errors"].append({"type": type(error).__name__,
            **({"code": str(error)[:128]} if isinstance(error, ValueError) else {})})
    finally:
        try:
            OWN.cleanup(record, process, 5.0)
        except BaseException as error:
            record.update(terminal_unknown=True, complete_owned_cost_available=False,
                          whole_owned_cpu_seconds=None)
            record.setdefault("cleanup_errors", []).append({"type": type(error).__name__})
        for stream in (outstream, errstream):
            if stream is not None:
                try:
                    stream.flush()
                    os.fsync(stream.fileno())
                    stream.close()
                except BaseException as error:
                    record["errors"].append({"stage": "log_close", "type": type(error).__name__})
        record["wall_seconds_through_cleanup"] = time.monotonic() - begun
        for key, path, cap in (("stdout", outpath, stdout_cap), ("stderr", errpath, stderr_cap)):
            if path.is_file() and not path.is_symlink():
                try:
                    _, record[key] = read(path, cap, keep=False)
                except BaseException as error:
                    record["errors"].append({"stage": key + "_identity", "type": type(error).__name__})
        record["completed"] = (not record["errors"] and not record.get("cleanup_errors") and
            record.get("primary_exit_code") == 0 and record.get("complete_owned_cost_available") is True and
            not record["terminal_unknown"])
        RESULT["terminal_unknown"] |= record["terminal_unknown"]
    need(record["completed"], "PHASE_FAILED_" + name)
    return record

def worker_result(name, record):
    raw, pin = read(ART / "logs" / (name + ".stdout"), 1 << 20, record["stdout"])
    need(record["stderr"]["bytes"] == 0, "WORKER_STDERR")
    doc = parse(raw)
    filename = {"A": "WORKER_ACQUIRE.json", "B": "WORKER_VERIFY.json",
                "installed": "INSTALLED_METADATA.json"}[name]
    file_raw, file_pin = read(ROOT / filename, 1 << 20, pin)
    need(raw == file_raw and doc["completed"] is True and not doc["errors"], "WORKER_FILE_STDOUT")
    record["worker_file_identity"] = file_pin
    record["worker_file_content_preserved_as_stdout"] = True
    return doc

def bootstrap_wheel():
    folder = ROOT / "source/Python-3.13.18/Lib/ensurepip/_bundled"
    files = sorted(folder.glob("pip-*.whl"))
    need(len(files) == 1 and not files[0].is_symlink(), "BUNDLED_PIP_ROSTER")
    raw, pin = read(files[0], 8 << 20)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        need(len(names) <= 10000 and len(set(names)) == len(names) and
             "pip/__main__.py" in names, "BUNDLED_PIP_STRUCTURE")
    RESULT["bootstrap_pip_before"] = {"basename": files[0].name, **pin}
    return files[0], pin

def list_native(native):
    items, pending, count, total = [], [("", native)], 0, 0
    if not native.exists():
        return items
    need(native.is_dir() and not native.is_symlink(), "NATIVE_DIRECTORY")
    while pending:
        rel, directory = pending.pop()
        with os.scandir(directory) as entries:
            for e in entries:
                count += 1
                need(count <= 128, "NATIVE_ENTRY_CAP")
                name = str(Path(rel) / e.name)
                need(not e.is_symlink(), "NATIVE_SYMLINK")
                if e.is_dir(follow_symlinks=False):
                    pending.append((name, Path(e.path)))
                else:
                    st = e.stat(follow_symlinks=False)
                    need(stat.S_ISREG(st.st_mode) and st.st_size <= 32 << 20, "NATIVE_FILE")
                    total += st.st_size
                    need(total <= (48 << 20) + 131072, "NATIVE_TOTAL")
                    items.append(("native/" + name, Path(e.path), st.st_size))
    return sorted(items)

class CapFile:
    def __init__(self, stream, cap):
        self.stream, self.cap = stream, cap
        self.bytes_returned = 0
    def write(self, data):
        need(self.stream.tell() + len(data) <= self.cap, "ARCHIVE_CAP")
        n = self.stream.write(data)
        self.bytes_returned += n
        bump("archive_write_bytes_returned", n)
        return n
    def tell(self):
        return self.stream.tell()
    def seek(self, *args):
        return self.stream.seek(*args)
    def flush(self):
        return self.stream.flush()

def archive_science(native, source_pins, deadline):
    target, part = ART / "NATIVE_RESULTS_ARCHIVE.zip", ART / "NATIVE_RESULTS_ARCHIVE.zip.part"
    need(not target.exists(), "ARCHIVE_TARGET_EXISTS")
    items = list_native(native)
    for rel in sorted(source_pins):
        if rel.startswith("science/"):
            p = SOURCE / rel
            items.append(("source/" + rel.removeprefix("science/"), p, source_pins[rel]["bytes"]))
    for name in ("science.stdout", "science.stderr"):
        p = ART / "logs" / name
        if p.is_file() and not p.is_symlink():
            items.append(("provider/" + name, p, p.stat().st_size))
    manifest_path = ART / "INPUT_PATHS.json"
    if manifest_path.is_file():
        items.append(("provider/INPUT_PATHS.json", manifest_path, manifest_path.stat().st_size))
    need(len(items) <= 64 and len({x[0] for x in items}) == len(items), "ARCHIVE_ROSTER")
    record = {"schema": "pft.rankone.actions-archive-manifest.v1", "completed": False,
              "members": [], "models_or_arrays_decoded": 0, "source_of_bytes": "this run only"}
    RESULT["archive"] = record
    fd = os.open(part, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w+b") as rawout:
        sink = CapFile(rawout, SCIENCE_ARCHIVE_CAP)
        with zipfile.ZipFile(sink, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as z:
            for rel, path, expected_size in items:
                tick(deadline)
                srcfd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
                digest, count = hashlib.sha256(), 0
                try:
                    before = os.fstat(srcfd)
                    need(stat.S_ISREG(before.st_mode) and before.st_size == expected_size,
                         "ARCHIVE_SOURCE_SIZE")
                    info = zipfile.ZipInfo(rel, (1980, 1, 1, 0, 0, 0))
                    info.compress_type, info.external_attr = zipfile.ZIP_STORED, 0o100600 << 16
                    with z.open(info, "w") as member:
                        while True:
                            tick(deadline)
                            block = os.read(srcfd, 65536)
                            bump("archive_read_bytes_returned", len(block))
                            if not block:
                                break
                            count += len(block)
                            need(count <= expected_size, "ARCHIVE_SOURCE_GROWTH")
                            digest.update(block)
                            member.write(block)
                    after = os.fstat(srcfd)
                    key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
                    need(key(before) == key(after) and count == expected_size, "ARCHIVE_SOURCE_CHANGED")
                finally:
                    os.close(srcfd)
                record["members"].append({"path": rel, "bytes": count, "sha256": digest.hexdigest()})
            record["completed"] = True
            content = encoded(record)
            need(len(content) <= 65536, "ARCHIVE_MANIFEST_CAP")
            z.writestr("ARCHIVE_MANIFEST.json", content)
        rawout.flush()
        os.fsync(rawout.fileno())
        record["zip_write_bytes_returned"] = sink.bytes_returned
    tick(deadline)
    _, pin = read(part, SCIENCE_ARCHIVE_CAP, keep=False, deadline=deadline)
    os.link(part, target, follow_symlinks=False)
    os.unlink(part)
    directory = os.open(ART, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    record["archive_identity"] = pin
    record["promoted_fsynced"] = True

def scientific(base_env, venv_python, lock, freeze, source_before):
    global SCIENTIFIC_DEADLINE
    begun = time.monotonic()
    end = begun + 600.0
    SCIENTIFIC_DEADLINE = end
    RESULT["scientific_envelope"] = {"wall_cap_seconds": 600, "started_monotonic": begun,
        "environment_provisioning_included": False, "preparation_cap_seconds": 30,
        "scientific_outer_alarm_seconds": 550, "outer_observation_cap_seconds": 550,
        "cleanup_cap_seconds": 5, "archive_cap_seconds": 10}
    native = OUT / "native"
    science_error = None
    try:
        prep_deadline = begun + 30
        RESULT["science_sources_before"] = source_check(freeze, prep_deadline)
        need(RESULT["science_sources_before"] == source_before, "PRE_SCIENCE_SOURCE_CHANGED")
        for asset in lock["assets"]:
            read(ROOT / "assets" / asset["name"], asset["bytes"],
                 {"bytes": asset["bytes"], "sha256": asset["sha256"]}, False, prep_deadline)
        manifest = {"schema": "pft.cell.matched-robust-rankone176.input-paths.v1",
                    "paths": {a["name"]: str(ROOT / "assets" / a["name"]) for a in lock["assets"]}}
        mp = write_new(ART / "INPUT_PATHS.json", encoded(manifest), 65536)
        RESULT["scientific_input_manifest"] = mp
        tick(prep_deadline)
        record = phase("science", [str(venv_python), "-I", "-B",
            str(SOURCE / "science/matched_native_outer.py"), "--inputs", str(ART / "INPUT_PATHS.json"),
            "--inputs-sha256", mp["sha256"], "--freeze-sha256", SCIENCE_FREEZE_SHA,
            "--out", str(native)], base_env, min(time.monotonic() + 550, end - 20),
            (500, 510), 8 << 30, 32 << 20, 131072, 1048576)
        raw, pin = read(ART / "logs/science.stdout", 131072, record["stdout"], deadline=end - 10)
        file_raw, _ = read(native / "OUTER_RECEIPT.json", 131072, pin, deadline=end - 10)
        need(raw == file_raw, "MATCHED_OUTER_STDOUT_FILE")
        outer = parse(raw)
        need(outer["completed"] is True and outer["scientific_completed"] is True and
             outer["status"] == "accepted_scientific_terminal" and
             outer["complete_child_cost_available"] is True and
             outer["inventory_complete"] is True and not outer["terminal_unknown"] and
             not outer["errors"] and not outer["cleanup_errors"], "MATCHED_OUTER_COMPLETION")
        RESULT["scientific_outer_receipt_identity"] = pin
        RESULT["scientific_completed"] = True
        RESULT["matched_scientific_gates_passed"] = outer["matched_scientific_gates_passed"]
        RESULT["historical_gates_passed"] = outer["historical_gates_passed"]
        RESULT["combined_gates_passed"] = outer["combined_gates_passed"]
        RESULT["scientific_gates_passed"] = outer["combined_gates_passed"]
        RESULT["scientific_gates_passed_alias_scope"] = "combined matched and preserved historical gates"
        RESULT["scientific_outcome"] = outer["child_reported"]["status"]
        need(RESULT["scientific_outcome"] in ("completed_all_gates_passed",
             "completed_matched_pass_historical_drift", "completed_with_failed_matched_gates"),
             "MATCHED_OUTCOME_SCHEMA")
    except BaseException as error:
        science_error = error
        failure("scientific_envelope", error)
    finally:
        try:
            archive_science(native, source_before, min(end - 5, time.monotonic() + 10))
        except BaseException as error:
            failure("scientific_archive", error)
        RESULT["scientific_envelope"]["wall_seconds_through_archive"] = time.monotonic() - begun
        if time.monotonic() >= end:
            failure("scientific_600_seconds", ValueError("SCIENTIFIC_TOTAL_DEADLINE"))
        if science_error is not None:
            RESULT["scientific_completed"] = False

def artifact_inventory():
    records, total = {}, 0
    for directory, dirs, files in os.walk(ART, followlinks=False):
        for name in dirs:
            need(not (Path(directory) / name).is_symlink(), "ARTIFACT_DIRECTORY_LINK")
        for name in files:
            p = Path(directory) / name
            need(not p.is_symlink(), "ARTIFACT_LINK")
            _, pin = read(p, PUBLIC_TOTAL, keep=False)
            rel = p.relative_to(ART).as_posix()
            total += pin["bytes"]
            need(len(records) < 40 and total <= PUBLIC_TOTAL, "PUBLIC_ARTIFACT_CAP")
            records[rel] = pin
    return records, total

def main():
    global OUT, ROOT, ART
    parser = argparse.ArgumentParser()
    parser.add_argument("--admission", required=True)
    parser.add_argument("--admission-sha256", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    freeze = source_before = None
    os.umask(0o077)
    out_candidate = Path(args.out)
    try:
        need(sys.platform == "linux" and platform.python_version() == "3.13.18" and
             platform.python_implementation() == "CPython" and platform.machine() == "x86_64" and
             sys.byteorder == "little" and sys.flags.isolated == 1 and sys.flags.no_site == 1 and
             sys.dont_write_bytecode, "ACTIONS_RUNTIME_FLAGS")
        need(os.environ.get("GITHUB_REPOSITORY") == REPOSITORY and os.environ.get("GITHUB_REF") == REF and
             os.environ.get("GITHUB_EVENT_NAME") == "push" and os.environ.get("GITHUB_RUN_ATTEMPT") == "1",
             "ACTIONS_CONTEXT")
        run_id, head = os.environ.get("GITHUB_RUN_ID", ""), os.environ.get("GITHUB_SHA", "")
        need(re.fullmatch("[0-9]{1,20}", run_id) and re.fullmatch("[0-9a-f]{40}", head), "ACTIONS_IDS")
        RESULT["actions_context"] = {"repository": REPOSITORY, "ref": REF, "event": "push",
                                      "run_id": run_id, "run_attempt": 1, "head_sha": head}
        need(out_candidate.is_absolute() and out_candidate.name == NAMESPACE + "-" + run_id and
             out_candidate.parent.resolve() == Path(os.environ["RUNNER_TEMP"]).resolve() and
             not out_candidate.exists() and not out_candidate.is_symlink(), "CREATE_ONLY_OUTPUT")
        out_candidate.mkdir(mode=0o700, parents=False, exist_ok=False)
        OUT = out_candidate
        ART = OUT / "artifacts"
        ART.mkdir(mode=0o700)
        (ART / "logs").mkdir(mode=0o700)
        for name in ("home", "tmp", "environment"):
            (OUT / name).mkdir(mode=0o700)
        ROOT = OUT / "environment/pft971240-rankone-exact-env-v1"
        ROOT.mkdir(mode=0o700)
        available = os.statvfs(OUT).f_bavail * os.statvfs(OUT).f_frsize
        need(available >= 6 << 30, "MINIMUM_FREE_DISK")
        RESULT["disk_before"] = {"available_bytes": available, "minimum_bytes": 6 << 30,
                                "space_reserved": False}
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        if os.nice(0) < 15:
            os.nice(15 - os.nice(0))
        resource.setrlimit(resource.RLIMIT_CPU, (1200, 1260))
        resource.setrlimit(resource.RLIMIT_AS, (8 << 30, 8 << 30))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 30, 1 << 30))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
        RESULT["owner_limits"] = {"cpu_seconds": [1200, 1260], "AS_bytes": 8 << 30,
            "FSIZE_bytes": 1 << 30, "affinity": sorted(os.sched_getaffinity(0)), "nice": os.nice(0),
            "AS_is_not_RSS": True, "one_affinity_cpu_is_not_a_cgroup_quota": True}
        RESULT["ownership"] = OWN.enable()
        os_raw, os_pin = read_os_release(Path("/etc/os-release"), Path("/usr/lib/os-release"))
        os_fields = {}
        for line in os_raw.decode("utf-8").splitlines():
            k, sep, v = line.partition("=")
            if sep and k in ("ID", "VERSION_ID"):
                os_fields[k] = v.strip().strip('"')
        need(os_fields == {"ID": "ubuntu", "VERSION_ID": "24.04"} and
             os.environ.get("RUNNER_OS") == "Linux" and os.environ.get("RUNNER_ARCH") == "X64",
             "UBUNTU_24_04_X64")
        image = {k: os.environ.get(k) for k in ("ImageOS", "ImageVersion")}
        need(all(v is None or (type(v) is str and len(v) <= 128 and v.isascii())
                 for v in image.values()), "IMAGE_METADATA")
        RESULT["runner_image"] = {**os_fields, **image, "os_release_identity": os_pin,
                                  "image_binary_not_pinned": True}
        ar, ap = read(Path(args.admission), 65536)
        need(ap["sha256"] == args.admission_sha256, "ADMISSION_PIN")
        admission = parse(ar)
        need(admission["schema"] == "pft.rankone.actions-matched176.admission.v1" and
             admission["root_admitted"] is True and admission["namespace"] == NAMESPACE and
             admission["repository"] == REPOSITORY and admission["ref"] == REF and
             admission["source_freeze_sha256"] == args.freeze_sha256 and
             admission["science_source_files"] == 20 and admission["model_forward_cap"] == 176 and
             admission["positive_positions"] == 2272 and
             admission["science_freeze_sha256"] == SCIENCE_FREEZE_SHA and
             admission["artifact_cap_bytes"] == PUBLIC_TOTAL, "ROOT_ADMISSION")
        event_raw, ep = read(Path(os.environ["GITHUB_EVENT_PATH"]), 1 << 20)
        event = parse(event_raw)
        need(event["before"] == admission["expected_before"] and event["after"] == head and
             event["ref"] == REF and event["deleted"] is False, "FRESH_PUSH_BINDING")
        RESULT.update(admission_identity=ap, push_event_identity=ep)
        fr, fp = read(SOURCE / "SOURCE_FREEZE_ACTIONS_V1.json", 65536)
        need(fp["sha256"] == args.freeze_sha256, "ACTIONS_FREEZE_PIN")
        freeze = parse(fr)
        need(freeze["schema"] == "pft.rankone.actions-matched176.source-freeze.v1" and
             len(freeze["files"]) == 28, "ACTIONS_FREEZE_SCHEMA")
        source_before = source_check(freeze, time.monotonic() + 30)
        RESULT["source_before"] = source_before
        raw, _ = read(SOURCE / "ENVIRONMENT_SUPPLY_LOCK_V1.json", 262144,
                      {"bytes": LOCK_BYTES, "sha256": LOCK_SHA})
        lock = parse(raw)
        base, prefix = Path(sys.executable).resolve(), Path(sys.base_prefix).resolve()
        need(base.is_file() and prefix.is_dir() and (prefix / "lib").is_dir(), "SETUP_PYTHON_PATH")
        RESULT["setup_runtime"] = {"executable": str(base), "base_prefix": str(prefix),
            "python": platform.python_version(), "compiler": platform.python_compiler(),
            "implementation": platform.python_implementation(),
            "setup_python_action": "bb5e5575e12eb054fcabfc659449102a2e4d0c9d",
            "manifest_commit": "955bee08215d4a64ebeed41119915bb55c1af231",
            "official_release_digest_not_independently_observed": True,
            "old_colab_binary_same_claim": False}
        _, RESULT["base_executable_before"] = read(base, 64 << 20, keep=False)
        env = environment(base, prefix)
        intent = {"schema": "pft.rankone.actions-matched176.intent.v1", "provider": "github_actions",
            "actions_context": RESULT["actions_context"], "admission_identity": ap,
            "source_freeze": fp, "source_before": source_before, "automatic_retry": False,
            "supply_count": 52, "supply_bytes": 335617260, "max_direct_processes": 7,
            "max_scientific_children_below_outer": 1, "scientific_total_seconds": 600,
            "setup_and_provisioning_separate": True, "created_before_first_owned_child": True}
        RESULT["intent_identity"] = write_new(ART / "INTENT.json", encoded(intent), 65536)
        argv = [str(base), "-I", "-B", "-S", str(SOURCE / "env_supply_worker.py"),
                "--task-root", str(ROOT), "--lock-sha", LOCK_SHA, "--lock-bytes", str(LOCK_BYTES)]
        astart = time.monotonic()
        a = phase("A", argv + ["--stage", "acquire", "--deadline", repr(astart + 585)],
                  env, astart + 600, (60, 90), 512 << 20, 200 << 20)
        aresult = worker_result("A", a)
        acquired = aresult["acquisition_manifest"]
        bstart = time.monotonic()
        b = phase("B", argv + ["--stage", "verify", "--deadline", repr(bstart + 50),
            "--acquired-bytes", str(acquired["bytes"]), "--acquired-sha", acquired["sha256"]],
            env, bstart + 60, (30, 45), 512 << 20, 1 << 30)
        bresult = worker_result("B", b)
        need(bresult["all_declared_inputs_unchanged"] is True and
             bresult["original_class_gate_passed"] is True and
             bresult["requirement_parser_controls_passed"] is True and
             bresult["tag_parser_controls_passed"] is True and
             bresult["metadata_roster_controls_passed"] is True and
             bresult["requirement_parser"]["version"] == "25.0" and
             bresult["large_file_content_executed"] is True, "B_GATE")
        install_start = time.monotonic()
        install_end = install_start + 180
        venv = ROOT / "venv"
        bootstrap, bootstrap_pin = bootstrap_wheel()
        phase("venv", [str(base), "-I", "-B", "-m", "venv", "--copies", "--without-pip", str(venv)],
              env, install_end - 10, (120, 150), 2 << 30, 1 << 30)
        vp = venv / "bin/python"
        pip = [str(vp), "-I", "-B", "-c", PIP_BOOT, str(bootstrap), "--isolated",
               "--disable-pip-version-check"]
        phase("install", pip + ["install", "--no-cache-dir", "--prefix", str(venv),
            "--no-index", "--find-links", str(ROOT / "wheelhouse"), "--require-hashes",
            "--no-deps", "--only-binary=:all:", "--no-compile", "-r", str(SOURCE / "REQUIREMENTS_LOCK_V1.txt")],
            env, install_end - 10, (120, 150), 2 << 30, 1 << 30)
        phase("pip_check", pip + ["check"], env, install_end - 10, (120, 150), 2 << 30, 1 << 30)
        m = phase("installed", [str(vp), "-I", "-B", "-S", str(SOURCE / "actions_metadata.py"),
            "--env-root", str(ROOT), "--base-python", str(base), "--base-prefix", str(prefix),
            "--bootstrap-pip", str(bootstrap), "--out", str(ROOT / "INSTALLED_METADATA.json"),
            "--lock-sha", LOCK_SHA, "--lock-bytes", str(LOCK_BYTES)],
            env, install_end - 10, (120, 150), 2 << 30, 1 << 30)
        mr = worker_result("installed", m)
        need(mr["original_five_versions"] == lock["original_software_lock"]["packages"], "METADATA_FIVE")
        read(bootstrap, 8 << 20, bootstrap_pin, False, install_end)
        RESULT["supply_after_install"] = hash_objects(lock, install_end)
        RESULT["installation_wall_seconds"] = time.monotonic() - install_start
        tick(install_end)
        RESULT["environment_metadata_passed"] = True
        scientific(env, vp, lock, freeze, source_before)
    except BaseException as error:
        failure("actions_run", error)
    finally:
        if OUT is not None:
            try:
                need(not OWN.children(), "FINAL_OWNED_CHILDREN")
            except BaseException as error:
                failure("final_owned_children", error)
                RESULT["terminal_unknown"] = True
            if freeze is not None and source_before is not None:
                try:
                    final_deadline = min(time.monotonic() + 30, SCIENTIFIC_DEADLINE - 2) if SCIENTIFIC_DEADLINE else time.monotonic() + 30
                    RESULT["source_after"] = source_check(freeze, final_deadline)
                    need(RESULT["source_after"] == source_before, "FINAL_SOURCE_CHANGED")
                    read(SOURCE / "SOURCE_FREEZE_ACTIONS_V1.json", 65536, fp, False, final_deadline)
                    read(Path(args.admission), 65536, ap, False, final_deadline)
                    read(base, 64 << 20, RESULT["base_executable_before"], False, final_deadline)
                    RESULT["source_unchanged"] = True
                except BaseException as error:
                    failure("source_after", error)
            try:
                RESULT["artifact_inventory"], RESULT["artifact_total_before_final_receipt"] = artifact_inventory()
                need(RESULT["artifact_total_before_final_receipt"] + RECEIPT_CAP <= PUBLIC_TOTAL,
                     "ARTIFACT_FINAL_RESERVATION")
                RESULT["inventory_complete"] = True
            except BaseException as error:
                failure("artifact_inventory", error)
            RESULT["retention_scope"] = (
                "All listed artifacts are uploaded by the following always() step, subject to its actual terminal. "
                "Verified supply objects and installed environment stay on the disposable runner; their full hashes "
                "and original URLs are retained, not duplicate large blobs. Failed .part download bytes receive a "
                "separate bounded environment-partials artifact. Unavailable artifact upload is retention incomplete.")
        if SCIENTIFIC_DEADLINE is not None and time.monotonic() >= SCIENTIFIC_DEADLINE:
            failure("final_scientific_deadline", ValueError("SCIENTIFIC_600_SECOND_FINALIZATION"))
        RESULT["completed"] = (not RESULT["errors"] and RESULT["scientific_completed"] and
            RESULT["source_unchanged"] and RESULT["inventory_complete"] and not RESULT["terminal_unknown"] and
            RESULT.get("archive", {}).get("promoted_fsynced") is True)
        RESULT["status"] = (RESULT["scientific_outcome"] if RESULT["completed"]
            else "terminal_unknown" if RESULT["terminal_unknown"] else "failed")
        usage = resource.getrusage(resource.RUSAGE_SELF)
        RESULT["owner_cost_before_final_receipt"] = {"wall_seconds": time.monotonic() - START,
            "cpu_user_seconds": usage.ru_utime, "cpu_system_seconds": usage.ru_stime,
            "peak_rss_kib": usage.ru_maxrss, "includes_setup_python_action": False}
        RESULT["receipt_cutoff"] = "Before final encode/write/fsync/stdout; Actions step duration is wider."
        raw = encoded(RESULT)
        try:
            need(ART is not None, "NO_ARTIFACT_DIRECTORY")
            write_new(ART / "RUN_RECEIPT.json", raw, RECEIPT_CAP)
            if SCIENTIFIC_DEADLINE is not None and time.monotonic() >= SCIENTIFIC_DEADLINE:
                raise ValueError("RECEIPT_PUBLISHED_AFTER_SCIENTIFIC_DEADLINE")
        except BaseException as error:
            failure("final_receipt", error)
            RESULT["completed"] = False
            RESULT["status"] = "failed_receipt_publication"
            raw = encoded(RESULT)
            if ART is not None:
                try:
                    write_new(ART / "FINALIZATION_FAILURE.json", encoded({"completed": False,
                        "status": RESULT["status"], "errors": RESULT["errors"],
                        "prior_RUN_RECEIPT_is_not_terminal_acceptance": True}), 65536)
                except BaseException:
                    RESULT["failure_note_persistence_unknown"] = True
                    raw = encoded(RESULT)
        need(len(raw) <= RECEIPT_CAP, "FINAL_STDOUT_CAP")
        sys.stdout.write("PFT_RANKONE_MATCHED176_ACTIONS_RUN_RECEIPT_BEGIN\n")
        sys.stdout.write(raw.decode("ascii"))
        sys.stdout.write("PFT_RANKONE_MATCHED176_ACTIONS_RUN_RECEIPT_END\n")
        sys.stdout.flush()
    return 0 if RESULT["completed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
