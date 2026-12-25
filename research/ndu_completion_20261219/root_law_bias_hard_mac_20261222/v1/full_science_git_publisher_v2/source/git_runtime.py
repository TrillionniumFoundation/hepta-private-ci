"""Bounded ordinary Git processes; no model, LP, cloud, or HIA invocation."""
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import stat
import subprocess
import time

GIB = 1 << 30
CONTROL_CAP = 16 << 20


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True) + "\n").encode("ascii")


def stamp(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_nlink,
            st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def write_new(path, data, mode=0o600):
    path = Path(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read_regular(path, cap):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, "real_input_path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 <= before.st_size <= cap,
                "bounded_regular_input")
        data = stream.read(cap + 1)
        require(len(data) == before.st_size and stamp(os.fstat(stream.fileno())) == stamp(before),
                "stable_complete_input")
    require(stamp(path.lstat()) == stamp(before), "input_path_identity")
    return data, stamp(before)


def pin_read(path, pin, io, key="metadata_read"):
    require(type(pin["bytes"]) is int and pin["bytes"] <= 2 << 20, "metadata_bound")
    data, identity = read_regular(path, pin["bytes"])
    io[key] = io.get(key, 0) + len(data)
    require(len(data) == pin["bytes"] and hashlib.sha256(data).hexdigest() == pin["sha256"],
            "input_pin")
    return data, identity


def owned_descendants(leader):
    found = []
    for item in os.scandir("/proc"):
        if not item.name.isdigit() or int(item.name) == leader:
            continue
        try:
            data = Path(item.path, "stat").read_text("ascii")
            fields = data[data.rfind(")") + 2:].split()
            if int(fields[2]) == leader and int(fields[3]) == leader:
                found.append(int(item.name))
        except (FileNotFoundError, ProcessLookupError):
            pass
    return sorted(found)


class Runtime:
    def __init__(self, config, mode, expected, started_ns, cpu_started_ns, source_admission):
        require(__debug__, "optimized_python_forbidden")
        require(mode in ("publish", "verify") and re.fullmatch("[0-9a-f]{40}", expected),
                "mode_and_expected_head")
        self.config, self.mode, self.expected = config, mode, expected
        self.started_ns, self.cpu_started_ns = started_ns, cpu_started_ns
        self.deadline_ns = started_ns + config["caps"]["cooperative_seconds"] * 10**9
        self.root = Path(config["owned_roots"][mode])
        require(self.root.parent.resolve(strict=True) == self.root.parent, "real_owned_parent")
        require(not self.root.exists() and not self.root.is_symlink(), "create_only_owned_root")
        require(shutil.disk_usage(self.root.parent).free >= config["caps"]["start_free_bytes"][mode],
                "start_free_space")
        self.root.mkdir(mode=0o700)
        self.repo = self.root / "repo.git"
        self.logs, self.hooks = self.root / "commands", self.root / "hooks"
        for path in (self.logs, self.hooks, self.root / "tmp", self.root / "empty-template"):
            path.mkdir(mode=0o700)
        _, old_hard = resource.getrlimit(resource.RLIMIT_FSIZE)
        hard = config["caps"]["single_file_bytes"]
        require(old_hard == resource.RLIM_INFINITY or old_hard >= hard, "inherited_fsize_limit")
        resource.setrlimit(resource.RLIMIT_FSIZE, (hard, hard))
        self.io = {"source_bootstrap_read": source_admission, "metadata_read": 0,
                   "source_content_read": 0, "remote_spool_read": 0,
                   "command_stdin_bytes": 0, "command_stdout_bytes": 0,
                   "command_stderr_bytes": 0}
        self.sequence, self.commands = 0, []
        self.push_started, self.push_confirmed = False, False
        self.source_freeze = None
        self.env = os.environ.copy()
        for key in list(self.env):
            if (key.startswith("GIT_CONFIG_") or key.startswith("GIT_TRACE")
                    or key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE",
                               "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
                               "GIT_SHALLOW_FILE", "GIT_REPLACE_REF_BASE", "GIT_NAMESPACE",
                               "GIT_SSL_NO_VERIFY", "GIT_EXEC_PATH", "GIT_ATTR_SOURCE")):
                self.env.pop(key)
        self.env.update(GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0",
                        GIT_TRACE="0", GIT_TRACE_PACKET="0", GIT_TRACE_CURL="0",
                        GIT_CURL_VERBOSE="0", GIT_NO_REPLACE_OBJECTS="1",
                        GIT_INDEX_FILE=str(self.root / "index"), LC_ALL="C",
                        TMPDIR=str(self.root / "tmp"), TMP=str(self.root / "tmp"),
                        TEMP=str(self.root / "tmp"))
        self.git_options = ["-c", "core.hooksPath=" + str(self.hooks),
            "-c", "core.fsmonitor=false", "-c", "core.compression=1",
            "-c", "gc.auto=0", "-c", "maintenance.auto=false",
            "-c", "fetch.writeCommitGraph=false", "-c", "pack.threads=1",
            "-c", "pack.window=0", "-c", "pack.deltaCacheSize=0",
            "-c", "pack.windowMemory=67108864", "-c", "pack.compression=1",
            "-c", "pack.writeReverseIndex=false", "-c", "http.postBuffer=1048576",
            "-c", "protocol.allow=never", "-c", "protocol.https.allow=always",
            "-c", "http.sslVerify=true"]
        self.last_sweep = 0
        self.usage = {"files": 0, "logical_bytes": 0, "allocated_bytes": 0}
        self.dump("START.json", {"schema": "hepta.S3.git-stage.start.v1",
                  "mode": mode, "expected_head": expected, "caps": config["caps"],
                  "source_bootstrap_bytes": source_admission})

    def dump(self, name, value):
        write_new(self.root / name, encoded(value))

    def check(self, sweep=False):
        require(time.monotonic_ns() < self.deadline_ns, "cooperative_wall_cap")
        require(shutil.disk_usage(self.root).free >= self.config["caps"]["keep_free_bytes"],
                "keep_free_space")
        now = time.monotonic()
        if not sweep and now - self.last_sweep < 5:
            return
        count = logical = allocated = 0
        for base, dirs, names in os.walk(self.root, followlinks=False):
            for name in dirs + names:
                try:
                    st = Path(base, name).lstat()
                except FileNotFoundError:
                    continue
                require(not stat.S_ISLNK(st.st_mode), "owned_tree_symlink")
                if stat.S_ISREG(st.st_mode):
                    count += 1
                    logical += st.st_size
                    allocated += st.st_blocks * 512
        require(count <= self.config["caps"]["owned_file_count"], "owned_file_count_cap")
        require(logical <= self.config["caps"]["owned_logical_bytes"], "owned_directory_cap")
        self.usage = {"files": count, "logical_bytes": logical, "allocated_bytes": allocated}
        self.last_sweep = now

    def run(self, arguments, data=b"", timeout=120, stdout_cap=CONTROL_CAP,
            binary=False, extra_env=None, allowed=(0,)):
        self.check()
        require(type(data) is bytes and len(data) <= CONTROL_CAP, "stdin_control_bound")
        self.sequence += 1
        stem = self.logs / ("%04d" % self.sequence)
        request_path, out_path, err_path = (Path(str(stem) + x) for x in
                                          (".request.json", ".stdout.bin", ".stderr.bin"))
        in_path = Path(str(stem) + ".stdin.bin")
        write_new(in_path, data)
        request = {"argv": arguments, "stdin_bytes": len(data),
                   "stdin_sha256": hashlib.sha256(data).hexdigest(),
                   "timeout_seconds": timeout, "stdout_cap": stdout_cap,
                   "stderr_cap": CONTROL_CAP, "binary_stdout": binary}
        write_new(request_path, encoded(request))
        self.io["command_stdin_bytes"] += len(data)
        env = self.env.copy()
        if extra_env:
            env.update(extra_env)
        started, cpu_start = time.monotonic_ns(), time.process_time_ns()
        end_ns = min(self.deadline_ns, started + timeout * 10**9)
        proc, failure, descendants, exit_code = None, None, [], None
        with in_path.open("rb") as src, out_path.open("xb") as out, err_path.open("xb") as err:
            try:
                proc = subprocess.Popen(arguments, stdin=src, stdout=out, stderr=err,
                                        cwd=self.root, env=env, start_new_session=True)
                require(os.getpgid(proc.pid) == proc.pid and os.getsid(proc.pid) == proc.pid,
                        "owned_git_group")
                while True:
                    require(time.monotonic_ns() < end_ns, "git_command_wall_cap")
                    require(out_path.stat().st_size <= stdout_cap and
                            err_path.stat().st_size <= CONTROL_CAP, "git_output_cap")
                    self.check()
                    exited = os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
                    if exited is not None:
                        descendants = owned_descendants(proc.pid)
                        require(not descendants, "unexpected_owned_git_descendants")
                        break
                    time.sleep(0.1)
            except BaseException as exc:
                failure = {"type": type(exc).__name__, "message": str(exc)}
                if proc is not None:
                    try:
                        os.killpg(proc.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                    settle = time.monotonic() + 3
                    while time.monotonic() < settle:
                        exited = os.waitid(os.P_PID, proc.pid,
                                           os.WEXITED | os.WNOHANG | os.WNOWAIT)
                        if exited is not None and not owned_descendants(proc.pid):
                            break
                        time.sleep(0.1)
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
            finally:
                if proc is not None:
                    exit_code = proc.wait(timeout=10)
                for stream in (out, err):
                    stream.flush()
                    os.fsync(stream.fileno())
        out_size, err_size = out_path.stat().st_size, err_path.stat().st_size
        self.io["command_stdout_bytes"] += out_size
        self.io["command_stderr_bytes"] += err_size
        record = {"index": self.sequence, "exit_code": exit_code,
                  "wall_ns": time.monotonic_ns() - started,
                  "parent_cpu_ns": time.process_time_ns() - cpu_start,
                  "stdout_bytes": out_size, "stderr_bytes": err_size,
                  "stdout_closed": True, "stderr_closed": True,
                  "failure": failure, "unexpected_descendants": descendants,
                  "stdout": out_path.name, "stderr": err_path.name}
        write_new(Path(str(stem) + ".result.json"), encoded(record))
        self.commands.append(record)
        require(failure is None and exit_code in allowed, "git_command_failed:%04d" % self.sequence)
        require(out_size <= stdout_cap and err_size <= CONTROL_CAP, "final_git_output_cap")
        self.check()
        if binary:
            return out_path, record
        contents = out_path.read_bytes()
        self.io["control_stdout_read"] = self.io.get("control_stdout_read", 0) + len(contents)
        return contents

    def git(self, *args, **kwargs):
        return self.run(["/usr/bin/git"] + self.git_options +
                        ["--git-dir=" + str(self.repo)] + list(args), **kwargs)

    def finish(self, body, failure=None):
        child = resource.getrusage(resource.RUSAGE_CHILDREN)
        result = {"schema": "hepta.S3.git-stage.result.v1", "complete": failure is None,
                  "mode": self.mode, "expected_head": self.expected,
                  "source_freeze_sha256": self.source_freeze, "failure": failure,
                  "push_started": self.push_started, "push_confirmed": self.push_confirmed,
                  "remote_effect_unknown": self.push_started and not self.push_confirmed,
                  "logical_io": self.io, "owned_usage_last_observation": self.usage,
                  "wall_ns": time.monotonic_ns() - self.started_ns,
                  "parent_cpu_ns": time.process_time_ns() - self.cpu_started_ns,
                  "reaped_children_user_seconds": child.ru_utime,
                  "reaped_children_system_seconds": child.ru_stime,
                  "git_internal_IO_not_measured": True, "requires_external_H_receipt": True,
                  "logical_IO_scope": "completed controlled Python reads and command stream sizes; not kernel IO",
                  "commands": self.commands,
                  "new_model_calls": 0, "new_LP_solves": 0, "details": body}
        self.dump("RESULT.json", result)
        return result
