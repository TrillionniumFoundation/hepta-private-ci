# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Internal selected-Worker capture, embedded in the ordinary job supervisor."""
import contextlib as _hr_contextlib
import fcntl as _hr_fcntl
import hashlib as _hr_hashlib
import json as _hr_json
import marshal as _hr_marshal
import os as _hr_os
import stat as _hr_stat
import struct as _hr_struct
import subprocess as _hr_subprocess
import sys as _hr_sys
import time as _hr_time

# Keep the actual implementation identity from supervisor initialization. An
# exception from a replaced constructor or similarly named function is not an
# observation of this constructor's original child.
_hr_popen_type = _hr_subprocess.Popen
_hr_popen_execute_code = getattr(_hr_popen_type._execute_child, "__code__", None)

def _hr_failed_popen_observation(error, executable):
    """Read the original failed constructor's retained PID and wait result.

    CPython keeps the failed Popen instance in its exception traceback even
    though the caller's ``child = Popen(...)`` assignment never completed.
    Only that exact implementation frame and its fixed numeric fields are
    inspected. No PID is looked up, signalled, polled or reaped here. A PID
    without a birth observation remains unsuitable for later process control.
    """
    result = {"status": "unavailable", "diagnostic_only": True,
              "source": "original_cpython_popen_exception_traceback",
              "execution_proved": False, "child_birth_identity_observed": False,
              "constructor_returned": False, "frames_inspected": 0}
    if (_hr_sys.implementation.name != "cpython"
            or _hr_popen_execute_code is None
            or _hr_subprocess.Popen is not _hr_popen_type
            or getattr(_hr_popen_type._execute_child, "__code__", None)
                is not _hr_popen_execute_code):
        result["reason"] = "original_implementation_unavailable"
        return result
    if not isinstance(error, OSError) or getattr(error, "filename", None) != executable:
        result["reason"] = "original_executable_error_not_observed"
        return result
    trace = error.__traceback__
    for number in range(32):
        if trace is None:
            result["reason"] = "original_constructor_frame_absent"
            return result
        result["frames_inspected"] = number + 1
        if trace.tb_frame.f_code is _hr_popen_execute_code:
            if trace.tb_next is not None:
                result["reason"] = "exception_not_raised_by_original_constructor"
                return result
            local = trace.tb_frame.f_locals
            child = local.get("self")
            if (type(child) is not _hr_popen_type
                    or local.get("orig_executable") != executable
                    or type(local.get("errpipe_data")) is not bytearray
                    or not local["errpipe_data"]
                    or getattr(child, "_child_created", False) is not True):
                result["reason"] = "original_child_error_path_not_observed"
                return result
            pid = child.__dict__.get("pid")
            if type(pid) is not int or pid <= 0 or pid == _hr_os.getpid():
                result["reason"] = "original_child_pid_not_observed"
                return result
            wait_pid, wait_status = local.get("pid"), local.get("sts")
            returncode = child.__dict__.get("returncode")
            wait_observed = (type(wait_pid) is int and wait_pid == pid
                             and type(wait_status) is int and 0 <= wait_status <= 65535
                             and type(returncode) is int
                             and (_hr_os.WIFEXITED(wait_status)
                                  or _hr_os.WIFSIGNALED(wait_status))
                             and _hr_os.waitstatus_to_exitcode(wait_status) == returncode)
            result.update({"status": "observed", "child_pid": pid,
                           "original_wait_observed": wait_observed,
                           "wait_status": wait_status if wait_observed else None,
                           "returncode": returncode if wait_observed else None,
                           "python_version": list(_hr_sys.version_info[:3]),
                           "implementation_code_sha256": _hr_hashlib.sha256(
                               _hr_marshal.dumps(_hr_popen_execute_code)).hexdigest()})
            return result
        trace = trace.tb_next
    result["reason"] = "traceback_frame_limit"
    return result

