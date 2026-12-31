"""Linux-only process ownership and bounded-file helpers; no numerical work."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import zipfile

MIB = 1024**2
FILE_BYTES, ARCHIVE_BYTES = 64*MIB, 32*MIB


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(path):
    state = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            state.update(block)
    return state.hexdigest()


def save(path, value):
    path = Path(path)
    temporary = path.with_name(path.name+".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def append(path, value):
    with Path(path).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(value, ensure_ascii=False, allow_nan=False)+"\n")
        handle.flush()
        os.fsync(handle.fileno())


def identity(pid):
    tail = Path("/proc/"+str(pid)+"/stat").read_text().rsplit(")", 1)[1].split()
    return dict(pid=pid, pgid=os.getpgid(pid), start_ticks=int(tail[19]))


def usage(who=resource.RUSAGE_SELF):
    value = resource.getrusage(who)
    return dict(user_cpu_seconds=value.ru_utime, system_cpu_seconds=value.ru_stime,
                maximum_rss_bytes=value.ru_maxrss*1024)


def memory():
    record = usage()
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith(("VmSize:", "VmRSS:", "VmPeak:")):
            key, value = line.split(":", 1)
            record[key+"_bytes"] = int(value.split()[0])*1024
    return record


def environment():
    require(sys.platform == "linux" and sys.implementation.name == "cpython"
            and sys.version_info[:2] in ((3,12),(3,13),(3,14))
            and not sys.flags.optimize, "Registered Linux CPython 3.12-3.14")
    require(sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
            and sys.float_info.max_exp == 1024, "IEEE binary64")
    libc = ctypes.CDLL(None, use_errno=True)
    libc.fegetround.argtypes, libc.fegetround.restype = (), ctypes.c_int
    require(libc.fegetround() == 0, "Round-to-nearest binary64 environment")
    libc.prctl.argtypes = (ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong,
                          ctypes.c_ulong, ctypes.c_ulong)
    libc.prctl.restype = ctypes.c_int
    return libc


def pin(cpu):
    for _ in range(3):
        for item in Path("/proc/self/task").iterdir():
            try:
                os.sched_setaffinity(int(item.name), {cpu})
            except ProcessLookupError:
                pass
        masks = {}
        for item in Path("/proc/self/task").iterdir():
            try:
                masks[item.name] = sorted(os.sched_getaffinity(int(item.name)))
            except ProcessLookupError:
                pass
        if masks and all(mask == [cpu] for mask in masks.values()):
            return masks
    raise RuntimeError("Every owned thread must use the same one CPU")


def limit_worker(address_bytes, cpu_limits, cpu, parent_pid, expected_parent=None):
    libc = environment()
    parent_before = identity(parent_pid)
    require(os.getppid() == parent_pid, "Owning parent before death-signal setup")
    require(libc.prctl(1, signal.SIGKILL, 0, 0, 0) == 0, "Set parent-death signal")
    actual_signal = ctypes.c_int()
    require(libc.prctl(2, ctypes.addressof(actual_signal), 0, 0, 0) == 0,
            "Read actual parent-death signal")
    require(actual_signal.value == signal.SIGKILL, "Actual parent-death SIGKILL")
    resource.setrlimit(resource.RLIMIT_AS, (address_bytes, address_bytes))
    resource.setrlimit(resource.RLIMIT_CPU, cpu_limits)
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_BYTES, FILE_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))
    masks = pin(cpu)
    parent_after = identity(parent_pid)
    require(os.getppid() == parent_pid and parent_before == parent_after
            and (expected_parent is None or parent_after == expected_parent),
            "Parent PID/PGID/start_ticks race and expected-owner check")
    current_memory = memory()
    require(current_memory["VmSize_bytes"] <= address_bytes, "Actual process address budget")
    return dict(identity=identity(os.getpid()), parent_pid=parent_pid,
                parent_identity_before=parent_before, parent_identity_after=parent_after,
                parent_death_signal_number=actual_signal.value, parent_death_signal_get=True,
                rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
                rlimit_cpu=list(resource.getrlimit(resource.RLIMIT_CPU)),
                rlimit_fsize=list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                rlimit_core=list(resource.getrlimit(resource.RLIMIT_CORE)),
                thread_affinities=masks, memory=current_memory, parent_death_signal="SIGKILL")


def poll_owned(process, record):
    if process.returncode is not None:
        return process.returncode
    pid, status, measured = os.wait4(process.pid, os.WNOHANG)
    if pid:
        process.returncode = os.waitstatus_to_exitcode(status)
        record.update(returncode=process.returncode, reaped=True,
                      usage=dict(user_cpu_seconds=measured.ru_utime,
                                 system_cpu_seconds=measured.ru_stime,
                                 maximum_rss_bytes=measured.ru_maxrss*1024))
    return process.returncode


def wait_owned(process, record, deadline):
    while poll_owned(process, record) is None:
        if time.monotonic() >= deadline:
            raise TimeoutError("Owned child fixed wall deadline")
        time.sleep(.01)
    return process.returncode


def terminate_owned(process, expected, record, group=False):
    if process is None or poll_owned(process, record) is not None:
        return
    record.setdefault("termination_actions", [])
    for sig, grace in ((signal.SIGTERM, 1.), (signal.SIGKILL, 3.)):
        if poll_owned(process, record) is not None:
            break
        current = identity(process.pid)
        require(current == expected and (not group or current["pgid"] == process.pid),
                "Owned PID/start_ticks/PGID must match before termination")
        try:
            (os.killpg if group else os.kill)(process.pid, sig)
            record["termination_actions"].append(dict(signal=sig.name, sent=True))
        except ProcessLookupError:
            record["termination_actions"].append(dict(signal=sig.name, sent=False,
                                                      reason="already_exited"))
        try:
            wait_owned(process, record, time.monotonic()+grace)
        except TimeoutError:
            pass
    require(poll_owned(process, record) is not None, "Owned child was not reaped")


def archive_all(work, destination):
    work, destination = Path(work).resolve(), Path(destination).resolve()
    require(not destination.exists() and not destination.is_relative_to(work),
            "New archive outside the owned work tree")
    files, manifest = [], {}
    for path in sorted(work.rglob("*")):
        require(not path.is_symlink(), "No symlink in artifact tree")
        if path.is_file():
            size = path.stat().st_size
            require(size <= FILE_BYTES, "Individual file exceeds fixed limit")
            name = path.relative_to(work).as_posix()
            manifest[name] = dict(bytes=size, sha256=sha(path))
            files.append((path, name))
    save(work/"RAW_ARTIFACT_MANIFEST.json", manifest)
    files.append((work/"RAW_ARTIFACT_MANIFEST.json", "RAW_ARTIFACT_MANIFEST.json"))
    with zipfile.ZipFile(destination, "x", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path, name in files:
            archive.write(path, name)
    result = dict(bytes=destination.stat().st_size, sha256=sha(destination),
                  within_32MiB=destination.stat().st_size <= ARCHIVE_BYTES,
                  all_available_files_retained=True)
    save(work/"ARCHIVE_RECEIPT.json", result)
    return result


def become_subreaper():
    libc = environment()
    require(libc.prctl(36, 1, 0, 0, 0) == 0, "Owned wrapper subreaper")
    actual = ctypes.c_int()
    require(libc.prctl(37, ctypes.addressof(actual), 0, 0, 0) == 0
            and actual.value == 1, "Actual subreaper identity")


def reap_adopted_group(group, record):
    """Only this wrapper's adopted children in its worker's recorded group."""
    record.setdefault("adopted_children", [])
    deadline = time.monotonic()+3.
    while True:
        child_file = Path("/proc/self/task/"+str(os.getpid())+"/children")
        children = list(map(int, child_file.read_text().split()))
        if not children:
            record["owned_descendants_reaped"] = True
            return
        require(len(children) <= 12, "Unexpected owned descendant count")
        require(time.monotonic() < deadline, "Adopted descendant cleanup deadline")
        for pid in children:
            observed = identity(pid)
            require(observed["pgid"] == group, "Do not terminate another process group")
            reaped, status, measured = os.wait4(pid, os.WNOHANG)
            if not reaped:
                require(identity(pid) == observed, "Adopted child identity changed")
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            else:
                record["adopted_children"].append(dict(identity=observed,
                    returncode=os.waitstatus_to_exitcode(status), reaped=True,
                    user_cpu_seconds=measured.ru_utime, system_cpu_seconds=measured.ru_stime,
                    maximum_rss_bytes=measured.ru_maxrss*1024))
        time.sleep(.01)
