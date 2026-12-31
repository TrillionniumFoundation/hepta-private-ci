"""Evidence and process ownership for the fixed Cauchy qualification."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import time


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def serialized(value):
    if isinstance(value, bytes):
        return {"bytes_hex": value.hex()}
    if isinstance(value, dict):
        return {key: serialized(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [serialized(item) for item in value]
    return value


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(serialized(value), indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def usage():
    own = resource.getrusage(resource.RUSAGE_SELF)
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    return {"self_cpu_seconds": own.ru_utime + own.ru_stime,
            "child_cpu_seconds": child.ru_utime + child.ru_stime,
            "wall_ns": time.perf_counter_ns()}


def elapsed(before):
    return {key: value - before[key] for key, value in usage().items()}


class Evidence:
    def __init__(self, output):
        self.root = output.resolve()
        self.root.mkdir(parents=True, exist_ok=False)
        (self.root / "logs").mkdir()
        self.commands = []

    def command(self, name, argv, cwd, timeout=1200):
        before = usage()
        record = {"name": name, "argv": list(map(str, argv)), "cwd": str(cwd),
                  "timeout_seconds": timeout, "status": "not_started"}
        process = None
        try:
            with (self.root / "logs" / (name + ".log")).open("xb") as stream:
                process = subprocess.Popen(record["argv"], cwd=cwd, stdout=stream,
                    stderr=subprocess.STDOUT, start_new_session=True)
                record["pid"] = process.pid
                try:
                    record["returncode"] = process.wait(timeout=timeout)
                except BaseException as error:
                    record["wait_error"] = repr(error)
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    try:
                        process.wait(timeout=5)
                    except BaseException as cleanup_error:
                        record["cleanup_error"] = repr(cleanup_error)
                    raise
            record["status"] = "completed"
            if record["returncode"]:
                raise RuntimeError("command failed: " + name)
            return (self.root / "logs" / (name + ".log")).read_bytes()
        except BaseException as error:
            record.update(status="failed", error=repr(error))
            if process is not None:
                record["returncode"] = process.returncode
            raise
        finally:
            record.update(elapsed(before))
            self.commands.append(record)
            save(self.root / "logs" / (name + ".json"), record)
            print(json.dumps(record), flush=True)

    def finalize(self):
        save(self.root / "COMMANDS.json", self.commands)
        files = {}
        for path in sorted(self.root.rglob("*")):
            relative = path.relative_to(self.root)
            if path.is_file() and "upstream" not in relative.parts:
                raw = path.read_bytes()
                files[relative.as_posix()] = {"bytes": len(raw), "sha256": sha(raw)}
        save(self.root / "MANIFEST.json", {"files": files})


def checked_head(evidence, name, repository, expected):
    observed = evidence.command(name + "-head", ["git", "rev-parse", "HEAD"], repository)
    if observed.decode().strip() != expected:
        raise ValueError(name + " source commit")
    evidence.command(name + "-clean", ["git", "diff", "--exit-code"], repository)
    evidence.command(name + "-index-clean", ["git", "diff", "--cached", "--exit-code"], repository)
    untracked = evidence.command(name + "-untracked",
        ["git", "ls-files", "--others", "--exclude-standard"], repository)
    if untracked.strip():
        raise ValueError(name + " has untracked source")
    return evidence.command(name + "-tree", ["git", "rev-parse", "HEAD^{tree}"], repository).decode().strip()