def _hr_sealed_launch_compatibility(observation):
    """Classify this retained failed launch, without probing or granting authority.

    The caller supplies the diagnostic just built from its original Popen and
    preexec witness. This is not an admission API for a submitted JSON sidecar.
    EACCES plus a sealed supervisor descriptor alone cannot identify a child's
    exec attempt, and neither an LSM label nor a uname establishes its cause.
    """
    result = {
        "schema": "hepta.hia.sealed-entry-compatibility.v1",
        "status": "UNKNOWN",
        "scope": "one_original_sealed_launch_attempt",
        "reason": "complete_original_sealed_exec_refusal_not_observed",
        "diagnostic_only": True,
        "execution_proved": False,
        "execution_authorized": False,
        "platform_compatibility_proved": False,
        "permission_cause_determined": False,
        "retry_attempted": False,
        "fallback_selected": False,
        "policy_changed": False,
    }
    def value(row):
        if type(row) is not dict or row.get("status") != "observed":
            raise ValueError("observation unavailable")
        return row["value"]
    try:
        if (type(observation) is not dict
                or observation.get("schema") != "hepta.hia.worker-launch-diagnostic.v1"
                or observation.get("scope") != "supervisor_launch_failure_before_capture_close"
                or observation.get("diagnostic_only") is not True
                or observation.get("execution_proved") is not False
                or observation.get("permission_cause_determined") is not False
                or type(observation.get("errno")) is not int
                or observation["errno"] != 13):
            return result
        target = observation["target"]
        if (type(target) is not str or not target.startswith("/proc/self/fd/")
                or not target[14:].isascii() or not target[14:].isdigit()):
            return result
        failed = observation["failed_popen"]
        child = observation["child_preexec"]
        if (failed.get("status") != "observed"
                or failed.get("source") != "original_cpython_popen_exception_traceback"
                or failed.get("original_wait_observed") is not True
                or failed.get("constructor_returned") is not False
                or failed.get("execution_proved") is not False
                or type(failed.get("child_pid")) is not int or failed["child_pid"] <= 0
                or child.get("status") != "observed"
                or child.get("child_birth_identity_observed") is not True
                or child.get("execution_proved") is not False):
            return result
        record = child["record"]
        if (record.get("schema") != "hepta.hia.worker-child-preexec.v1"
                or type(record.get("pid")) is not int or record["pid"] != failed["child_pid"]
                or type(observation.get("pid")) is not int
                or record.get("parent_pid") != observation["pid"]
                or record["pid"] == observation["pid"]
                or type(record.get("start_ticks")) is not str
                or not record["start_ticks"].isascii() or not record["start_ticks"].isdigit()
                or int(record["start_ticks"]) <= 0
                or type(child.get("bytes")) is not int or not 0 < child["bytes"] <= 4096):
            return result
        raw = _hr_encode(record)
        if len(raw) != child["bytes"] or _hr_sha(raw) != child.get("sha256"):
            return result
        before = value(observation["image_before"])
        if before != value(observation["image_after"]) or before.get("regular_file") is not True:
            return result
        fields = ("device", "inode", "uid", "gid", "mode", "bytes")
        if (any(type(before.get(key)) is not int for key in fields)
                or before["inode"] <= 0 or before["bytes"] <= 0 or before["mode"] != 0o500):
            return result
        image = {key: before[key] for key in fields}
        if record.get("image") != image or value(record["image_path_stat"]) != image:
            return result
        if (any(type(observation.get(key)) is not int for key in ("uid", "euid", "gid", "egid"))
                or any(record.get(key) != observation[key] for key in ("uid", "euid", "gid", "egid"))
                or before["uid"] != observation["euid"]):
            return result
        seals = (_hr_fcntl.F_SEAL_SEAL | _hr_fcntl.F_SEAL_WRITE
                 | _hr_fcntl.F_SEAL_GROW | _hr_fcntl.F_SEAL_SHRINK)
        if (value(observation["image_seals"]) != seals
                or value(record["image_seals"]) != seals
                or value(observation["image_descriptor_flags"]) != _hr_fcntl.FD_CLOEXEC
                or value(record["image_descriptor_flags"]) != _hr_fcntl.FD_CLOEXEC):
            return result
        # This status is about the unchanged sealed image and actual failed
        # child only. It does not identify AppArmor, sysctl, DAC or seccomp as
        # the cause and cannot grant compatibility on another boot or route.
        result.update({
            "status": "BLOCKED_OBSERVED_SEALED_EXEC",
            "reason": "original_child_exec_returned_eacces_for_bound_sealed_image",
            "original_errno": observation["errno"],
            "child_pid": record["pid"],
            "child_start_ticks": record["start_ticks"],
            "child_record_sha256": child["sha256"],
            "image_device": image["device"],
            "image_inode": image["inode"],
            "next_action": "retain the failed job and review its bound child and kernel metadata",
        })
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
        # Optional evidence never changes the original launch failure.
        return result
    return result

def _hr_reject(message):
    raise ValueError("pinned Worker entry: " + message)

def _hr_encode(value, lf=False):
    raw = _hr_json.dumps(value, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":"), allow_nan=False).encode("utf-8")
    return raw + b"\n" if lf else raw

def _hr_json_value(raw):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                _hr_reject("duplicate JSON field")
            value[key] = item
        return value
    return _hr_json.loads(raw, object_pairs_hook=unique,
                          parse_constant=lambda _: _hr_reject("non-finite JSON"))

def _hr_keys(value, names):
    if type(value) is not dict or set(value) != set(names):
        _hr_reject("closed subject fields differ")

def _hr_sha(raw):
    return _hr_hashlib.sha256(raw).hexdigest()

def _hr_pin(value):
    if (type(value) is not str or len(value) != 64
            or any(c not in "0123456789abcdef" for c in value)):
        _hr_reject("invalid exact digest")

def _hr_remaining(deadline):
    if _hr_time.monotonic() >= deadline:
        raise TimeoutError("pinned Worker entry capture used its original job budget")

def _hr_relative(value, root=False):
    if (type(value) is not str or (not value and not root)
            or value.startswith("/") or "\0" in value
            or len(value.encode("utf-8")) > 4095
            or (value and any(p in ("", ".", "..") for p in value.split("/")))):
        _hr_reject("noncanonical installation path")

def _hr_absolute(value):
    if type(value) is not str or not value.startswith("/") or value == "/":
        _hr_reject("noncanonical absolute locator")
    _hr_relative(value[1:])

def _hr_stamp(value):
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_uid, value.st_gid, value.st_size,
            value.st_mtime_ns, value.st_ctime_ns)

def _hr_owned(value, directory=False):
    kind = _hr_stat.S_ISDIR if directory else _hr_stat.S_ISREG
    if not kind(value.st_mode) or value.st_uid not in (0, _hr_os.geteuid()) or value.st_mode & 0o022:
        _hr_reject("input is not an owned ordinary non-writable object")

