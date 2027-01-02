"""One same-PID bounded inference owner; inputs and code are frozen before entry."""
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import stat
import sys
import time
import types

MIB = 1024 * 1024
ORDER = ("saved_tensor_io", "saved_reconstruction_words", "saved_tensor_codec",
         "machine_mix_common", "machine_checkpoint", "machine_mix_bindings",
         "machine_mix_replay", "machine_mix_exact", "machine_mix_publish",
         "machine_mix_inference")
LIMITS = dict(cpu=[450, 480], as_bytes=4 * 1024**3, wall_seconds=500,
              file_bytes=4 * MIB, nofile=64, nice=15, affinity_count=1)
STATE = dict(phase="ADMISSION", pending_signal=None)


def problem(error):
    message = str(error)
    raw = message.encode("utf-8", "surrogatepass")
    return dict(type=type(error).__name__, message=message[:2048],
                message_complete=len(message) <= 2048, message_characters=len(message),
                message_utf8_bytes=len(raw), message_utf8_sha256=hashlib.sha256(raw).hexdigest())


def snap(value):
    return {name: getattr(value, "st_" + name) for name in
            ("dev", "ino", "mode", "uid", "gid", "nlink", "size", "mtime_ns", "ctime_ns")}


def record(report, scope, error):
    value = dict(scope=scope, **problem(error))
    if report["first_error"] is None:
        report["first_error"] = value
    else:
        report["secondary_errors"].append(value)


def checked(path, expected, row, cap, private=True, keep=True):
    row.update(path=str(path), status="STARTED", bytes_read=0, secondary_errors=[])
    fd, primary, pieces = None, None, []
    digest = hashlib.sha256()
    try:
        if (type(expected) is not dict or set(expected) != {"bytes", "sha256"}
                or type(expected["bytes"]) is not int or not 0 <= expected["bytes"] <= cap
                or type(expected["sha256"]) is not str or len(expected["sha256"]) != 64):
            raise ValueError("bounded exact input pin")
        p = Path(path)
        first = p.lstat()
        row["before"] = snap(first)
        if (not p.is_absolute() or not stat.S_ISREG(first.st_mode) or first.st_size > cap
                or (private and (first.st_uid != os.getuid() or first.st_nlink != 1
                                 or stat.S_IMODE(first.st_mode) & 0o077))):
            raise ValueError("absolute regular bounded frozen file")
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
        if snap(os.fstat(fd)) != row["before"]:
            raise ValueError("frozen file changed before open")
        while True:
            raw = os.read(fd, min(65536, cap + 1 - row["bytes_read"]))
            if not raw:
                break
            row["bytes_read"] += len(raw)
            digest.update(raw)
            if keep:
                pieces.append(raw)
            if row["bytes_read"] > cap:
                raise ValueError("frozen byte cap")
        row.update(observed=dict(bytes=row["bytes_read"], sha256=digest.hexdigest()),
                   after=snap(os.fstat(fd)), path_after=snap(p.lstat()))
        if (row["observed"] != expected or row["bytes_read"] != first.st_size
                or row["before"] != row["after"] or row["before"] != row["path_after"]):
            raise ValueError("complete frozen identity changed")
        row["status"] = "COMPLETE"
        return b"".join(pieces) if keep else None
    except BaseException as error:
        primary = error
        row.update(status="FAILED", first_error=problem(error), prefix_sha256=digest.hexdigest())
        if keep:
            row["retained_prefix"] = b"".join(pieces)
        raise
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                row["secondary_errors"].append(dict(scope="close", **problem(error)))
                if primary is None:
                    row.update(status="FAILED", first_error=problem(error))
                    raise


