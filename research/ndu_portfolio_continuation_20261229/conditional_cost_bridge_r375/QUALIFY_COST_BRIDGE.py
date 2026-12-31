"""Bounded single entry. SOURCE_ONLY until Root authorizes this new menu."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys

FILES = (
    "QUALIFY_COST_BRIDGE.py", "source/conditional_cost.py", "source/cost_cases.py",
    "source/qualify_cost.py", "source/enclosure/__init__.py",
    "source/enclosure/arithmetic.py", "source/quantile_score/__init__.py",
    "source/quantile_score/exact.py", "source/quantile_score/law.py",
)
CAPS = {"START.json": 16384, "TRACE.jsonl": 2 << 20, "RESULT.json": 1 << 20,
        "FINAL.json": 65536, "STDOUT_FAILURE.json": 8192}


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def metadata(info):
    return [info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid,
            info.st_nlink, info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def describe(phase, exc):
    row = {"phase": phase, "type": type(exc).__name__, "message": None,
           "formatting_error_type": None}
    try:
        row["message"] = str(exc)[:2048]
    except BaseException as formatting:
        row["formatting_error_type"] = type(formatting).__name__
    return row


class Errors:
    def __init__(self):
        self.primary = None
        self.cleanup = []

    def capture(self, phase, exc):
        if self.primary is None:
            self.primary = (phase, exc)
        elif self.primary[1] is not exc and all(e is not exc for _, e in self.cleanup):
            self.cleanup.append((phase, exc))

    def wire(self):
        return {"primary": None if self.primary is None else describe(*self.primary),
                "cleanup": [describe(p, e) for p, e in self.cleanup]}


def write_all(fd, raw, progress):
    while progress["offset"] < len(raw):
        offset = progress["offset"]
        wrote = os.write(fd, raw[offset:])
        if type(wrote) is not int or not 0 < wrote <= len(raw) - offset:
            raise OSError("invalid write count")
        progress["offset"] += wrote


def read_fixed(path, cap, errors, phase):
    fd, primary, raw, record = None, None, None, None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= cap:
            raise ValueError("bounded regular source required")
        pieces, size = [], 0
        while True:
            part = os.read(fd, min(65536, cap + 1 - size))
            if not part:
                break
            pieces.append(part); size += len(part)
            if size > cap:
                raise ValueError("read cap")
        raw = b"".join(pieces)
        after = os.fstat(fd)
        if metadata(before) != metadata(after) or len(raw) != before.st_size:
            raise ValueError("source changed while reading")
        record = {**pin(raw), "metadata": metadata(after)}
    except BaseException as exc:
        primary = exc
        errors.capture(phase, exc)
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as exc:
                errors.capture(phase + ".close", exc)
                if primary is None:
                    primary = exc
    if primary is not None:
        raise primary
    return raw, record


def save(directory, name, raw, errors):
    record = {"path": name, **pin(raw), "written_bytes": 0,
              "readback_matches": False, "close_returned": False}
    fd = None
    try:
        if len(raw) > CAPS[name]:
            raise ValueError("artifact cap: " + name)
        fd = os.open(directory / name, os.O_RDWR | os.O_CREAT | os.O_EXCL
                     | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        progress = {"offset": 0}
        try:
            write_all(fd, raw, progress)
        finally:
            record["written_bytes"] = progress["offset"]
        os.fsync(fd)
        os.lseek(fd, 0, os.SEEK_SET)
        pieces, count = [], 0
        while count <= len(raw):
            part = os.read(fd, min(65536, len(raw) + 1 - count))
            if not part:
                break
            pieces.append(part); count += len(part)
        if b"".join(pieces) != raw:
            raise ValueError("artifact same-fd readback")
        record["readback_matches"] = True
    except BaseException as exc:
        errors.capture("save." + name, exc)
    finally:
        if fd is not None:
            try:
                os.close(fd)
                record["close_returned"] = True
            except BaseException as exc:
                errors.capture("save." + name + ".close", exc)
    return record


class Trace:
    def __init__(self, directory):
        self.offset = 0
        self.lines = 0
        self.fd = os.open(directory / "TRACE.jsonl",
                          os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                          0o600)

    def emit(self, value):
        raw = encoded(value)
        if self.offset + len(raw) > CAPS["TRACE.jsonl"]:
            raise ValueError("trace cap before write")
        progress = {"offset": 0}
        try:
            write_all(self.fd, raw, progress)
            os.fsync(self.fd)
            self.lines += 1
        finally:
            self.offset += progress["offset"]

    def close(self, errors):
        fd, self.fd = self.fd, None
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as exc:
                errors.capture("trace.close", exc)


def lower_limits():
    result = {}
    for key, kind, ceiling in (
            ("cpu", resource.RLIMIT_CPU, (50, 55)),
            ("as", resource.RLIMIT_AS, (256 << 20, 256 << 20)),
            ("fsize", resource.RLIMIT_FSIZE, (4 << 20, 4 << 20)),
            ("nofile", resource.RLIMIT_NOFILE, (64, 64))):
        old = resource.getrlimit(kind)
        target = tuple(c if v == resource.RLIM_INFINITY else min(v, c)
                       for v, c in zip(old, ceiling))
        target = (min(target), target[1])
        resource.setrlimit(kind, target)
        result[key] = {"before": list(old), "after": list(resource.getrlimit(kind))}
    cpus = os.sched_getaffinity(0)
    if not cpus:
        raise RuntimeError("empty CPU affinity")
    os.sched_setaffinity(0, {min(cpus)})
    old_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if old_nice < 15:
        os.nice(15 - old_nice)
    result.update(affinity=sorted(os.sched_getaffinity(0)),
                  nice=os.getpriority(os.PRIO_PROCESS, 0),
                  cgroup_enforcement_verified_by_entry=False,
                  aggregate_memory_proven_by_entry=False, child_processes=0,
                  python_version=sys.version, python_executable=sys.executable)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    output = Path(args.output).absolute()
    if output == root or root in output.parents:
        raise ValueError("output must be a new directory outside the source tree")
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    errors, trace, work = Errors(), None, None
    before, after, artifacts = {}, {}, {}
    result = {"schema": "ndu.conditional-cost-entry.v1", "complete": False,
              "all_passed": False, "new_science_entry_attempts": 0}
    runtime, freeze_record = None, None
    try:
        if not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
            raise ValueError("invoke with -I -S -B")
        runtime = lower_limits()
        raw, freeze_record = read_fixed(root / "SOURCE_FREEZE.json", 8192, errors, "freeze.before")
        freeze = json.loads(raw)
        rows = freeze["runtime_files"]
        if (freeze["schema"] != "ndu.conditional-cost-source-freeze.v1"
                or type(rows) is not list or [r["path"] for r in rows] != list(FILES)):
            raise ValueError("exact runtime source menu")
        total_source = 0
        for item in rows:
            name = item["path"]
            raw, found = read_fixed(root / name, 65536, errors, "source.before." + name)
            total_source += len(raw)
            before[name] = found
            if found["bytes"] != item["bytes"] or found["sha256"] != item["sha256"]:
                raise ValueError("source identity: " + name)
        if total_source > 131072:
            raise ValueError("total source cap")
        artifacts["START.json"] = save(output, "START.json", encoded({
            "schema": "ndu.conditional-cost-start.v1", "freeze": freeze_record,
            "sources": before, "runtime": runtime, "menu_checks": 114,
            "source_tree_contract": "exclusive owned immutable stage; not adversarial directory mutation",
        }), errors)
        if errors.primary is not None:
            raise errors.primary[1]
        trace = Trace(output)
        sys.path.insert(0, str(root / "source"))
        from enclosure.arithmetic import Work
        from qualify_cost import run
        work = Work(seconds=45)
        result["new_science_entry_attempts"] = 1
        run(work, trace.emit, result)
    except BaseException as exc:
        errors.capture("entry", exc)
    finally:
        if trace is not None:
            trace.close(errors)
        for name in before:
            try:
                _, after[name] = read_fixed(root / name, 65536, errors,
                                            "source.after." + name)
                if after[name] != before[name]:
                    raise ValueError("source changed: " + name)
            except BaseException as exc:
                errors.capture("source.after." + name, exc)
        if freeze_record is not None:
            try:
                _, last = read_fixed(root / "SOURCE_FREEZE.json", 8192, errors, "freeze.after")
                if last != freeze_record:
                    raise ValueError("source freeze changed")
            except BaseException as exc:
                errors.capture("freeze.after", exc)
    result["runtime"] = runtime
    result["source_before"] = before
    result["source_after"] = after
    result["source_unchanged"] = (len(before) == len(FILES)
                                  and before == after)
    result["errors_at_result_write"] = errors.wire()
    result["trace_prefix"] = None if trace is None else {
        "written_bytes": trace.offset, "complete_lines": trace.lines}
    if work is not None:
        result["work_at_exit"] = work.report()
    try:
        artifacts["RESULT.json"] = save(output, "RESULT.json", encoded(result), errors)
    except BaseException as exc:
        errors.capture("result.encode_or_save", exc)
    if trace is not None:
        try:
            raw, record = read_fixed(output / "TRACE.jsonl", CAPS["TRACE.jsonl"],
                                      errors, "trace.final_identity")
            artifacts["TRACE.jsonl"] = record
        except BaseException as exc:
            errors.capture("trace.final_identity", exc)
    final = {
        "schema": "ndu.conditional-cost-final.v1",
        "phase": "BEFORE_FINAL_FILE_AND_STDOUT_COMPLETION",
        "scientific_menu_complete": bool(result.get("complete")),
        "scientific_checks_passed": bool(result.get("all_passed")),
        "checks": len(result.get("checks", [])),
        "source_unchanged": result["source_unchanged"],
        "errors": errors.wire(), "artifacts_before_final": artifacts,
        "stdout_complete_proven": False, "outer_capture_required": True,
    }
    try:
        artifacts["FINAL.json"] = save(output, "FINAL.json", encoded(final), errors)
    except BaseException as exc:
        errors.capture("final.encode_or_save", exc)
    accepted = (errors.primary is None and result.get("complete") is True
                and result.get("all_passed") is True
                and len(result.get("checks", [])) == 114 and result["source_unchanged"]
                and "RESULT.json" in artifacts and "FINAL.json" in artifacts)
    stream = {"schema": "ndu.conditional-cost-final-stream.v1",
              "accepted_at_write": bool(accepted), "checks": len(result.get("checks", [])),
              "errors": errors.wire(), "final_file": artifacts.get("FINAL.json"),
              "outer_exit_and_full_capture_still_required": True}
    progress = {"offset": 0}
    try:
        raw = encoded(stream)
        if len(raw) > 8192:
            raise ValueError("final stdout cap")
        write_all(1, raw, progress)
    except BaseException as exc:
        errors.capture("stdout", exc)
        try:
            save(output, "STDOUT_FAILURE.json", encoded({
                "schema": "ndu.conditional-cost-stdout-failure.v1",
                "written_bytes": progress["offset"], "errors": errors.wire(),
            }), errors)
        except BaseException as secondary:
            errors.capture("stdout_failure.encode_or_save", secondary)
        return 1
    return 0 if accepted and errors.primary is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