@_hr_contextlib.contextmanager
def _hr_root(path):
    _hr_absolute(path)
    # Shared ancestors require traversal custody, not permission to enumerate
    # their contents. The final owned root remains readable for its inventory.
    walk_flags = _hr_os.O_PATH | _hr_os.O_DIRECTORY | _hr_os.O_NOFOLLOW | _hr_os.O_CLOEXEC
    fd = _hr_os.open("/", walk_flags)
    try:
        names = path.split("/")[1:]
        for index, name in enumerate(names):
            flags = (walk_flags if index + 1 < len(names) else
                     _hr_os.O_RDONLY | _hr_os.O_DIRECTORY | _hr_os.O_NOFOLLOW | _hr_os.O_CLOEXEC)
            child = _hr_os.open(name, flags, dir_fd=fd)
            _hr_os.close(fd)
            fd = child
        _hr_owned(_hr_os.fstat(fd), directory=True)
        yield fd
    finally:
        _hr_os.close(fd)

def _hr_open(root, path):
    _hr_relative(path)
    parent = _hr_os.dup(root)
    try:
        names = path.split("/")
        for name in names[:-1]:
            child = _hr_os.open(name, _hr_os.O_RDONLY | _hr_os.O_DIRECTORY
                                | _hr_os.O_NOFOLLOW | _hr_os.O_CLOEXEC, dir_fd=parent)
            _hr_os.close(parent)
            parent = child
            _hr_owned(_hr_os.fstat(parent), directory=True)
        fd = _hr_os.open(names[-1], _hr_os.O_RDONLY | _hr_os.O_NONBLOCK
                         | _hr_os.O_NOFOLLOW | _hr_os.O_CLOEXEC, dir_fd=parent)
        try:
            _hr_owned(_hr_os.fstat(fd))
        except BaseException:
            _hr_os.close(fd)
            raise
        return fd
    finally:
        _hr_os.close(parent)

def _hr_capture(fd, bound, deadline, retain=False):
    before = _hr_os.fstat(fd)
    _hr_owned(before)
    if before.st_size > bound:
        _hr_reject("input exceeds its original bound")
    digest, chunks, offset = _hr_hashlib.sha256(), [], 0
    while offset < before.st_size:
        _hr_remaining(deadline)
        raw = _hr_os.pread(fd, min(1 << 20, before.st_size - offset), offset)
        if not raw:
            _hr_reject("input truncated during capture")
        offset += len(raw)
        digest.update(raw)
        if retain:
            chunks.append(raw)
    if _hr_os.pread(fd, 1, offset) or _hr_stamp(_hr_os.fstat(fd)) != _hr_stamp(before):
        _hr_reject("input changed during capture")
    return {"bytes": offset, "mode": _hr_stat.S_IMODE(before.st_mode),
            "sha256": digest.hexdigest()}, b"".join(chunks) if retain else None

def _hr_inventory(root, deadline):
    files, directories = [], []
    def visit(fd, prefix):
        _hr_remaining(deadline)
        before = _hr_os.fstat(fd)
        _hr_owned(before, directory=True)
        names = sorted(_hr_os.listdir(fd), key=_hr_os.fsencode)
        if len(names) > 768 or len(directories) >= 768:
            _hr_reject("directory inventory exceeds its original bound")
        directories.append({"path": prefix, "mode": _hr_stat.S_IMODE(before.st_mode)})
        for name in names:
            path = name if not prefix else prefix + "/" + name
            _hr_relative(path)
            info = _hr_os.stat(name, dir_fd=fd, follow_symlinks=False)
            if _hr_stat.S_ISDIR(info.st_mode):
                child = _hr_os.open(name, _hr_os.O_RDONLY | _hr_os.O_DIRECTORY
                                    | _hr_os.O_NOFOLLOW | _hr_os.O_CLOEXEC, dir_fd=fd)
                try:
                    if _hr_stamp(_hr_os.fstat(child)) != _hr_stamp(info):
                        _hr_reject("directory replaced before capture")
                    visit(child, path)
                finally:
                    _hr_os.close(child)
            elif _hr_stat.S_ISREG(info.st_mode):
                if len(files) >= 768:
                    _hr_reject("file inventory exceeds its original bound")
                child = _hr_open(fd, name)
                try:
                    if _hr_stamp(_hr_os.fstat(child)) != _hr_stamp(info):
                        _hr_reject("file replaced before capture")
                    bound = 512 << 20 if name.endswith(".hiapack") else 64 << 20
                    row, _ = _hr_capture(child, bound, deadline)
                finally:
                    _hr_os.close(child)
                files.append({"path": path, **row})
            else:
                _hr_reject("symlink or special object in installation")
        if _hr_stamp(_hr_os.fstat(fd)) != _hr_stamp(before) or names != sorted(_hr_os.listdir(fd), key=_hr_os.fsencode):
            _hr_reject("directory changed during capture")
    visit(root, "")
    return {"files": sorted(files, key=lambda row: row["path"]),
            "directories": sorted(directories, key=lambda row: row["path"])}

