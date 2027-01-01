"""Exact40-object supply, then same-PID exec into the frozen synthetic-control owner."""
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
NAMESPACE = "pft971240-runtime-provider-controls8-v1"
LOCK_SHA = "d4e45b1330ed291296b11022f53cc91507c57a78b39190d86005beecf159010c"
LOCK_BYTES = 64363
OWNER_PIN = {"bytes": 31803, "sha256": "9bd137ef19ebd18162834d486d092b6d39529e8e8d9d2158c10e39ecf7fab769"}
PROVIDER_FREEZE_PIN = {"bytes": 6501, "sha256": "c069a971a15209ad1f85ec3a71976d66bdbe75d0bf04b125882d58499b9e3555"}
EXPECTED_SOURCE_COUNT = 43
LOG_CAP = 4 << 20
LOG_TOTAL = 4 << 20
PUBLIC_TOTAL = 32 << 20
RECEIPT_CAP = 512 << 10
TASK_DISK_CAP = 4 << 30
PIP_BOOT = ("import runpy,sys;w=sys.argv.pop(1);sys.path.insert(0,w);"
            "runpy.run_module('pip',run_name='__main__')")
RESULT = {"schema": "pft.provider-controls.supply-owner.v1", "completed": False,
          "qualification_executed_by_supply_phase": False, "model_assets": 0, "errors": [],
          "phases": [], "io": {}, "automatic_retry": False, "provider": "github_actions",
          "normal_hepta_compute_request": False, "old_cloud_request_replayed": False,
          "environment_package_model_imports_by_owner": 0, "source_unchanged": False,
          "terminal_unknown": False, "inventory_complete": False,
          "provisioning_separate_from_qualification": True,
          "setup_python_cpu_rss_download_attempts": None,
          "provider_cost_or_monetary_cost": None}
OUT = ROOT = ART = None
STAGE_DEADLINE = None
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
    need(lock["assets"] == [] and lock["asset_count"] == 0, "NO_MODEL_ASSETS")
    need(len(items) == 40 and sum(x["bytes"] for x in items) == 275954956, "40_OBJECTS")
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
    need(len(RESULT["phases"]) < 6 and not OWN.children(), "PHASE_OR_CHILD_COUNT")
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

def retain_environment_records():
    directory = ART / "environment"
    directory.mkdir(mode=0o700)
    records = {}
    for name, cap in (("ACQUISITION_MANIFEST.json", 262144),
                      ("SOURCE_EXTRACT_MANIFEST.json", 8 << 20)):
        raw, pin = read(ROOT / name, cap)
        observed = write_new(directory / name, raw, cap)
        need(observed == pin, "ENVIRONMENT_RECORD_COPY")
        records[name] = pin
    RESULT["retained_environment_manifests"] = records


