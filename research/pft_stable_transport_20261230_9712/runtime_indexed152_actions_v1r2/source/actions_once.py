"""New Actions supply and two separately admitted indexed12 owner modes; no old science replay."""
import argparse
import ctypes
import errno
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
import traceback
import zipfile

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE))
import actions_owned_children as OWN

REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
REF = "refs/heads/research/pft-joint-transport-20261229-9712"
NAMESPACE = "pft971240-runtime-indexed152-actions-v1r2"
LOCK_SHA = "4eed8ab761f9b974b0bee2801a75a559b8d932912b73fc98b0f53d034dbebc3a"
LOCK_BYTES = 65707
INDEXED_FREEZE = {'bytes': 87967, 'sha256': 'ed57ee1b50c2bfaea7089ad6f76f80fb70fe34ffeab63a947f11bf08d3fa2a7f'}
LOG_CAP = 4 << 20
LOG_TOTAL = 4 << 20
SCIENCE_ARCHIVE_CAP = 153 << 20
PUBLIC_TOTAL = 160 << 20
RECEIPT_CAP = 512 << 10
TASK_DISK_CAP = 4 << 30
PIP_BOOT = ("import runpy,sys;w=sys.argv.pop(1);sys.path.insert(0,w);"
            "runpy.run_module('pip',run_name='__main__')")
RESULT = {"schema": "pft.runtime-indexed152.actions-owner.v1", "completed": False,
          "scientific_completed": False, "scientific_gates_passed": False,
          "interfaces_completed": False, "errors": [], "phases": [], "io": {},
          "automatic_retry": False, "provider": "github_actions", "terminal_unknown": False,
          "inventory_complete": False, "source_unchanged": False,
          "old_H_Colab_Kaggle_requests_replayed": False,
          "original_381_sources_modified": False,
          "setup_python_cpu_rss_download_attempts": None,
          "provider_cost_or_monetary_cost": None,
          "native_separate_wait4_CPU_RSS": None, "native_original_stdout_stderr": None}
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
    need(len(items) == 44 and sum(x["bytes"] for x in items) == 306218450, "44_OBJECTS")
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
    parent = os.getpid()
    def apply():
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0 or os.getppid() != parent:
            os._exit(125)
        resource.setrlimit(resource.RLIMIT_CPU, cpu)
        resource.setrlimit(resource.RLIMIT_AS, (address_space, address_space))
        resource.setrlimit(resource.RLIMIT_FSIZE, (file_cap, file_cap))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        if os.nice(0) < 15:
            os.nice(15 - os.nice(0))
    return apply

def disk_scan_error(error, stage):
    """Bounded file observation evidence; never serializes environment or locals."""
    frames = traceback.extract_tb(error.__traceback__)
    record = {"stage": stage, "type": type(error).__name__,
              "errno": getattr(error, "errno", None),
              "filename": None if getattr(error, "filename", None) is None else str(error.filename),
              "traceback": [{"file": f.filename, "line": f.lineno, "function": f.name}
                            for f in frames[-16:]],
              "traceback_complete": len(frames) <= 16}
    raw = encoded(record)
    if len(raw) > 8192:
        return {"stage": stage, "type": type(error).__name__,
                "errno": getattr(error, "errno", None),
                "diagnostic_complete": False, "diagnostic_bytes": len(raw),
                "diagnostic_sha256": hashlib.sha256(raw).hexdigest(),
                "failure": "FILE_DIAGNOSTIC_CAP"}
    record["diagnostic_complete"] = True
    return record