def _hr_entry_sections(raw):
    if len(raw) < 184 or len(raw) > 1 << 20 or raw[:8] != b"\x7fELF\x02\x01\x01\x00":
        _hr_reject("bounded native Worker ELF required")
    header = _hr_struct.unpack_from("<HHIQQQIHHHHHH", raw, 16)
    if header != (2, 62, 1, 0x4000b0, 64, 0, 0, 64, 56, 2, 0, 0, 0):
        _hr_reject("native Worker ELF header differs")
    load = _hr_struct.unpack_from("<IIQQQQQQ", raw, 64)
    stack = _hr_struct.unpack_from("<IIQQQQQQ", raw, 120)
    if (load != (1, 5, 0, 0x400000, 0x400000, len(raw), len(raw), 4096)
            or stack != (0x6474e551, 6, 0, 0, 0, 0, 0, 16)):
        _hr_reject("native Worker image is not its complete fixed RX load")
    size, = _hr_struct.unpack_from("<Q", raw, len(raw) - 8)
    if not 104 <= size <= len(raw) - 184:
        _hr_reject("native Worker configuration extent differs")
    config = raw[-8-size:-8]
    if config[:8] != b"HIAWEC01" or _hr_struct.unpack_from("<Q", config, 8)[0] != len(config):
        _hr_reject("native Worker configuration header differs")
    at, parts = 104, []
    for index in range(11):
        offset, = _hr_struct.unpack_from("<Q", config, 16 + 8 * index)
        if offset != at or len(config) - at < 8:
            _hr_reject("native Worker configuration sections differ")
        count, = _hr_struct.unpack_from("<Q", config, at)
        at += 8
        if count > len(config) - at:
            _hr_reject("native Worker configuration truncated")
        parts.append(config[at:at+count])
        at += count
    if at != len(config):
        _hr_reject("native Worker configuration has trailing bytes")
    return config, parts

def _hr_capsule_roots(raw):
    if len(raw) < 56 or raw[:8] != b"HIANCP01":
        _hr_reject("native evaluate-full capsule required")
    _, version, count, dossier, base, docs, artifact = _hr_struct.unpack_from("<8s6Q", raw)
    start = 56 + 48 * count + dossier + base + docs
    if (version != 1 or not 1 <= count <= 768 or start > len(raw)
            or artifact != len(raw) - start or artifact < 88
            or raw[start:start+8] != b"HIARAC01"):
        _hr_reject("native artifact scope differs")
    size, count = _hr_struct.unpack_from("<2Q", raw, start + 72)
    at = start + 88 + size
    if count > 32 or at > len(raw):
        _hr_reject("native artifact roots exceed their original bound")
    roots = []
    for _ in range(count):
        if len(raw) - at < 8:
            _hr_reject("artifact root truncated")
        size, = _hr_struct.unpack_from("<Q", raw, at)
        at += 8
        if size == 0 or size > 4095 or size > len(raw) - at:
            _hr_reject("artifact root extent differs")
        value = raw[at:at+size].decode("utf-8")
        _hr_absolute(value)
        roots.append(value)
        at += size
    if at != len(raw):
        _hr_reject("artifact scope has trailing bytes")
    return roots

def _hr_seal(raw, name="hepta-selected-worker-entry", mode=0o500):
    fd = _hr_os.memfd_create(name,
                             _hr_os.MFD_CLOEXEC | _hr_os.MFD_ALLOW_SEALING)
    try:
        _hr_os.fchmod(fd, mode)
        offset = 0
        while offset < len(raw):
            count = _hr_os.write(fd, raw[offset:])
            if count <= 0:
                _hr_reject("entry image write incomplete")
            offset += count
        seals = (_hr_fcntl.F_SEAL_SEAL | _hr_fcntl.F_SEAL_WRITE
                 | _hr_fcntl.F_SEAL_GROW | _hr_fcntl.F_SEAL_SHRINK)
        _hr_fcntl.fcntl(fd, _hr_fcntl.F_ADD_SEALS, seals)
        if _hr_fcntl.fcntl(fd, _hr_fcntl.F_GET_SEALS) != seals or _hr_os.pread(fd, len(raw) + 1, 0) != raw:
            _hr_reject("entry image seal or full readback differs")
        if _hr_os.lseek(fd, 0, _hr_os.SEEK_SET) != 0:
            _hr_reject("sealed capture position differs")
        return fd
    except BaseException:
        _hr_os.close(fd)
        raise

