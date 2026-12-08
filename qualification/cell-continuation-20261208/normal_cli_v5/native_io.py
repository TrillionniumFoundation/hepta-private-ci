"""Original native command transport; importing this module executes no command."""
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import subprocess
import time


def require(condition, message):
    if not condition:
        raise ValueError(message)


def object_pairs(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, "duplicate JSON key: " + key)
        value[key] = item
    return value


def parse(raw):
    return json.loads(raw, object_pairs_hook=object_pairs,
                      parse_constant=lambda value: require(False, "nonfinite JSON: " + value))


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        require(stream.write(raw) == len(raw), "complete create-only write")
        stream.flush()
        os.fsync(stream.fileno())


def directory_sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read_regular(path, cap):
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = fd_identity(stream.fileno())
        require(stat.S_ISREG(before[2]) and before[3] <= cap, "bounded regular original: " + str(path))
        raw = stream.read(cap + 1)
        after = fd_identity(stream.fileno())
    require(len(raw) <= cap and before == after, "original changed while reading: " + str(path))
    return raw


def read_pinned(path, expected, cap):
    raw = read_regular(path, cap)
    require(digest(raw) == expected, "exact frozen bytes: " + str(path))
    return raw


def fd_identity(fd):
    value = os.fstat(fd)
    return [value.st_dev, value.st_ino, value.st_mode, value.st_size,
            value.st_mtime_ns, value.st_ctime_ns]