def disk_usage(deadline=None):
    # Sampling is not an atomic snapshot or a hard aggregate quota. Each accepted
    # result must be one complete traversal, never an old or partial byte total.
    counters = RESULT.setdefault("disk_scan_accounting", {
        "calls": 0, "attempts": 0, "complete_traversals": 0, "returned": 0,
        "entries_enumerated": 0, "stat_attempted": 0, "stat_returned": 0,
        "directory_open_attempted": 0, "directory_open_returned": 0,
        "recoverable_enoent": 0, "restarts": 0, "failed_calls": 0,
        "wall_seconds": 0.0, "cpu_seconds": 0.0, "races": [],
        "cost_included_in_owner_process_cost": True,
        "max_attempts_per_call": 4, "global_retained_race_cap": 32,
        "hard_aggregate_quota": False})
    counters["calls"] += 1
    call_number = counters["calls"]
    began_wall, began_cpu = time.monotonic(), time.process_time()
    returned = False
    try:
        for attempt in range(1, 5):
            if deadline is not None: tick(deadline)
            counters["attempts"] += 1
            total, count, pending = 0, 0, [(OUT, False)]
            retry_eligible, operation = False, "root_lstat"
            try:
                root_stat = os.lstat(OUT)
                need(stat.S_ISDIR(root_stat.st_mode), "DISK_ROOT_TYPE")
                while pending:
                    if deadline is not None: tick(deadline)
                    folder, enumerated_child = pending.pop()
                    retry_eligible = enumerated_child
                    operation = "enumerated_child_scandir" if enumerated_child else "root_scandir"
                    counters["directory_open_attempted"] += 1
                    iterator = os.scandir(folder)
                    counters["directory_open_returned"] += 1
                    retry_eligible = False
                    with iterator as entries:
                        for e in entries:
                            if deadline is not None: tick(deadline)
                            count += 1
                            counters["entries_enumerated"] += 1
                            need(count <= 150000, "DISK_ENTRY_CAP")
                            retry_eligible, operation = True, "enumerated_child_stat"
                            counters["stat_attempted"] += 1
                            st = e.stat(follow_symlinks=False)
                            counters["stat_returned"] += 1
                            retry_eligible = False
                            if stat.S_ISDIR(st.st_mode):
                                pending.append((Path(e.path), True))
                            elif stat.S_ISREG(st.st_mode):
                                total += st.st_size
                            elif stat.S_ISLNK(st.st_mode):
                                need(Path(e.path).resolve(strict=False).is_relative_to(OUT),
                                     "DISK_SYMLINK_SCOPE")
                            else:
                                need(False, "DISK_FILE_TYPE")
                            need(total <= TASK_DISK_CAP, "TASK_DISK_CAP")
                if deadline is not None: tick(deadline)
                counters["complete_traversals"] += 1
                counters["returned"] += 1
                returned = True
                return {"logical_bytes": total, "entries": count,
                        "hard_aggregate_quota": False, "complete_traversal": True,
                        "attempts_this_call": attempt,
                        "rescan_reasons_this_call": attempt - 1,
                        "call_number": call_number}
            except FileNotFoundError as error:
                # Only a child that this attempt already enumerated can race.
                # Missing root, permissions, EIO, etc. remain ordinary failures.
                if error.errno != errno.ENOENT or not retry_eligible:
                    raise
                root_after = os.lstat(OUT)
                need(stat.S_ISDIR(root_after.st_mode), "DISK_ROOT_TYPE")
                need(len(counters["races"]) < 32, "DISK_RACE_RETENTION_CAP")
                detail = disk_scan_error(error, operation)
                detail.update(call_number=call_number, attempt=attempt,
                              entries_before_failure=count, discarded_partial_bytes=total)
                counters["races"].append(detail)
                counters["recoverable_enoent"] += 1
                need(detail.get("diagnostic_complete") is True, "FILE_DIAGNOSTIC_CAP")
                need(attempt < 4, "DISK_SCAN_RESTART_EXHAUSTED")
                counters["restarts"] += 1
                # The next attempt starts from zero; no missing entry is ignored.
        raise ValueError("DISK_SCAN_RESTART_EXHAUSTED")
    finally:
        counters["wall_seconds"] += time.monotonic() - began_wall
        counters["cpu_seconds"] += time.process_time() - began_cpu
        if not returned: counters["failed_calls"] += 1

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
                record["disk_last"] = disk_usage(deadline)
                last_disk = now
            tick(deadline)
            if terminal:
                process.returncode = record["primary_exit_code"]
                need(not OWN.children(), "UNEXPECTED_ADOPTED_CHILD_AFTER_PRIMARY")
                break
            time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
        need(record["primary_exit_code"] == 0, "CHILD_EXIT")
    except BaseException as error:
        record["errors"].append({**disk_scan_error(error, "phase_observation"),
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

def indexed_root():
    root = SOURCE.parent.parent / "runtime_pythia_indexed12_provider_v1r1"
    need(root.is_dir() and not root.is_symlink() and root.resolve(strict=True) == root,
         "FIXED_INDEXED_SOURCE_ROOT")
    return root


def binding_and_source(deadline):
    binding_raw, _ = read(SOURCE / "INDEXED_SOURCE_BINDING_V1.json", 65536, deadline=deadline)
    binding = parse(binding_raw)
    need(binding["schema"] == "pft.indexed152-actions-source-binding.v1" and
         binding["source_freeze"] == INDEXED_FREEZE and binding["source_bound_files"] == 381,
         "INDEXED_BINDING")
    root = indexed_root()
    raw, fp = read(root / "SOURCE_FREEZE_V1.json", 1 << 20, INDEXED_FREEZE, deadline=deadline)
    freeze = parse(raw)
    need(len(freeze["files"]) == 381, "INDEXED_BOUND_FILE_COUNT")
    seen = {}
    for name, full_pin in sorted(freeze["files"].items()):
        relative = Path(name)
        need(not relative.is_absolute() and ".." not in relative.parts and
             str(relative) == name and "\\" not in name, "INDEXED_RELATIVE")
        expected = {k: full_pin[k] for k in ("bytes", "sha256")}
        _, seen[name] = read(root / relative, 1 << 20, expected, False, deadline)
    _, fixture = read(root / "FIXTURES_V1.json", 65536, binding["fixture_pin"], False, deadline)
    summary = {"freeze": fp, "bound_count": len(seen),
               "observed_identity_map_sha256": hashlib.sha256(encoded(seen)).hexdigest(),
               "fixture": fixture, "unchanged_from_original_381": False,
               "unchanged_from_admitted_v1r1_381": True,
               "provider_revision": "V1R1 fixed roster predicate"}
    return binding, summary


def indexed_environment(base, prefix):
    env = environment(base, prefix)
    # The frozen indexed owner rejects loader overrides. Official copied Python
    # must work with its own installed loader configuration, or this run refuses.
    env.pop("LD_LIBRARY_PATH", None)
    need(not any(k.startswith("HEPTA_HIA_") for k in env) and "LD_PRELOAD" not in env,
         "NO_NATIVE_SELECTOR_ENV")
    return env


def verify_previous_interfaces(run_id, binding):
    previous = OUT.parent / (NAMESPACE + "-" + run_id + "-interfaces")
    need(previous.is_dir() and previous.resolve(strict=True) == previous,
         "PREVIOUS_INTERFACE_OUTPUT")
    seal_raw, seal_pin = read(previous / "DELIVERY_SEAL.json", 65536)
    seal = parse(seal_raw)
    need(seal["schema"] == "pft.indexed152-actions.delivery.v1" and
         seal["mode"] == "interfaces" and seal["run_id"] == run_id and
         seal["artifact_ready"] is True and seal["owner_completed"] is True and
         not seal["errors"], "INTERFACES_DELIVERY_SEAL")
    receipt_raw, receipt_pin = read(previous / "artifacts/RUN_RECEIPT.json", RECEIPT_CAP)
    receipt = parse(receipt_raw)
    need(receipt["mode"] == "interfaces" and receipt["completed"] is True and
         receipt["interfaces_completed"] is True and receipt["source_unchanged"] is True and
         receipt["inventory_complete"] is True and receipt["terminal_unknown"] is False and
         receipt["actions_context"] == RESULT["actions_context"] and
         receipt["admission_identity"] == RESULT["admission_identity"] and
         receipt["source_before"] == RESULT["source_before"] and
         receipt["indexed_source_before"]["freeze"] == INDEXED_FREEZE and
         not receipt["errors"], "INTERFACES_PARENT_ACCEPTED")
    files = {row["path"]: row for row in seal["members"]}
    need(len(files) == len(seal["members"]) <= 64 and
         seal["receipt_identity"] == receipt_pin and "RUN_RECEIPT.json" in files and
         {k: files["RUN_RECEIPT.json"][k] for k in ("bytes", "sha256")} == receipt_pin,
         "INTERFACES_RECEIPT_SEALED")
    for row in seal["members"]:
        name = row["path"]
        rel = Path(name)
        need(not rel.is_absolute() and ".." not in rel.parts and str(rel) == name,
             "INTERFACES_SEAL_RELATIVE")
        read(previous / "artifacts" / rel, PUBLIC_TOTAL,
             {k: row[k] for k in ("bytes", "sha256")}, False)
    child_raw, child_pin = read(previous / "interfaces/INTERFACE_RESULT.json", 65536)
    child = parse(child_raw)
    need(child["status"] == "passed" and child["groups"] == 8 and
         child["API_entries"] == len(child["records"]) == 9 and
         all(x["pass"] is True for x in child["records"]) and
         sum("returned" in x for x in child["records"]) == 4 and
         sum("refused" in x for x in child["records"]) == 5 and
         all(child[k] == 0 for k in ("model_calls", "ELF_invocations", "VM_calls",
             "native_calls", "geometry_pack_calls", "old_qualification_replays")),
         "INTERFACES_NINE_COMPLETE_RECORDS")
    owner_raw, owner_pin = read(previous / "interfaces/OWNER_RESULT.json", 1 << 20)
    owner = parse(owner_raw)
    need(owner["status"] == "completed_interfaces" and owner["child_result"] == child_pin and
         owner["mode"] == "interfaces8" and not owner["terminal_unknown"] and
         owner["admission"]["source_freeze"] == INDEXED_FREEZE and
         owner["admission"]["run_id"] == NAMESPACE + "-" + run_id + "-interfaces" and
         owner["source_after"] == owner["source_before"] and
         owner["inventory_complete"] is True and not owner["errors"],
         "INTERFACES_REAL_OWNER")
    RESULT["prior_interfaces"] = {"receipt": receipt_pin, "delivery_seal": seal_pin,
        "interface_result": child_pin, "owner_result": owner_pin,
        "groups": 8, "API_entries": 9, "returns": 4, "refusals": 5,
        "upload_step_required_by_workflow": True,
        "permanent_remote_artifact_retention_not_independently_observed_here": True}


def provision_byte_assets(lock, binding, deadline):
    # The four official model assets are already acquired/verified by A/B.
    assets = {}
    for record in lock["assets"]:
        name = record["name"]
        expected = binding["downloaded_assets"][name]
        path = ROOT / "assets" / name
        read(path, expected["bytes"], expected, False, deadline)
        assets[name] = str(path)
    transferred = {}
    for name, expected in sorted(binding["checked_out_assets"].items()):
        raw, seen = read(SOURCE / "assets" / name, expected["bytes"], expected, deadline=deadline)
        dest = ROOT / "assets" / name
        written = write_new(dest, raw, expected["bytes"])
        need(written == seen, "OPAQUE_ASSET_COPY")
        read(dest, expected["bytes"], expected, False, deadline)
        transferred[name] = {"source": seen, "destination": written,
                             "scientific_decode_or_reconstruction": False}
        assets[name] = str(dest)
    need(len(assets) == 7 and sum(x["bytes"] for x in binding["downloaded_assets"].values()) == 30263494,
         "MODEL_INPUT_ROSTER")
    RESULT["checked_out_asset_transfers"] = transferred
    return assets


def run_indexed(mode, python, prefix, binding, assets, deadline):
    need(mode in ("interfaces8", "model152"), "OWNER_MODE")
    short = "interfaces" if mode == "interfaces8" else "model"
    output = OUT / short
    _, pp = read(python, 64 << 20, keep=False, deadline=deadline)
    need(python.resolve(strict=True) == python and not python.is_symlink(), "COPIED_PYTHON_REGULAR")
    root = indexed_root()
    admission = {"schema": "pft.indexed12-owner-admission.v1", "authorized": True,
        "mode": mode, "run_id": NAMESPACE + "-" + RESULT["actions_context"]["run_id"] + "-" + short,
        "source_root": str(root), "output_root": str(output),
        "source_freeze": INDEXED_FREEZE, "fixture_pin": binding["fixture_pin"],
        "worker_package_sha256": binding["worker_package_sha256"],
        "python": {"path": str(python), **pp}, "assets": assets,
        "input_roots": [str(ROOT / "assets"), str(root / "vendor/Hepta")],
        "hepta_root": str(root / "vendor/Hepta"),
        "tokenizer_sha256": binding["downloaded_assets"]["tokenizer.json"]["sha256"],
        "actions_root_admission": RESULT["admission_identity"],
        "separate_mode_authorization": True,
        "model_requires_prior_completed_interfaces": mode == "model152"}
    apath = ART / (short.upper() + "_ADMISSION.json")
    apin = write_new(apath, encoded(admission), 65536)
    RESULT[short + "_admission"] = apin
    boot = ("import runpy,sys;sys.path.insert(0,sys.argv[1]);"
            "sys.argv=[sys.argv[1]+'/owner_once.py',sys.argv[2]];"
            "runpy.run_path(sys.argv[0],run_name='__main__')")
    argv = [str(python), "-I", "-B"] + (["-S"] if mode == "interfaces8" else [])
    argv += ["-c", boot, str(root / "owning"), str(apath)]
    record = None
    try:
        record = phase(short, argv, indexed_environment(python, prefix), deadline,
                       (70, 75) if mode == "interfaces8" else (500, 510),
                       512 << 20 if mode == "interfaces8" else 8 << 30,
                       PUBLIC_TOTAL, 1 << 20, 1 << 20)
    finally:
        # Preserve nested UNKNOWN/failure even when our outer wait4 is terminal.
        p = output / "OWNER_RESULT.json"
        if p.is_file() and not p.is_symlink():
            try:
                raw, ident = read(p, 1 << 20)
                doc = parse(raw)
                RESULT[short + "_owner"] = {"identity": ident, "status": doc.get("status"),
                    "terminal_unknown": doc.get("terminal_unknown"),
                    "start_attempted": doc.get("start_attempted"),
                    "handle_returned": doc.get("handle_returned"),
                    "complete_owned_cost_available": doc.get("complete_owned_cost_available")}
                if doc.get("terminal_unknown") is not False:
                    RESULT["terminal_unknown"] = True
            except BaseException as error:
                failure(short + "_owner_receipt", error)
    need(record is not None and record["completed"], "INDEXED_OWNER_PHASE")
    raw, owner_pin = read(output / "OWNER_RESULT.json", 1 << 20, deadline=deadline)
    stdout, _ = read(ART / "logs" / (short + ".stdout"), 1 << 20, record["stdout"], deadline=deadline)
    need(raw == stdout, "INDEXED_OWNER_STDOUT_FILE")
    owner = parse(raw)
    acceptable = ("completed_interfaces",) if mode == "interfaces8" else (
                  "completed_scientific_pass", "completed_scientific_negative")
    need(owner["status"] in acceptable and owner["inventory_complete"] is True and
         owner["terminal_unknown"] is False and not owner["errors"] and
         not owner.get("cleanup_errors") and owner["complete_owned_cost_available"] is True and
         owner["source_after"] == owner["source_before"], "INDEXED_OWNER_ACCEPTANCE")
    name = "INTERFACE_RESULT.json" if mode == "interfaces8" else "COMBINATION_RESULT.json"
    child_raw, child_pin = read(output / name, 1 << 20, owner["child_result"], deadline=deadline)
    result = parse(child_raw)
    if mode == "interfaces8":
        need(result["status"] == "passed" and result["groups"] == 8 and
             result["API_entries"] == len(result["records"]) == 9 and
             all(x["pass"] is True for x in result["records"]) and
             sum("returned" in x for x in result["records"]) == 4 and
             sum("refused" in x for x in result["records"]) == 5,
             "INTERFACE_EIGHT_GROUPS")
        RESULT["interfaces_completed"] = True
    else:
        need(result["status"] in ("completed_passed", "completed_negative"), "MODEL_COMPLETE_STATUS")
        RESULT["scientific_completed"] = True
        RESULT["scientific_gates_passed"] = result["scientific_gates_passed"]
        RESULT["scientific_status"] = result["status"]
        RESULT["scientific_counts"] = result["counts"]
    RESULT[short + "_accepted"] = {"owner": owner_pin, "result": child_pin,
        "owner_status": owner["status"], "result_status": result["status"],
        "raw_records_archive_required": True,
        "nested_wait4_is_not_added_to_actions_phase_cost": True}


class CapFile:
    def __init__(self, stream, cap):
        self.stream, self.cap, self.bytes_returned = stream, cap, 0
    def write(self, data):
        need(self.stream.tell() + len(data) <= self.cap, "ARCHIVE_CAP")
        n = self.stream.write(data)
        bump("archive_write_bytes_returned", n)
        self.bytes_returned += n
        need(n == len(data), "ARCHIVE_SHORT_WRITE")
        return n
    def tell(self): return self.stream.tell()
    def seek(self, *args): return self.stream.seek(*args)
    def flush(self): return self.stream.flush()


def archive_owned_output(mode, deadline):
    folder = OUT / mode
    record = {"schema": "pft.indexed152-actions.archive.v1", "mode": mode,
              "completed": False, "promoted_fsynced": False,
              "no_model_array_or_ELF_reexecution": True}
    RESULT["archive"] = record
    need(not OWN.children() and not RESULT["terminal_unknown"], "ARCHIVE_KNOWN_EMPTY_OWNED_TREE")
    paths, directories, entries_seen = [], [folder] if folder.exists() else [], 0
    while directories:
        tick(deadline)
        current = directories.pop()
        need(current.is_dir() and not current.is_symlink(), "ARCHIVE_DIRECTORY")
        with os.scandir(current) as entries:
            for e in entries:
                entries_seen += 1
                need(entries_seen <= 32768, "ARCHIVE_ENTRY_CAP")
                need(not e.is_symlink(), "ARCHIVE_SYMLINK")
                if e.is_dir(follow_symlinks=False):
                    directories.append(Path(e.path))
                else:
                    st = e.stat(follow_symlinks=False)
                    need(stat.S_ISREG(st.st_mode), "ARCHIVE_FILE_TYPE")
                    rel = Path(e.path).relative_to(OUT).as_posix()
                    need(len(rel.encode()) <= 512 and len(paths) < 8192, "ARCHIVE_ROSTER")
                    paths.append((rel, Path(e.path), st.st_size))
    paths.sort()
    manifest = {"schema": "pft.indexed152-actions.raw-archive-manifest.v1", "mode": mode,
                "files": [], "complete_after_known_owner_terminal": False,
                "scope": "All regular owner-output bytes; no source regeneration or tensor decoding"}
    part, final = ART / "INDEXED_RESULTS_ARCHIVE.zip.part", ART / "INDEXED_RESULTS_ARCHIVE.zip"
    fd = os.open(part, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w+b") as rawout:
        sink = CapFile(rawout, SCIENCE_ARCHIVE_CAP)
        with zipfile.ZipFile(sink, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as z:
            for rel, path, size in paths:
                tick(deadline)
                fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
                try:
                    before = os.fstat(fd)
                    need(stat.S_ISREG(before.st_mode) and before.st_size == size, "ARCHIVE_FILE_CHANGED")
                    digest, count = hashlib.sha256(), 0
                    info = zipfile.ZipInfo(rel, (1980, 1, 1, 0, 0, 0))
                    info.compress_type, info.external_attr = zipfile.ZIP_STORED, 0o100600 << 16
                    with z.open(info, "w") as destination:
                        while True:
                            tick(deadline)
                            chunk = os.read(fd, 65536)
                            bump("archive_read_bytes_returned", len(chunk))
                            if not chunk: break
                            count += len(chunk)
                            need(count <= size, "ARCHIVE_FILE_GREW")
                            digest.update(chunk)
                            need(destination.write(chunk) == len(chunk), "ARCHIVE_MEMBER_SHORT_WRITE")
                    after = os.fstat(fd)
                    key = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
                    need(key(before) == key(after) and count == size, "ARCHIVE_FILE_RACE")
                finally:
                    os.close(fd)
                manifest["files"].append({"path": rel, "bytes": count, "sha256": digest.hexdigest()})
            manifest["complete_after_known_owner_terminal"] = True
            raw_manifest = encoded(manifest)
            need(len(raw_manifest) <= 2 << 20, "RAW_MANIFEST_CAP")
            z.writestr("ARCHIVE_MANIFEST.json", raw_manifest)
        rawout.flush(); os.fsync(rawout.fileno())
        record["zip_write_bytes_returned"] = sink.bytes_returned
    tick(deadline)
    _, ident = read(part, SCIENCE_ARCHIVE_CAP, keep=False, deadline=deadline)
    os.link(part, final, follow_symlinks=False)
    os.unlink(part)
    dfd = os.open(ART, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.fsync(dfd)
    finally: os.close(dfd)
    mp = write_new(ART / "ARCHIVE_MANIFEST.json", raw_manifest, 2 << 20)
    record.update(completed=True, promoted_fsynced=True, identity=ident, manifest=mp,
                  member_count=len(paths), raw_bytes=sum(x[2] for x in paths),
                  source_code_custody="Frozen Git tree and source manifest; no duplicate source inside this raw ZIP")


def artifact_inventory():
    records, total = {}, 0
    def walk_error(error): raise error
    for directory, dirs, files in os.walk(ART, followlinks=False, onerror=walk_error):
        need(all(not (Path(directory) / n).is_symlink() for n in dirs), "ARTIFACT_DIRECTORY_LINK")
        for name in files:
            path = Path(directory) / name
            need(not path.is_symlink(), "ARTIFACT_LINK")
            _, seen = read(path, PUBLIC_TOTAL, keep=False)
            total += seen["bytes"]
            need(len(records) < 64 and total <= PUBLIC_TOTAL, "PUBLIC_ARTIFACT_CAP")
            records[path.relative_to(ART).as_posix()] = seen
    return records, total


def main():
    global OUT, ROOT, ART, SCIENTIFIC_DEADLINE
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", required=True, choices=("interfaces", "model"))
    parser.add_argument("--admission", required=True)
    parser.add_argument("--admission-sha256", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    RESULT["mode"] = args.mode
    freeze = source_before = binding = indexed_before = base = fp = ap = None
    os.umask(0o077)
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
        target = Path(args.out)
        need(target.is_absolute() and target.name == NAMESPACE + "-" + run_id + "-" + args.mode and
             target.parent.resolve() == Path(os.environ["RUNNER_TEMP"]).resolve() and
             not target.exists() and not target.is_symlink(), "CREATE_ONLY_OUTPUT")
        target.mkdir(mode=0o700)
        OUT = target
        ART = OUT / "artifacts"
        ART.mkdir(mode=0o700); (ART / "logs").mkdir(mode=0o700)
        for n in ("home", "tmp", "environment"): (OUT / n).mkdir(mode=0o700)
        ROOT = OUT / "environment/pft971240-indexed152-exact-env-v1"
        ROOT.mkdir(mode=0o700)
        available = os.statvfs(OUT).f_bavail * os.statvfs(OUT).f_frsize
        need(available >= (6 << 30 if args.mode == "model" else 256 << 20), "MINIMUM_FREE_DISK")
        RESULT["disk_before"] = {"available_bytes": available, "space_reserved": False}
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        if os.nice(0) < 15: os.nice(15 - os.nice(0))
        resource.setrlimit(resource.RLIMIT_CPU, (1200, 1260) if args.mode == "model" else (80, 90))
        resource.setrlimit(resource.RLIMIT_AS, (8 << 30, 8 << 30) if args.mode == "model" else (512 << 20, 512 << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 30, 1 << 30))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
        RESULT["owner_limits"] = {"CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "AS": list(resource.getrlimit(resource.RLIMIT_AS)), "FSIZE": 1 << 30,
            "one_CPU_affinity": sorted(os.sched_getaffinity(0)), "nice": os.nice(0),
            "AS_is_not_RSS": True, "affinity_is_not_a_cgroup_quota": True}
        RESULT["ownership"] = OWN.enable()
        os_raw, os_pin = read_os_release(Path("/etc/os-release"), Path("/usr/lib/os-release"))
        fields = {}
        for line in os_raw.decode().splitlines():
            k, sep, v = line.partition("=")
            if sep and k in ("ID", "VERSION_ID"): fields[k] = v.strip().strip('"')
        need(fields == {"ID": "ubuntu", "VERSION_ID": "24.04"} and
             os.environ.get("RUNNER_OS") == "Linux" and os.environ.get("RUNNER_ARCH") == "X64",
             "UBUNTU_24_04_X64")
        image = {k: os.environ.get(k) for k in ("ImageOS", "ImageVersion")}
        need(all(v is None or (type(v) is str and len(v) <= 128 and v.isascii()) for v in image.values()),
             "IMAGE_METADATA")
        RESULT["runner_image"] = {**fields, **image, "os_release_identity": os_pin, "image_binary_not_pinned": True}
        raw, ap = read(Path(args.admission), 65536)
        need(ap["sha256"] == args.admission_sha256, "ADMISSION_PIN")
        admission = parse(raw)
        need(admission["schema"] == "pft.runtime-indexed152-actions.admission.v1" and
             admission["root_admitted"] is True and admission["namespace"] == NAMESPACE and
             admission["repository"] == REPOSITORY and admission["ref"] == REF and
             admission["source_freeze_sha256"] == args.freeze_sha256 and
             admission["indexed_source_freeze"] == INDEXED_FREEZE and
             admission["indexed_source_files"] == 381 and admission["model_forward_cap"] == 152 and
             admission["native_call_cap"] == 88 and admission["positive_positions"] == 2032 and
             admission["artifact_cap_bytes"] == PUBLIC_TOTAL and
             admission["interfaces8_authorized"] is True and
             (args.mode != "model" or admission["model152_authorized"] is True), "ROOT_ADMISSION")
        event_raw, ep = read(Path(os.environ["GITHUB_EVENT_PATH"]), 1 << 20)
        event = parse(event_raw)
        need(event["before"] == admission["expected_before"] and event["after"] == head and
             event["ref"] == REF and event["deleted"] is False, "FRESH_PUSH_BINDING")
        RESULT.update(admission_identity=ap, push_event_identity=ep)
        fr, fp = read(SOURCE / "SOURCE_FREEZE_ACTIONS_V1.json", 65536)
        need(fp["sha256"] == args.freeze_sha256, "ACTIONS_FREEZE_PIN")
        freeze = parse(fr)
        need(freeze["schema"] == "pft.indexed152-actions.source-freeze.v1" and
             len(freeze["files"]) == 12, "ACTIONS_FREEZE_SCHEMA")
        source_before = source_check(freeze, time.monotonic() + 30)
        RESULT["source_before"] = source_before
        binding, indexed_before = binding_and_source(time.monotonic() + 30)
        RESULT["indexed_source_before"] = indexed_before
        base, prefix = Path(sys.executable).resolve(), Path(sys.base_prefix).resolve()
        need(base.is_file() and prefix.is_dir() and (prefix / "lib").is_dir(), "SETUP_PYTHON_PATH")
        _, RESULT["base_executable_before"] = read(base, 64 << 20, keep=False)
        RESULT["setup_runtime"] = {"executable": str(base), "base_prefix": str(prefix),
            "python": platform.python_version(), "compiler": platform.python_compiler(),
            "setup_python_action": "bb5e5575e12eb054fcabfc659449102a2e4d0c9d",
            "manifest_commit": "955bee08215d4a64ebeed41119915bb55c1af231",
            "old_Colab_binary_same_claim": False, "official_release_digest_not_independently_observed": True}
        env = environment(base, prefix)
        intent = {"schema": "pft.indexed152-actions.intent.v1", "mode": args.mode,
            "actions_context": RESULT["actions_context"], "root_admission": ap,
            "source_freeze": fp, "indexed_source_before": indexed_before,
            "interfaces8_first_and_separately_retained": True, "automatic_retry": False,
            "max_direct_processes": 1 if args.mode == "interfaces" else 7,
            "max_model_calls": 0 if args.mode == "interfaces" else 152,
            "max_native_calls": 0 if args.mode == "interfaces" else 88,
            "no_old_science_or_UNKNOWN_replay": True}
        write_new(ART / "INTENT.json", encoded(intent), 65536)
        if args.mode == "interfaces":
            run_indexed("interfaces8", base, prefix, binding, {}, time.monotonic() + 60)
        else:
            verify_previous_interfaces(run_id, binding)
            lock_raw, _ = read(SOURCE / "ENVIRONMENT_SUPPLY_LOCK_V1.json", 262144,
                              {"bytes": LOCK_BYTES, "sha256": LOCK_SHA})
            lock = parse(lock_raw)
            argv = [str(base), "-I", "-B", "-S", str(SOURCE / "env_supply_worker.py"),
                    "--task-root", str(ROOT), "--lock-sha", LOCK_SHA, "--lock-bytes", str(LOCK_BYTES)]
            started = time.monotonic()
            a = phase("A", argv + ["--stage", "acquire", "--deadline", repr(started + 585)],
                      env, started + 600, (60, 90), 512 << 20, 200 << 20)
            acquired = worker_result("A", a)["acquisition_manifest"]
            started = time.monotonic()
            b = phase("B", argv + ["--stage", "verify", "--deadline", repr(started + 50),
                      "--acquired-bytes", str(acquired["bytes"]), "--acquired-sha", acquired["sha256"]],
                      env, started + 60, (30, 45), 512 << 20, 1 << 30)
            br = worker_result("B", b)
            need(br["all_declared_inputs_unchanged"] is True and br["original_class_gate_passed"] is True and
                 br["requirement_parser_controls_passed"] is True and br["tag_parser_controls_passed"] is True and
                 br["metadata_roster_controls_passed"] is True and br["requirement_parser"]["version"] == "25.0" and
                 br["large_file_content_executed"] is True, "B_GATE")
            install_start = time.monotonic(); install_end = install_start + 180
            venv = ROOT / "venv"
            bootstrap, bootstrap_pin = bootstrap_wheel()
            phase("venv", [str(base), "-I", "-B", "-m", "venv", "--copies", "--without-pip", str(venv)],
                  env, install_end - 10, (120, 150), 2 << 30, 1 << 30)
            vp = venv / "bin/python"
            pip = [str(vp), "-I", "-B", "-c", PIP_BOOT, str(bootstrap), "--isolated", "--disable-pip-version-check"]
            phase("install", pip + ["install", "--no-cache-dir", "--prefix", str(venv), "--no-index",
                  "--find-links", str(ROOT / "wheelhouse"), "--require-hashes", "--no-deps", "--only-binary=:all:",
                  "--no-compile", "-r", str(SOURCE / "REQUIREMENTS_LOCK_V1.txt")],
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
            begun = time.monotonic(); SCIENTIFIC_DEADLINE = begun + 600
            RESULT["scientific_envelope"] = {"wall_seconds": 600, "setup_provisioning_included": False,
                "preparation_seconds": 30, "outer_observation_seconds": 550,
                "cleanup_seconds": 5, "archive_and_finalization_seconds_reserved": 20}
            assets = provision_byte_assets(lock, binding, begun + 30)
            run_indexed("model152", vp, prefix, binding, assets,
                        min(time.monotonic() + 550, SCIENTIFIC_DEADLINE - 20))
    except BaseException as error:
        failure("actions_run", error)
    finally:
        if OUT is not None:
            try:
                need(not OWN.children(), "FINAL_OWNED_CHILDREN")
            except BaseException as error:
                failure("final_owned_children", error); RESULT["terminal_unknown"] = True
            if freeze is not None and source_before is not None:
                try:
                    deadline = time.monotonic() + 30
                    if SCIENTIFIC_DEADLINE: deadline = min(deadline, SCIENTIFIC_DEADLINE - 5)
                    RESULT["source_after"] = source_check(freeze, deadline)
                    need(RESULT["source_after"] == source_before, "ACTIONS_SOURCE_AFTER")
                    _, RESULT["indexed_source_after"] = binding_and_source(deadline)
                    need(RESULT["indexed_source_after"] == indexed_before, "INDEXED_SOURCE_AFTER")
                    read(SOURCE / "SOURCE_FREEZE_ACTIONS_V1.json", 65536, fp, False, deadline)
                    read(Path(args.admission), 65536, ap, False, deadline)
                    read(base, 64 << 20, RESULT["base_executable_before"], False, deadline)
                    RESULT["source_unchanged"] = True
                except BaseException as error: failure("source_after", error)
            try:
                deadline = time.monotonic() + 15
                if SCIENTIFIC_DEADLINE: deadline = min(deadline, SCIENTIFIC_DEADLINE - 2)
                archive_owned_output(args.mode, deadline)
            except BaseException as error: failure("raw_archive", error)
            try:
                RESULT["artifact_inventory"], total = artifact_inventory()
                # Include the final receipt and its small independent delivery copy,
                # plus delivery seal and a possible finalization-failure note.
                need(total + 2 * RECEIPT_CAP + 131072 <= PUBLIC_TOTAL, "FINAL_ARTIFACT_RESERVATION")
                RESULT["artifact_bytes_before_final_receipt"] = total
                RESULT["inventory_complete"] = True
            except BaseException as error: failure("artifact_inventory", error)
            RESULT["retention_scope"] = (
                "Complete known-terminal owner outputs are in the stored ZIP and manifest. A failed ZIP may remain .part. "
                "UNKNOWN never licenses another phase or automatic rerun. Only bounded observed artifacts are sealed/uploaded; "
                "missing bytes, still-live writers, disk exhaustion or failed upload remain retention incomplete. "
                "Fixed source bytes are independently preserved in Git; no original native stdout/stderr is invented.")
        if SCIENTIFIC_DEADLINE and time.monotonic() >= SCIENTIFIC_DEADLINE:
            failure("scientific_deadline", ValueError("SCIENTIFIC_600_SECONDS"))
        positive = RESULT["interfaces_completed"] if args.mode == "interfaces" else RESULT["scientific_completed"]
        RESULT["completed"] = (positive and not RESULT["errors"] and not RESULT["terminal_unknown"] and
            RESULT["source_unchanged"] and RESULT["inventory_complete"] and RESULT.get("archive", {}).get("promoted_fsynced") is True)
        RESULT["status"] = (("completed_interfaces" if args.mode == "interfaces" else RESULT.get("scientific_status"))
            if RESULT["completed"] else "UNKNOWN" if RESULT["terminal_unknown"] else "failed_retained_prefix")
        ru = resource.getrusage(resource.RUSAGE_SELF)
        RESULT["owner_cost_before_final_serialization"] = {"wall_seconds": time.monotonic() - START,
            "user_seconds": ru.ru_utime, "system_seconds": ru.ru_stime, "peak_rss_kib": ru.ru_maxrss,
            "setup_python_action_not_included": True, "child_wait4_records_are_separate": True}
        RESULT["receipt_cutoff"] = "Before final encode/write/fsync/stdout; one byte string is used for file and stdout on success"
        raw = encoded(RESULT)
        try:
            need(ART is not None, "NO_ARTIFACT_DIRECTORY")
            write_new(ART / "RUN_RECEIPT.json", raw, RECEIPT_CAP)
            if SCIENTIFIC_DEADLINE: tick(SCIENTIFIC_DEADLINE)
        except BaseException as error:
            failure("receipt_write", error); RESULT["completed"] = False
            RESULT["status"] = "failed_final_receipt"
            raw = encoded(RESULT)
            if ART is not None:
                try:
                    write_new(ART / "FINALIZATION_FAILURE.json", encoded({"status": RESULT["status"],
                        "errors": RESULT["errors"], "prior_receipt_not_terminal_acceptance": True}), 65536)
                except BaseException: pass
        need(len(raw) <= RECEIPT_CAP, "FINAL_STDOUT_CAP")
        sys.stdout.write("PFT_INDEXED152_ACTIONS_RUN_RECEIPT_BEGIN\n")
        sys.stdout.write(raw.decode("ascii"))
        sys.stdout.write("PFT_INDEXED152_ACTIONS_RUN_RECEIPT_END\n")
        sys.stdout.flush()
    return 0 if RESULT["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