class HiaCapturedWorkerEntry:
    def __init__(self, image, anchor, stdin, subject_sha256, entry_sha256, stdin_sha256, deadline):
        self.image = image
        self.anchor = anchor
        self.stdin = stdin
        self.stdin_sha256 = stdin_sha256
        self.subject_sha256 = subject_sha256
        self.entry_sha256 = entry_sha256
        self.deadline = deadline
        self._launch_read = self._launch_write = None
        self._launch_owner = self._launch_started = self._launch_boot = None
        self._launch_limit = 4096
        self._launch_unavailable = "not_prepared"

    @property
    def executable(self):
        return "/proc/self/fd/" + str(self.image)

    @property
    def inherited(self):
        return (self.image, self.anchor) + (() if self._launch_write is None
                                           else (self._launch_write,))

    def prepare_launch_diagnostic(self):
        """Allocate one optional, private, nonblocking pre-exec witness pipe.

        Its reader is never passed to the workload. The writer is closed by
        the existing single-threaded preexec callback before the unchanged
        exec operation. Allocation failure only leaves diagnostics unavailable.
        """
        if self._launch_unavailable != "not_prepared":
            return
        try:
            _hr_remaining(self.deadline)
            self._launch_started = _hr_time.monotonic()
            self._launch_owner = _hr_os.getpid()
            boot_fd = _hr_os.open("/proc/sys/kernel/random/boot_id",
                _hr_os.O_RDONLY | _hr_os.O_CLOEXEC | _hr_os.O_NONBLOCK | _hr_os.O_NOFOLLOW)
            try:
                boot = _hr_os.read(boot_fd, 65)
            finally:
                _hr_os.close(boot_fd)
            if len(boot) != 37 or boot[-1:] != b"\n":
                raise ValueError("kernel boot identity unavailable")
            self._launch_boot = boot.decode("ascii").strip()
            self._launch_read, self._launch_write = _hr_os.pipe2(
                _hr_os.O_CLOEXEC | _hr_os.O_NONBLOCK)
            self._launch_limit = min(4096, _hr_os.fpathconf(self._launch_write, "PC_PIPE_BUF"))
            self._launch_unavailable = "child_record_unavailable"
        except Exception:
            self._close_launch_diagnostic()
            self._launch_unavailable = "preparation_unavailable"

    def _close_launch_diagnostic(self):
        for name in ("_launch_read", "_launch_write"):
            fd = getattr(self, name)
            setattr(self, name, None)
            if fd is not None:
                try:
                    _hr_os.close(fd)
                except OSError:
                    pass

    def capture_child_launch_diagnostic(self):
        """Observe this original child's own fixed kernel/FD metadata only.

        No policy, mode, credential, namespace, image byte or exec route is
        changed. Reads and the sole pipe write are bounded and nonblocking;
        there is no child wait, retry or new deadline. Kernel syscall latency
        remains inside the existing outer execution budget.
        """
        writer = self._launch_write
        if writer is None:
            return
        try:
            # Popen temporarily makes pass_fds inheritable. Reinstate CLOEXEC
            # before collecting anything, as well as closing the writer below.
            _hr_fcntl.fcntl(writer, _hr_fcntl.F_SETFD, _hr_fcntl.FD_CLOEXEC)
            def text(path, maximum):
                _hr_remaining(self.deadline)
                fd = _hr_os.open(path, _hr_os.O_RDONLY | _hr_os.O_CLOEXEC
                                  | _hr_os.O_NONBLOCK | _hr_os.O_NOFOLLOW)
                try:
                    raw = bytearray()
                    while len(raw) <= maximum:
                        _hr_remaining(self.deadline)
                        part = _hr_os.read(fd, min(4096, maximum + 1 - len(raw)))
                        if not part:
                            return {"text": raw.decode("utf-8", errors="replace"), "complete": True}
                        raw.extend(part)
                    return {"text": raw[:maximum].decode("utf-8", errors="replace"), "complete": False}
                finally:
                    _hr_os.close(fd)
            def observed(operation):
                _hr_remaining(self.deadline)
                try:
                    return {"status": "observed", "value": operation()}
                except Exception as exc:
                    return {"status": "unavailable", "error_type": type(exc).__name__,
                            "errno": getattr(exc, "errno", None)}
            def file_stat(info):
                return {"device": info.st_dev, "inode": info.st_ino,
                        "uid": info.st_uid, "gid": info.st_gid,
                        "mode": _hr_stat.S_IMODE(info.st_mode), "bytes": info.st_size}
            started = _hr_time.monotonic()
            pid = _hr_os.getpid()
            birth = text("/proc/self/stat", 4096)
            prefix, separator, tail = birth["text"].rpartition(") ")
            if (not birth["complete"] or not separator
                    or prefix.split(" (", 1)[0] != str(pid)):
                raise ValueError("original child birth unavailable")
            ticks = tail.split()[19]
            if not ticks.isascii() or not ticks.isdigit() or int(ticks) <= 0:
                raise ValueError("original child birth unavailable")
            status = text("/proc/self/status", 16384)
            fields = {}
            for line in status["text"].splitlines():
                name, separator, value = line.partition(":")
                if separator and name in ("Uid", "Gid", "NoNewPrivs", "Seccomp"):
                    fields[name] = value.strip()
            record = {
                "schema": "hepta.hia.worker-child-preexec.v1",
                "pid": pid, "parent_pid": _hr_os.getppid(), "start_ticks": ticks,
                "boot_id": text("/proc/sys/kernel/random/boot_id", 64),
                "started_monotonic": started,
                "uid": _hr_os.getuid(), "euid": _hr_os.geteuid(),
                "gid": _hr_os.getgid(), "egid": _hr_os.getegid(),
                "process_status": {"fields": fields, "complete": status["complete"]},
                "image": file_stat(_hr_os.fstat(self.image)),
                "image_descriptor_flags": observed(lambda: _hr_fcntl.fcntl(self.image, _hr_fcntl.F_GETFD)),
                "image_seals": observed(lambda: _hr_fcntl.fcntl(self.image, _hr_fcntl.F_GET_SEALS)),
                "image_filesystem_flags": observed(lambda: _hr_os.fstatvfs(self.image).f_flag),
                "image_path_stat": observed(lambda: file_stat(_hr_os.stat(self.executable))),
                "image_path_link": observed(lambda: _hr_os.readlink(self.executable)),
                "image_path_execute_access": observed(lambda: _hr_os.access(
                    self.executable, _hr_os.X_OK, effective_ids=True)),
                "kernel_context": {name: observed(lambda path=path: text(path, 256))
                    for name, path in (("uid_map", "/proc/self/uid_map"),
                                       ("gid_map", "/proc/self/gid_map"),
                                       ("lsm_current", "/proc/self/attr/current"))},
                "namespaces": {name: observed(lambda name=name:
                    _hr_os.readlink("/proc/self/ns/" + name))
                    for name in ("user", "mnt", "pid", "cgroup")},
            }
            record["finished_monotonic"] = _hr_time.monotonic()
            raw = _hr_encode(record)
            _hr_remaining(self.deadline)
            if len(raw) <= self._launch_limit:
                # <= PIPE_BUF and O_NONBLOCK: one complete record or unavailable.
                _hr_os.write(writer, raw)
        except Exception:
            pass
        finally:
            self._launch_write = None
            try:
                _hr_os.close(writer)
            except OSError:
                pass

    def _child_launch_diagnostic(self, failed_popen):
        result = {"status": "unavailable", "reason": self._launch_unavailable,
                  "diagnostic_only": True, "execution_proved": False,
                  "permission_cause_determined": False,
                  "child_birth_identity_observed": False}
        try:
            if self._launch_read is None:
                return result
            writer, self._launch_write = self._launch_write, None
            if writer is not None:
                _hr_os.close(writer)
            raw = _hr_os.read(self._launch_read, self._launch_limit + 1)
            if not raw or len(raw) > self._launch_limit or _hr_os.read(self._launch_read, 1):
                return result
            record = _hr_json_value(raw)
            image = _hr_os.fstat(self.image)
            if (failed_popen.get("status") != "observed"
                    or failed_popen.get("original_wait_observed") is not True
                    or record.get("schema") != "hepta.hia.worker-child-preexec.v1"
                    or type(record.get("pid")) is not int
                    or record["pid"] != failed_popen.get("child_pid")
                    or record.get("parent_pid") != self._launch_owner
                    or record.get("boot_id") != {"text": self._launch_boot + "\n", "complete": True}
                    or not self._launch_started <= record["started_monotonic"]
                        <= record["finished_monotonic"] <= self.deadline
                    or record["image"]["device"] != image.st_dev
                    or record["image"]["inode"] != image.st_ino
                    or type(record.get("start_ticks")) is not str
                    or not record["start_ticks"].isascii() or not record["start_ticks"].isdigit()
                    or int(record["start_ticks"]) <= 0):
                result["reason"] = "original_failed_child_binding_unavailable"
                return result
            result.update({"status": "observed", "reason": None,
                           "child_birth_identity_observed": True,
                           "record": record, "bytes": len(raw), "sha256": _hr_sha(raw)})
            return result
        except Exception as exc:
            result.update({"reason": "child_record_unavailable",
                           "error_type": type(exc).__name__, "errno": getattr(exc, "errno", None)})
            return result
        finally:
            self._close_launch_diagnostic()

    def launch_diagnostic(self, error):
        """Read bounded supervisor/FD facts after a launch exception, before close.

        This is diagnostic data only. It neither retries execution nor changes
        the selected image, credentials, process policy or original deadline.
        The supervisor context is not an observation of a successful child exec
        or a kernel explanation of which permission check refused the child.
        """
        def observed(operation):
            try:
                return {"status": "observed", "value": operation()}
            except Exception as exc:
                return {"status": "unavailable", "error_type": type(exc).__name__,
                        "errno": getattr(exc, "errno", None)}

        def bounded_text(path, maximum=4096):
            fd = _hr_os.open(path, _hr_os.O_RDONLY | _hr_os.O_CLOEXEC
                             | _hr_os.O_NONBLOCK | _hr_os.O_NOFOLLOW)
            try:
                chunks = []
                count = 0
                while count <= maximum:
                    chunk = _hr_os.read(fd, min(4096, maximum + 1 - count))
                    if not chunk:
                        return {"text": b"".join(chunks).decode("utf-8", errors="replace"),
                                "complete": True}
                    chunks.append(chunk)
                    count += len(chunk)
                raw = b"".join(chunks)
                return {"text": raw[:maximum].decode("utf-8", errors="replace"),
                        "complete": False}
            finally:
                _hr_os.close(fd)

        def image_stat():
            info = _hr_os.fstat(self.image)
            return {"device": info.st_dev, "inode": info.st_ino,
                    "uid": info.st_uid, "gid": info.st_gid,
                    "mode": _hr_stat.S_IMODE(info.st_mode),
                    "regular_file": _hr_stat.S_ISREG(info.st_mode),
                    "bytes": info.st_size}

        def process_status():
            source = bounded_text("/proc/self/status", 16384)
            allowed = {"Uid", "Gid", "NSpid", "NoNewPrivs", "Seccomp", "Seccomp_filters"}
            values = {}
            for line in source["text"].splitlines():
                name, separator, value = line.partition(":")
                if separator and name in allowed:
                    values[name] = value.strip()
            return {"fields": values, "complete": source["complete"]}

        result = {
            "schema": "hepta.hia.worker-launch-diagnostic.v1",
            "scope": "supervisor_launch_failure_before_capture_close",
            "diagnostic_only": True, "execution_proved": False,
            "permission_cause_determined": False,
            "error_type": type(error).__name__, "errno": getattr(error, "errno", None),
            "target": self.executable, "pid": _hr_os.getpid(),
            "uid": _hr_os.getuid(), "euid": _hr_os.geteuid(),
            "gid": _hr_os.getgid(), "egid": _hr_os.getegid(),
            "observed_monotonic": _hr_time.monotonic(),
            "original_deadline_monotonic": self.deadline,
            "image_before": observed(image_stat),
            "image_seals": observed(lambda: _hr_fcntl.fcntl(self.image, _hr_fcntl.F_GET_SEALS)),
            "image_descriptor_flags": observed(lambda: _hr_fcntl.fcntl(self.image, _hr_fcntl.F_GETFD)),
            "image_filesystem_flags": observed(lambda: _hr_os.fstatvfs(self.image).f_flag),
            "image_link": observed(lambda: _hr_os.readlink(self.executable)),
            "process_status": observed(process_status),
        }
        try:
            result["failed_popen"] = _hr_failed_popen_observation(error, self.executable)
        except Exception as exc:
            result["failed_popen"] = {"status": "unavailable",
                "error_type": type(exc).__name__, "errno": getattr(exc, "errno", None),
                "diagnostic_only": True, "execution_proved": False,
                "child_birth_identity_observed": False}
        result["child_preexec"] = self._child_launch_diagnostic(result["failed_popen"])
        # Only fixed kernel metadata paths are read. Never capture environ,
        # command arguments, secret material, arbitrary paths or another process.
        paths = {
            "lsm_current": "/proc/self/attr/current",
            "apparmor_current": "/proc/self/attr/apparmor/current",
            "active_lsms": "/sys/kernel/security/lsm",
            "memfd_noexec": "/proc/sys/vm/memfd_noexec",
            "uid_map": "/proc/self/uid_map",
            "gid_map": "/proc/self/gid_map",
        }
        result["kernel_context"] = {name: observed(lambda path=path: bounded_text(path))
                                    for name, path in paths.items()}
        result["namespaces"] = {
            name: observed(lambda name=name: _hr_os.readlink("/proc/self/ns/" + name))
            for name in ("user", "mnt", "pid", "cgroup")}
        result["image_after"] = observed(image_stat)
        result["sealed_compatibility"] = _hr_sealed_launch_compatibility(result)
        return result

    def close(self):
        self._close_launch_diagnostic()
        for name in ("image", "anchor", "stdin"):
            fd = getattr(self, name)
            if fd is not None:
                setattr(self, name, None)
                _hr_os.close(fd)

