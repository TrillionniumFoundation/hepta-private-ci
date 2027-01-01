"""Materialize reviewed source and bind twenty inputs, without importing Torch."""
from pathlib import Path
import hashlib
import importlib.util
import json
import os
import resource
import stat
import sys
import time

MIB = 1024 * 1024
SOURCE_ROOT = Path("/home/qian-qi/ndu-saved-output-source-282018-r399-v1")
PYTHON = "/home/qian-qi/ndu-r399-torch291-282018-v1/.venv/bin/python"


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read(path, cap):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= cap:
        raise ValueError("bounded regular preparation input")
    fields = ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    descriptor, primary, parts = os.open(path, os.O_RDONLY | os.O_NOFOLLOW), None, []
    try:
        if tuple(getattr(before, x) for x in fields) != tuple(getattr(os.fstat(descriptor), x) for x in fields):
            raise ValueError("preparation input changed before open")
        count = 0
        while True:
            part = os.read(descriptor, min(65536, cap + 1 - count))
            if not part:
                break
            parts.append(part)
            count += len(part)
            if count > cap:
                raise ValueError("preparation input cap")
        after, pathname = os.fstat(descriptor), path.lstat()
        if (count != before.st_size or any(getattr(before, x) != getattr(after, x)
                or getattr(before, x) != getattr(pathname, x) for x in fields)):
            raise ValueError("complete unchanged preparation input")
        return b"".join(parts)
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(descriptor)
        except BaseException as error:
            if primary is None:
                raise
            primary.add_note("preparation close: " + str(error)[:512])


def write(path, raw):
    descriptor, parent, primary = None, None, None
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        offset = 0
        while offset < len(raw):
            count = os.write(descriptor, raw[offset:])
            if count <= 0:
                raise OSError("nonprogressing preparation write")
            offset += count
        os.fsync(descriptor)
        parent = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        os.fsync(parent)
    except BaseException as error:
        primary = error
    finally:
        for fd in (parent, descriptor):
            if fd is not None:
                try:
                    os.close(fd)
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        primary.add_note("preparation write close: " + str(error)[:512])
    if primary is not None:
        raise primary
    return identity(raw)