class NativeExecution:
    """One retained actual executable FD, never a path reopened per command."""

    def __init__(self, pin, config_sha256):
        self.fd = None
        self.commands = []
        self.pin = pin
        require(pin["schema"] == "hepta.normal-learned-native-execution-pin.v1", "explicit execution pin")
        require(pin["config_sha256"] == config_sha256, "execution pin binds full new config")
        source = pin["compiled_source_commit"]
        require(len(source) == 40 and all(c in "0123456789abcdef" for c in source), "complete source commit")
        gate = pin["gate"]
        gate_root = Path(gate["directory"])
        require(gate_root.is_absolute(), "absolute original gate root")
        result = parse(read_pinned(gate_root / "RESULT.json", gate["result_sha256"], 4 * 1024 * 1024))
        postfix = parse(read_pinned(gate_root / "POSTFIX-RESULT.json", gate["postfix_result_sha256"], 4 * 1024 * 1024))
        require(result["result"] == "TEST_PASS_POSTFIX_PENDING"
                and result["intent"]["source_commit"] == source
                and result["source_unchanged"] is True, "actual exact-source test gate")
        if "old_source_unchanged" in result:
            require(result["old_source_unchanged"] is True, "previous source epoch unchanged")
        passes = gate["required_passes"]
        require({"core", "cli"} <= set(passes), "actual core and CLI gates required")
        for name, count in passes.items():
            require(type(count) is int and count > 0, "explicit nonzero actual gate count")
            require(result[name]["returncode"] == 0 and result[name]["executed_tests"] == count,
                    "original exact gate count: " + name)
        require(postfix["compiled_source_commit"] == source
                and all(postfix[name]["returncode"] == 0 for name in ["build", "fix", "fmt"])
                and postfix["tests_after_fix_or_fmt"] == 0
                and postfix["actual_binary_unchanged"] is True, "completed original build/fix/fmt")
        binary = pin["native_binary"]
        self.binary = Path(binary["path"])
        require(self.binary.is_absolute(), "absolute actual binary")
        require(postfix["actual_binary_after_fix"]["sha256"] == binary["sha256"], "built binary pin")
        started = time.perf_counter_ns()
        self.fd = os.open(self.binary, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            self.identity = fd_identity(self.fd)
            require(stat.S_ISREG(self.identity[2]), "actual regular native executable")
            with os.fdopen(os.dup(self.fd), "rb") as stream:
                actual = hashlib.file_digest(stream, "sha256").hexdigest()
            require(fd_identity(self.fd) == self.identity and actual == binary["sha256"], "whole retained native executable")
            self.original = {"path": str(self.binary), "bytes": self.identity[3], "sha256": actual,
                             "retained_fd_metadata": self.identity, "compiled_source_commit": source,
                             "whole_hash_ns": time.perf_counter_ns() - started,
                             "execution": "same retained descriptor passed to all five native CLI children"}
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def run(self, root, name, request):
        require(self.fd is not None and fd_identity(self.fd) == self.identity, "actual executable identity before command")
        raw = encode(request)
        request_path, receipt_path = root / (name + "-REQUEST.json"), root / (name + "-RECEIPT.json")
        save(request_path, raw)
        argv = [str(self.binary), str(request_path), digest(raw), str(receipt_path)]
        intent = {"name": name, "argv": argv, "request_bytes": len(raw), "request_sha256": digest(raw),
                  "retry_authorized": False, "actual_binary_sha256": self.original["sha256"]}
        save(root / (name + "-INTENT.json"), encode(intent))
        directory_sync(root)
        started, before = time.perf_counter_ns(), resource.getrusage(resource.RUSAGE_CHILDREN)
        original = {**intent, "state": "SPAWN_NOT_YET_RETURNED", "pid": None}
        self.commands.append(original)
        archive_errors = []
        stdout_path, stderr_path = root / (name + "-STDOUT.bin"), root / (name + "-STDERR.bin")
        with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
            child = subprocess.Popen(argv, executable=f"/proc/self/fd/{self.fd}", pass_fds=(self.fd,),
                                     stdout=stdout, stderr=stderr)
            original.update({"pid": child.pid, "state": "STARTED_TERMINAL_NOT_YET_OBSERVED"})
            try:
                save(root / (name + "-STARTED.json"), encode(original))
                directory_sync(root)
            except Exception as error:
                archive_errors.append({"phase": "STARTED archive", "error": repr(error)})
            # A failed archive cannot abandon the same already running child.
            code = child.wait()
            for stream in [stdout, stderr]:
                try:
                    stream.flush()
                    os.fsync(stream.fileno())
                except Exception as error:
                    archive_errors.append({"phase": "original stream fsync", "error": repr(error)})
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        status = {"success": code == 0, "exit_code": code, "pid": child.pid,
                  "wall_ns": time.perf_counter_ns() - started,
                  "waited_child_user_seconds": after.ru_utime - before.ru_utime,
                  "waited_child_system_seconds": after.ru_stime - before.ru_stime,
                  "receipt_present": receipt_path.is_file(), "archive_errors": archive_errors,
                  "retry_authorized": False}
        original.update({"state": "TERMINAL_OBSERVED", "status": status})
        # Read every available actual return before judging a nonzero exit.
        parsed, receipt_error = None, None
        try:
            receipt_bytes = read_regular(receipt_path, 16 * 1024 * 1024)
            status["receipt_sha256"] = digest(receipt_bytes)
            parsed = parse(receipt_bytes)
            require(parsed["request_sha256"] == digest(raw), "returned exact request identity")
            require(parse(read_regular(stdout_path, 16 * 1024 * 1024)) == parsed, "original CLI stdout and receipt agree")
        except Exception as error:
            receipt_error = repr(error)
        status["receipt_read_error"] = receipt_error
        try:
            save(root / (name + "-STATUS.json"), encode(status))
            directory_sync(root)
        except Exception as error:
            archive_errors.append({"phase": "terminal status archive", "error": repr(error)})
        print(json.dumps({"phase": name, **status}), flush=True)
        require(fd_identity(self.fd) == self.identity, "retained binary changed; actual return preserved")
        require(not archive_errors and receipt_error is None, "original terminal/receipt archive unavailable; no retry")
        require(code == 0, "actual " + name + " failed; partial costs and originals retained")
        return parsed