def _hr_original_stdin(request, profile, stdin_handle, deadline):
    # START_CODE has already durably staged the exact admitted UTF-8 bytes and
    # removed its inline stdin member. Use that open file, never rebuild input
    # from the decoded Worker JSON or reopen a caller-selected substitute.
    if stdin_handle is None or not hasattr(stdin_handle, "fileno"):
        _hr_reject("original opened stdin is required")
    if "stdin" in request:
        _hr_reject("selected Worker stdin was not durably staged")
    fd = stdin_handle.fileno()
    before = _hr_os.fstat(fd)
    if (not _hr_stat.S_ISREG(before.st_mode)
            or before.st_uid != _hr_os.geteuid() or before.st_nlink != 1
            or _hr_stat.S_IMODE(before.st_mode) != 0o600
            or (_hr_fcntl.fcntl(fd, _hr_fcntl.F_GETFL) & _hr_os.O_ACCMODE) != _hr_os.O_RDONLY
            or _hr_os.lseek(fd, 0, _hr_os.SEEK_CUR) != 0):
        _hr_reject("original stdin descriptor identity or initial position differs")
    job_dir = request.get("job_dir")
    _hr_absolute(job_dir)
    if request.get("stdin_path") != job_dir + "/stdin.bin":
        _hr_reject("original staged stdin locator differs")
    try:
        _hr_remaining(deadline)
        with _hr_root(job_dir) as root:
            named = _hr_open(root, "stdin.bin")
            try:
                if _hr_stamp(_hr_os.fstat(named)) != _hr_stamp(before):
                    _hr_reject("opened stdin is not the original staged file")
                _, raw = _hr_capture(fd, 512 << 10, deadline, True)
                if (not raw or _hr_stamp(_hr_os.fstat(named)) != _hr_stamp(before)
                        or _hr_os.lseek(fd, 0, _hr_os.SEEK_CUR) != 0):
                    _hr_reject("original stdin changed during capture")
            finally:
                _hr_os.close(named)
        # This is a verification projection of jobs::RequestBinding, including
        # its original string whitespace and LF. The child consumes a sealed
        # copy of raw; these decoded/encoded verification bytes never replace it.
        original_text = raw.decode("utf-8")
        binding = {name: request[name] for name in (
            "args", "cpu_quota_percent", "cwd", "env", "executable",
            "memory_max_bytes", "nice", "timeout_seconds")}
        binding["host"] = profile["host"]
        binding["stdin"] = original_text
        _hr_pin(request.get("request_digest"))
        if _hr_sha(_hr_encode(binding)) != request["request_digest"]:
            _hr_reject("original process request digest differs")
        _hr_remaining(deadline)
        return raw
    finally:
        # pread does not advance the descriptor. Explicitly restore/check the
        # exact origin of the original handle. Popen will receive a sealed
        # copy of raw rather than this mutable staging file.
        if stdin_handle.seek(0, _hr_os.SEEK_SET) != 0:
            _hr_reject("original stdin position could not be restored")