def exec_qualification(env, python, executable_pin):
    """Same PID transition. Supply is already terminal; no second control attempt."""
    record = {"schema": "pft.provider-controls.exec-intent.v1", "attempted": False,
              "returned": False, "exec_replaced_image_observable_only_from_owner": True,
              "qualification_groups": 8, "synthetic_body_invocations_expected": 4,
              "interface_double_invocations_expected": 1, "model_assets": 0,
              "qualification_dispatch_retry": False, "real_model_loads": 0, "real_gate_queries": 0}
    outfd = errfd = None
    exec_attempted = False
    try:
        need(not OWN.children(), "PRE_EXEC_OWNED_CHILDREN")
        raw, pin = read(ART / "RUN_RECEIPT.json", RECEIPT_CAP)
        supplied = parse(raw)
        need(supplied["completed"] is True and
             supplied["status"] == "environment_ready_before_qualification" and
             supplied["source_unchanged"] is True and supplied["inventory_complete"] is True and
             supplied["terminal_unknown"] is False and
             supplied["actions_context"] == RESULT["actions_context"],
             "FINAL_SUPPLY_RECEIPT")
        need(not (ART / "FINALIZATION_FAILURE.json").exists(), "SUPPLY_FINALIZATION_FAILED")
        need(python.is_absolute() and python.resolve(strict=True) == python, "QUALIFIED_EXECUTABLE_PATH")
        read(python, 64 << 20, {"bytes": executable_pin["bytes"],
                               "sha256": executable_pin["sha256"]}, False)
        owner = SOURCE / "run_provider_controls_once.py"
        read(owner, 65536, OWNER_PIN, False)
        read(SOURCE / "provider/SOURCE_FREEZE_V1.json", 65536, PROVIDER_FREEZE_PIN, False)
        qualification_out = OUT / "qualification"
        need(not qualification_out.exists() and not qualification_out.is_symlink(), "QUALIFICATION_CREATE_ONLY")
        argv = [str(python), "-I", "-B", str(owner),
                "--source-root", str(SOURCE / "provider"), "--out", str(qualification_out),
                "--python", str(python), "--python-bytes", str(executable_pin["bytes"]),
                "--python-sha256", executable_pin["sha256"],
                "--owner-sha256", OWNER_PIN["sha256"]]
        record.update(pid=os.getpid(), actions_context=RESULT["actions_context"],
                      supply_receipt=pin, owner=OWNER_PIN, executable=executable_pin,
                      provider_freeze=PROVIDER_FREEZE_PIN, argv=argv,
                      note="Six supply children are already reaped. The new image owns one qualification child.")
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
        outfd = os.open(ART / "logs/qualification-owner.stdout", flags, 0o600)
        errfd = os.open(ART / "logs/qualification-owner.stderr", flags, 0o600)
        record["intent_ready"] = True
        usage = resource.getrusage(resource.RUSAGE_SELF)
        record["supply_parent_cost_before_exec_intent"] = {
            "wall_seconds": time.monotonic() - START,
            "cpu_user_seconds": usage.ru_utime, "cpu_system_seconds": usage.ru_stime,
            "maxrss_kib": usage.ru_maxrss,
            "cutoff": "Before intent serialization/fsync/exec; not the future qualification child cost."}
        write_new(ART / "QUALIFICATION_EXEC_INTENT.json", encoded(record), 65536)
        sys.stdout.flush()
        sys.stderr.flush()
        os.dup2(outfd, 1)
        os.dup2(errfd, 2)
        os.close(outfd)
        os.close(errfd)
        outfd = errfd = None
        exec_attempted = True
        os.execve(str(python), argv, env)
        raise RuntimeError("EXECVE_RETURNED")
    except BaseException as error:
        record.update(attempted=exec_attempted, returned=exec_attempted, replacement_completed=False,
                      error={"type": type(error).__name__,
                             "code": str(error)[:128] if isinstance(error, ValueError) else None})
        raw = encoded(record)
        try:
            write_new(ART / "QUALIFICATION_EXEC_FAILURE.json", raw, 65536)
        except BaseException:
            pass
        try:
            os.write(2, raw)
        except BaseException:
            pass
        return 1
    finally:
        for fd in (outfd, errfd):
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass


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
        ROOT = OUT / "environment/pft971240-provider-controls-exact-env-v1"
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
        need(admission["schema"] == "pft.provider-controls.actions-admission.v1" and
             admission["root_admitted"] is True and admission["namespace"] == NAMESPACE and
             admission["repository"] == REPOSITORY and admission["ref"] == REF and
             admission["source_freeze_sha256"] == args.freeze_sha256, "ROOT_ADMISSION")
        event_raw, ep = read(Path(os.environ["GITHUB_EVENT_PATH"]), 1 << 20)
        event = parse(event_raw)
        need(event["before"] == admission["expected_before"] and event["after"] == head and
             event["ref"] == REF and event["deleted"] is False, "FRESH_PUSH_BINDING")
        RESULT.update(admission_identity=ap, push_event_identity=ep)
        fr, fp = read(SOURCE / "SOURCE_FREEZE_PROVIDER_ACTIONS_V1.json", 65536)
        need(fp["sha256"] == args.freeze_sha256, "ACTIONS_FREEZE_PIN")
        freeze = parse(fr)
        need(freeze["schema"] == "pft.provider-controls.actions-source-freeze.v1" and
             len(freeze["files"]) == EXPECTED_SOURCE_COUNT, "ACTIONS_FREEZE_SCHEMA")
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
        intent = {"schema": "pft.provider-controls.supply-intent.v1", "provider": "github_actions",
            "actions_context": RESULT["actions_context"], "admission_identity": ap,
            "source_freeze": fp, "source_before": source_before, "automatic_retry": False,
            "supply_count": 40, "supply_bytes": 275954956, "max_direct_supply_processes": 6,
            "model_assets": 0, "qualification_owner_exec_transitions": 1,
            "qualification_owned_children": 1, "qualification_groups": 8,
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
        read(SOURCE / "run_provider_controls_once.py", 65536, OWNER_PIN, False, install_end)
        read(SOURCE / "provider/SOURCE_FREEZE_V1.json", 65536, PROVIDER_FREEZE_PIN, False, install_end)
        _, vp_pin = read(vp, 64 << 20, keep=False, deadline=install_end)
        RESULT["qualified_executable"] = {"path": str(vp), **vp_pin}
        retain_environment_records()
        RESULT["qualified_environment_ready"] = True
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
                    final_deadline = time.monotonic() + 30
                    RESULT["source_after"] = source_check(freeze, final_deadline)
                    need(RESULT["source_after"] == source_before, "FINAL_SOURCE_CHANGED")
                    read(SOURCE / "SOURCE_FREEZE_PROVIDER_ACTIONS_V1.json", 65536, fp, False, final_deadline)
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
        RESULT["completed"] = (not RESULT["errors"] and RESULT.get("qualified_environment_ready") is True and
            RESULT["source_unchanged"] and RESULT["inventory_complete"] and not RESULT["terminal_unknown"])
        RESULT["status"] = ("environment_ready_before_qualification" if RESULT["completed"]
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
        sys.stdout.write("PFT_PROVIDER_SUPPLY_RECEIPT_BEGIN\n")
        sys.stdout.write(raw.decode("ascii"))
        sys.stdout.write("PFT_PROVIDER_SUPPLY_RECEIPT_END\n")
        sys.stdout.flush()
    if not RESULT["completed"]:
        return 1
    return exec_qualification(env, vp, RESULT["qualified_executable"])

if __name__ == "__main__":
    raise SystemExit(main())