def document(raw):
    def pairs(items):
        value = {}
        for name, child in items:
            if name in value:
                raise ValueError("duplicate JSON field")
            value[name] = child
        return value
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda text: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def small_write(path, value, row, cap):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False) + "\n").encode("ascii")
    if len(raw) > cap:
        raise ValueError("small final record capacity")
    row.update(status="STARTED", bytes_written=0)
    fd = parent = None
    primary = None
    digest = hashlib.sha256()
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        while row["bytes_written"] < len(raw):
            offset = row["bytes_written"]
            n = os.write(fd, raw[offset:offset + 65536])
            if n <= 0:
                raise OSError("nonprogressing small record")
            digest.update(raw[offset:offset + n])
            row["bytes_written"] += n
            row["prefix_sha256"] = digest.hexdigest()
        os.fsync(fd)
        parent = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        os.fsync(parent)
        row.update(status="COMPLETE", pin=dict(bytes=len(raw), sha256=digest.hexdigest()))
    except BaseException as error:
        primary = error
        row.update(status="FAILED", first_error=problem(error))
        raise
    finally:
        for item in (parent, fd):
            if item is not None:
                try:
                    os.close(item)
                except BaseException as error:
                    row.setdefault("secondary_errors", []).append(problem(error))
                    if primary is None:
                        primary = error
        if primary is not None:
            raise primary


def stop(signum, frame):
    if STATE["pending_signal"] is None:
        STATE["pending_signal"] = signum
    if STATE["phase"] in ("ADMISSION", "WORKING", "EXITING"):
        raise TimeoutError("machine replay signal " + str(signum))


def receipt_value(value):
    """Small publication receipts identify bytes; the full raw journal is in RESULT."""
    if type(value) is bytes:
        return dict(byte_value_pin=dict(bytes=len(value), sha256=hashlib.sha256(value).hexdigest()),
                    original_bytes_in_this_small_receipt=False)
    if type(value) is dict:
        return {name: receipt_value(child) for name, child in value.items()}
    if type(value) in (tuple, list):
        return [receipt_value(child) for child in value]
    return value