def prepare_hia_worker_entry(request, environment, stdin_handle=None):
    selection = request.get("hia_worker_release")
    if selection is None:
        return None
    started = _hr_time.monotonic()
    timeout = request.get("timeout_seconds")
    if type(timeout) is not int or not 0 < timeout <= 86400:
        _hr_reject("original finite job deadline required")
    deadline = started + timeout
    if request.get("platform") != "linux" or request.get("execution_mode") != "operator":
        _hr_reject("this lane does not provide selected Worker image capture")
    _hr_keys(selection, ("subject_json", "subject_sha256", "profile_json"))
    raw = selection["subject_json"].encode("utf-8")
    _hr_pin(selection["subject_sha256"])
    if not 0 < len(raw) <= 1 << 20 or _hr_sha(raw) != selection["subject_sha256"]:
        _hr_reject("subject bytes differ from their exact operator identity")
    subject = _hr_json_value(raw)
    if _hr_encode(subject, True) != raw:
        _hr_reject("subject is not canonical")
    _hr_keys(subject, ("schema", "profile", "selection_kind", "collection", "worker",
                       "identity", "artifact_roots", "profile_overrides",
                       "installation_receipt", "native_read_only_observations"))
    if (subject["schema"] != "hepta.hia.worker-release-subject.v1"
            or subject["profile"] != "linux-x86_64-native-worker-operator-snapshot-v1"
            or subject["selection_kind"] != "operator-pinned-manifest-v1"):
        _hr_reject("unsupported subject")
    profile_raw = selection["profile_json"].encode("utf-8")
    profile = _hr_json_value(profile_raw)
    if _hr_encode(profile) != profile_raw or profile.get("worker_release_sha256") != selection["subject_sha256"]:
        _hr_reject("frozen original profile differs from subject")
    original_stdin = _hr_original_stdin(request, profile, stdin_handle, deadline)
    worker = _hr_json_value(original_stdin)
    if (worker.get("schema") != "hia-agent-worker-request-v1"
            or worker.get("profile_sha256") != _hr_sha(profile_raw)
            or worker.get("catalog_sha256") != subject["identity"]["catalog_sha256"]):
        _hr_reject("original worker request profile binding differs")
    body = {name: worker[name] for name in ("schema", "tool", "arguments",
                                           "profile_sha256", "catalog_sha256")}
    if worker.get("request_sha256") != _hr_sha(_hr_encode(body)):
        _hr_reject("original worker request digest differs")
    overrides = subject["profile_overrides"]
    if any(profile.get(name) != value for name, value in overrides.items()):
        _hr_reject("selected profile does not match its pinned Worker")
    if profile.get("artifact_roots", []) != subject["artifact_roots"]:
        _hr_reject("selected artifact scope differs")
    args = ["-B", "-E", "-s", "-m", "hepta.hia_agent_worker",
            "--state-root", profile["state_root"],
            "--expected-worker-sha256", profile["worker_sha256"],
            "--expected-backend-sha256", profile["backend_sha256"],
            "--expected-catalog-sha256", profile["catalog_sha256"]]
    for root in subject["artifact_roots"]:
        args.extend(("--artifact-root", root))
    args.extend(("--native-helpers-manifest", profile["native_helpers_manifest"],
                 "--expected-native-helpers-sha256", profile["native_helpers_sha256"],
                 "--request-json-stdin"))
    if request.get("executable") != overrides["python_executable"] or request.get("args") != args:
        _hr_reject("selected native Worker argv differs from its fixed original profile")
    installed = subject["worker"]
    inventory = installed["inventory"]
    if _hr_sha(_hr_encode(inventory, True)) != installed["inventory_sha256"]:
        _hr_reject("complete inventory identity differs")
    root_path = installed["installation_root"]
    if request["executable"] != root_path + "/hia-agent-worker":
        _hr_reject("entry locator differs")
    anchor = image = stdin_image = None
    try:
        with _hr_root(root_path) as root:
            before = _hr_inventory(root, deadline)
            if before != inventory:
                _hr_reject("actual complete installation differs from admitted inventory")
            table = {row["path"]: row for row in inventory["files"]}
            captures = {}
            for key, name, maximum in (
                    ("entry", "hia-agent-worker", 1 << 20),
                    ("profile", "worker.json", 1 << 20),
                    ("descriptor", "evaluate-full-worker.json", 1 << 20),
                    ("capsule", "evaluate-full-worker-capsule.bin", 2 << 20),
                    ("launcher", "store/" + subject["collection"]["sha256"] + "/hia-agent-evaluate-full-launcher", 1 << 20)):
                selected = installed[key]
                if selected["path"] != name or selected != table.get(name):
                    _hr_reject("critical file is not in complete inventory")
                fd = _hr_open(root, name)
                try:
                    if key == "entry" and _hr_os.fstat(fd).st_nlink != 1:
                        _hr_reject("ordinary entry anchor must have one link")
                    row, data = _hr_capture(fd, maximum, deadline, True)
                    if {"path": name, **row} != selected or not data:
                        _hr_reject("critical captured file differs")
                    captures[key] = data
                    if key == "entry":
                        anchor, fd = fd, None
                finally:
                    if fd is not None:
                        _hr_os.close(fd)
            configuration, sections = _hr_entry_sections(captures["entry"])
            release = "store/" + subject["collection"]["sha256"]
            if (_hr_sha(configuration) != installed["entry_configuration_sha256"]
                    or sections[0] != b"worker.json\0" or sections[1] != captures["profile"]
                    or sections[2] != release.encode("ascii") + b"\0"
                    or sections[3] != b"evaluate-full-worker-capsule.bin\0" + installed["capsule"]["sha256"].encode("ascii") + b"\0"
                    or sections[4] != captures["launcher"]
                    or _hr_json_value(sections[5]) != subject["identity"]
                    or _hr_capsule_roots(captures["capsule"]) != subject["artifact_roots"]):
                _hr_reject("entry closure differs from immutable Worker subject")
            if _hr_inventory(root, deadline) != inventory or _hr_capture(anchor, 1 << 20, deadline, True)[1] != captures["entry"]:
                _hr_reject("installed Worker changed before execution")
            image = _hr_seal(captures["entry"])
            # A path/descriptor alone cannot freeze mutable file contents. The
            # exact verified input snapshot, not a JSON reserialization, is the
            # sole child stdin; parent/child no longer consult the staged file.
            stdin_image = _hr_seal(original_stdin, "hepta-selected-worker-stdin", 0o400)
        _hr_remaining(deadline)
        environment["HEPTA_RUNTIME_WORKER_ENTRY_FD"] = str(anchor)
        result = HiaCapturedWorkerEntry(image, anchor, stdin_image, selection["subject_sha256"],
                                       installed["entry"]["sha256"], _hr_sha(original_stdin), deadline)
        image = anchor = stdin_image = None
        return result
    finally:
        for fd in (image, anchor, stdin_image):
            if fd is not None:
                _hr_os.close(fd)