def main():
    report = dict(schema="hepta.saved-output.prepare-and-bind.v1", status="STARTED", created=False,
                  first_error=None, source_materialized={}, source_after={}, binder_entered=0, binder_returned=0,
                  worker_launches=0, tensor_decodes=0, model_calls=0, provider_calls=0)
    binding_report, retained = {}, None
    started = time.monotonic_ns()
    try:
        if (len(sys.argv) != 3 or os.path.abspath(sys.executable) != PYTHON
                or tuple(sys.version_info[:3]) != (3, 12, 3) or not sys.flags.isolated or not sys.dont_write_bytecode):
            raise ValueError("reviewed venv Python and bounded payload identity arguments")
        resource.setrlimit(resource.RLIMIT_CPU, (60, 75))
        resource.setrlimit(resource.RLIMIT_AS, (512 * MIB,) * 2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (32 * MIB,) * 2)
        resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        if os.nice(0) < 15:
            os.nice(15 - os.nice(0))
        raw = sys.stdin.buffer.read(MIB + 1)
        expected = dict(bytes=int(sys.argv[1]), sha256=sys.argv[2])
        if len(raw) > MIB or identity(raw) != expected:
            raise ValueError("exact complete bounded source payload")
        payload = json.loads(raw)
        if set(payload) != {"schema", "files", "binding_request", "freeze_template"} or payload["schema"] != "hepta.saved-output.stage-payload.v1":
            raise ValueError("fixed source payload")
        freeze = payload["freeze_template"]
        if (freeze["source_root"] != str(SOURCE_ROOT)
                or len(payload["files"]) != 10 or set(payload["files"]) != set(freeze["sources"])):
            raise ValueError("same reviewed ten-file closure")
        space = os.statvfs(SOURCE_ROOT.parent)
        if space.f_bavail * space.f_frsize < 160 * MIB:
            raise OSError("160 MiB preparation and copy free floor")
        SOURCE_ROOT.mkdir(mode=0o700, exist_ok=False)
        report["created"] = True
        (SOURCE_ROOT / "source").mkdir(mode=0o700)
        (SOURCE_ROOT / "owner").mkdir(mode=0o700)
        write(SOURCE_ROOT / "STAGE_PAYLOAD.original.json", raw)
        for name, item in payload["files"].items():
            if (name.startswith("/") or ".." in Path(name).parts
                    or Path(name).parent.as_posix() not in ("source", "owner")):
                raise ValueError("fixed relative module path")
            code = item["content"].encode("utf-8")
            if len(code) > MIB or identity(code) != freeze["sources"][name] or identity(code) != item["pin"]:
                raise ValueError("complete reviewed module bytes")
            report["source_materialized"][name] = write(SOURCE_ROOT / name, code)
        binding_raw = payload["binding_request"].encode("utf-8")
        binding_request = json.loads(binding_raw)
        request_pin = write(SOURCE_ROOT / "BINDING_REQUEST.json", binding_raw)
        binder = dict(__name__="saved_output_preparation_binder", __file__=str(SOURCE_ROOT / "owner/BIND_SAVED_INPUTS.py"))
        exec(compile(payload["files"]["owner/BIND_SAVED_INPUTS.py"]["content"], binder["__file__"], "exec"), binder)
        report["binder_entered"] = 1
        binder["bind"](str(SOURCE_ROOT / "BINDING_REQUEST.json"), request_pin, binding_report)
        report["binder_returned"] = 1
        if binding_report.get("status") != "PASS" or binding_report.get("completed_inputs") != 20:
            raise ValueError("complete independent twenty-input binding")
        report["binding_result"] = binding_report["retained_report_pin"]
        report["bound_input"] = binding_report["manifest_pin"]
        freeze["input"]["pin"] = binding_report["manifest_pin"]
        freeze["binding_receipt"]["pin"] = binding_report["retained_report_pin"]
        actual_python = Path(sys.executable).resolve()
        freeze["interpreter"]["path"] = str(actual_python)
        freeze["interpreter"]["pin"] = identity(read(actual_python, 32 * MIB))
        for name in ("torch", "numpy"):
            specification = importlib.util.find_spec(name)
            if specification is None or specification.origin is None or name in sys.modules:
                raise ValueError("installed package discovery without import")
            origin = Path(specification.origin).resolve()
            freeze["runtime"][name] = dict(path=str(origin), pin=identity(read(origin, 4 * MIB)))
        cfg = (Path(sys.prefix) / "pyvenv.cfg").resolve()
        freeze["runtime"]["pyvenv_cfg"] = dict(path=str(cfg), pin=identity(read(cfg, 4 * MIB)))
        freeze["runtime"]["provenance_receipt"] = binding_request["accepted_training_receipt"]
        for name, expected in freeze["sources"].items():
            report["source_after"][name] = identity(read(SOURCE_ROOT / name, MIB))
            if report["source_after"][name] != expected:
                raise ValueError("materialized source identity after binding")
        if "torch" in sys.modules or "numpy" in sys.modules:
            raise ValueError("no package import during preparation")
        frozen = (json.dumps(freeze, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode()
        report["run_freeze"] = write(SOURCE_ROOT / "RUN_FREEZE.json", frozen)
        report["run_freeze_path"] = str(SOURCE_ROOT / "RUN_FREEZE.json")
        report["status"] = "PASS"
    except BaseException as error:
        report.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)[:2048]),
                      binding_failure=binding_report)
    finally:
        report["elapsed_ns"] = time.monotonic_ns() - started
        if report["created"]:
            try:
                raw = (json.dumps(report, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode()
                if len(raw) > 16 * MIB:
                    raise ValueError("preparation report cap")
                retained = write(SOURCE_ROOT / "PREPARE_RESULT.json", raw)
            except BaseException as error:
                report["status"] = "FAILED"
                report["retention_error"] = dict(type=type(error).__name__, message=str(error)[:2048])
    print(json.dumps({key: report.get(key) for key in ("status", "first_error", "retention_error", "binder_entered",
        "binder_returned", "run_freeze", "run_freeze_path", "bound_input", "binding_result")}
        | dict(preparation_result=retained), sort_keys=True, separators=(",", ":")))
    return 0 if report["status"] == "PASS" and retained is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