def main(argv):
    if len(argv) != 4:
        raise ValueError("owner freeze path, bytes, SHA256")
    started = time.monotonic_ns()
    report = dict(schema="hepta.machine-mix.owner.v1", status="STARTED", first_error=None,
        secondary_errors=[], before={}, after={}, sources_before={}, sources_after={},
        inputs_before={}, inputs_after={}, inputs_at_use={}, modules=[], work={},
        work_entered=0, work_returned=0, provider_calls=0, selector_calls=0,
        training_updates=0, published_actual=False)
    output = Path.cwd()
    freeze = None
    after = []
    publisher = None
    publication = dict(raw={}, report={}, first_error=None, secondary_errors=[])
    primary = None
    for kind in (signal.SIGTERM, signal.SIGXCPU, signal.SIGALRM):
        signal.signal(kind, stop)
    signal.alarm(LIMITS["wall_seconds"])
    deadline = time.monotonic() + LIMITS["wall_seconds"]
    try:
        if not sys.flags.isolated or not sys.dont_write_bytecode or sys.platform != "linux":
            raise ValueError("isolated Linux no-bytecode owner")
        if any(name in sys.modules for name in ("torch", "numpy")):
            raise ValueError("fresh Torch and NumPy namespace")
        freeze_pin = dict(bytes=int(argv[2]), sha256=argv[3])
        report["before"]["freeze"] = {}
        freeze_raw = checked(argv[1], freeze_pin, report["before"]["freeze"], MIB)
        freeze = document(freeze_raw)
        after.append(("after", "freeze", argv[1], freeze_pin, MIB, True))
        required = {"schema", "run_identity", "execution_route", "source_root", "output_root",
                    "input_root", "inputs", "sources", "owner", "original_source",
                    "interpreter", "bootstrap", "binding", "limits", "entry_pid", "entry_pgid",
                    "normal_originals"}
        if (type(freeze) is not dict or set(freeze) != required
                or freeze["schema"] != "hepta.machine-mix.freeze.v1"
                or freeze["limits"] != LIMITS or freeze["execution_route"] not in ("colab", "rog")):
            raise ValueError("complete fixed machine-mix freeze")
        output = Path(freeze["output_root"])
        if output.resolve() != Path.cwd().resolve() or not output.is_absolute():
            raise ValueError("fixed output directory")
        report.update(run_identity=freeze["run_identity"], route=freeze["execution_route"],
                      freeze_pin=freeze_pin)
        if os.getpid() != freeze["entry_pid"] or os.getpgrp() != freeze["entry_pgid"]:
            raise ValueError("same normal child PID and process group through exec")
        interpreter = freeze["interpreter"]
        if (str(Path(sys.executable).resolve()) != interpreter["path"]
                or list(sys.version_info[:3]) != interpreter["version"]):
            raise ValueError("same observed interpreter")
        for name, item in (("interpreter", interpreter), ("bootstrap", freeze["bootstrap"]),
                           ("binding", freeze["binding"]), ("original_source", freeze["original_source"])):
            row = {}
            report["before"][name] = row
            cap = 32 * MIB if name == "interpreter" else MIB
            private = name != "interpreter"
            after.append(("after", name, item["path"], item["pin"], cap, private))
            checked(item["path"], item["pin"], row, cap, private, False)
        for name, item in freeze["normal_originals"].items():
            row = {}
            report["before"]["original:" + name] = row
            after.append(("after", "original:" + name, item["path"], item["pin"], MIB, item["private"]))
            checked(item["path"], item["pin"], row, MIB, item["private"], False)
        for kind, requested in ((resource.RLIMIT_CPU, tuple(LIMITS["cpu"])),
                                (resource.RLIMIT_AS, (LIMITS["as_bytes"],) * 2),
                                (resource.RLIMIT_FSIZE, (LIMITS["file_bytes"],) * 2),
                                (resource.RLIMIT_NOFILE, (LIMITS["nofile"],) * 2),
                                (resource.RLIMIT_CORE, (0, 0))):
            existing = resource.getrlimit(kind)
            if any(x != resource.RLIM_INFINITY and x < y for x, y in zip(existing, requested)):
                raise ValueError("inherited resource limit below fixed owner requirement")
            resource.setrlimit(kind, requested)
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        if os.nice(0) < LIMITS["nice"]:
            os.nice(LIMITS["nice"] - os.nice(0))
        report["resources"] = dict(cpu=resource.getrlimit(resource.RLIMIT_CPU),
            address_space=resource.getrlimit(resource.RLIMIT_AS), file_size=resource.getrlimit(resource.RLIMIT_FSIZE),
            nofile=resource.getrlimit(resource.RLIMIT_NOFILE), affinity=sorted(os.sched_getaffinity(0)),
            nice=os.nice(0), pid=os.getpid(), pgid=os.getpgrp(), cgroup_limit_not_inferred=True)
        source_root = Path(freeze["source_root"])
        if Path(__file__).resolve() != source_root / freeze["owner"]:
            raise ValueError("exact materialized owner")
        sources = {}
        for name, expected in freeze["sources"].items():
            row = {}
            report["sources_before"][name] = row
            after.append(("sources_after", name, source_root / name, expected, MIB, True))
            sources[name] = checked(source_root / name, expected, row, MIB)
        for name in ORDER:
            relative = "source/" + name + ".py"
            module = types.ModuleType(name)
            module.__file__, module.__package__ = str(source_root / relative), ""
            sys.modules[name] = module
            attempt = dict(name=name, entered=True, returned=False)
            report["modules"].append(attempt)
            exec(compile(sources[relative], module.__file__, "exec"), module.__dict__)
            attempt["returned"] = True
        publisher = sys.modules["machine_mix_publish"]
        if len(freeze["inputs"]) != 6 or sum(x["bytes"] for x in freeze["inputs"].values()) != 8156017:
            raise ValueError("same complete six-input inventory")
        raw_inputs = {}
        for name, expected in freeze["inputs"].items():
            path = Path(freeze["input_root"]) / name
            row = {}
            report["inputs_before"][name] = row
            after.append(("inputs_after", name, path, expected, 4 * MIB, True))
            checked(path, expected, row, 4 * MIB, True, False)
            row = {}
            report["inputs_at_use"][name] = row
            raw_inputs[name] = checked(path, expected, row, 4 * MIB)
        raw_root = output / "REPLAY_RAW"
        raw_root.mkdir(mode=0o700, exist_ok=False)
        STATE["phase"] = "WORKING"
        if STATE["pending_signal"] is not None:
            raise TimeoutError("signal pending before inference")
        report["work_entered"] = 1
        sys.modules["machine_mix_inference"].run_machine_mix(
            raw_inputs, source_root / "science_repo", raw_root, report["work"], deadline)
        report["work_returned"] = 1
        if report["work"].get("status") != "COMPLETE":
            raise ValueError("complete fixed machine inference")
        report["status"] = "COMPLETED_BEFORE_PUBLICATION"
    except BaseException as error:
        primary = error
        record(report, "work_or_admission", error)
        report["status"] = "FAILED"
    finally:
        STATE["phase"] = "FINALIZING"
        for group, name, path, expected, cap, private in after:
            row = {}
            report[group][name] = row
            try:
                checked(path, expected, row, cap, private, False)
            except BaseException as error:
                if primary is None:
                    primary = error
                record(report, "after:" + group + ":" + name, error)
                report["status"] = "FAILED"
        if STATE["pending_signal"] is not None or time.monotonic() >= deadline:
            error = TimeoutError("late signal or complete owner deadline")
            if primary is None:
                primary = error
            record(report, "late_deadline", error)
            report["status"] = "FAILED"
        report.update(ended_before_publication_ns=time.monotonic_ns(),
                      elapsed_before_publication_ns=time.monotonic_ns() - started,
                      pending_signal=STATE["pending_signal"])
        STATE["phase"] = "RETAINING"
        if publisher is not None:
            report["raw_publication"] = publication["raw"]
            try:
                raw_root = output / "REPLAY_RAW"
                if raw_root.is_dir():
                    publisher.archive_raw(output, raw_root, publication["raw"])
                else:
                    publication["raw"]["status"] = "NOT_CREATED"
            except BaseException as error:
                if primary is None:
                    primary = error
                record(publication, "raw_publication", error)
            report["publication_errors_before_report"] = dict(
                first_error=publication["first_error"],
                secondary_errors=list(publication["secondary_errors"]))
            try:
                publisher.write_report(output, report, publication["report"])
            except BaseException as error:
                if primary is None:
                    primary = error
                record(publication, "report_publication", error)
        else:
            publication["missing_full_report_reason"] = "publisher not admitted before first failure"
        publication["receipt_scope"] = dict(
            byte_values_are_length_and_sha256_only=True,
            complete_raw_journal_in_report=publication["report"].get("status") == "COMPLETE",
            failed_report_prefix_remains_in_original_parts=True,
            failed_raw_archive_is_never_retried=True)
        try:
            small_write(output / "PUBLICATION.json", receipt_value(publication), {}, 262144)
        except BaseException as error:
            if primary is None:
                primary = error
            record(report, "publication_receipt", error)
        accepted = (primary is None and STATE["pending_signal"] is None
                    and time.monotonic() < deadline and report["work_returned"] == 1
                    and publication["raw"].get("status") == "COMPLETE"
                    and publication["report"].get("status") == "COMPLETE")
        summary = dict(schema="hepta.machine-mix.status.v1", accepted=accepted,
            status="PASS" if accepted else "FAILED", run_identity=freeze.get("run_identity") if freeze else None,
            work_entered=report["work_entered"], work_returned=report["work_returned"],
            first_error=report["first_error"], retention_error=publication["first_error"],
            secondary_errors=report["secondary_errors"], pending_signal=STATE["pending_signal"],
            elapsed_ns=time.monotonic_ns() - started, H_calls=0, new_training_updates=0,
            report_pin=publication["report"].get("whole"), raw_pin=publication["raw"].get("stream", {}).get("whole"))
        try:
            small_write(output / "WORKER_STATUS.json", summary, {}, 65536)
        except BaseException as error:
            accepted = False
            summary.update(accepted=False, status="FAILED")
            summary["status_write_error"] = problem(error)
        text = (json.dumps(summary, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode("ascii")
        if len(text) <= 65536:
            offset = 0
            while offset < len(text):
                n = os.write(1, text[offset:])
                if n <= 0:
                    raise OSError("nonprogressing summary stdout")
                offset += n
        else:
            accepted = False
            os.write(2, b"machine-mix summary exceeded fixed capacity\n")
        STATE["phase"] = "EXITING"
        if STATE["pending_signal"] is not None or time.monotonic() >= deadline:
            accepted = False
        return 0 if accepted else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
