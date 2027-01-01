"""Metadata-only materialization and exact RUN binding; no science imports."""
import ast
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

START = time.monotonic()
END = START + 60
ROOT = Path("/home/qian-qi/.local/share/ndu-bank-attained-real-ca8ebade3ce1-v1")


def timeout(*args):
    raise TimeoutError("BANK_METADATA_60_SECONDS")


def need(value, code):
    if not value:
        raise ValueError(code)


def tick():
    need(time.monotonic() < END, "METADATA_DEADLINE")


def read(path, cap):
    descriptor, primary, data = None, None, bytearray()
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        before = os.fstat(descriptor)
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "INPUT_FILE_CAP")
        while len(data) <= before.st_size:
            tick()
            block = os.read(descriptor, min(65536, before.st_size + 1 - len(data)))
            if not block:
                break
            data.extend(block)
        after = os.fstat(descriptor)
        named = os.stat(path, follow_symlinks=False)
        keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        need(len(data) == before.st_size and all(
            getattr(before, k) == getattr(after, k) == getattr(named, k) for k in keys),
            "STABLE_FILE")
    except BaseException as error:
        primary = (error, error.__traceback__)
    finally:
        if descriptor is not None:
            try:
                os.close(descriptor)
            except BaseException as error:
                if primary is None:
                    primary = (error, error.__traceback__)
    if primary:
        raise primary[0].with_traceback(primary[1])
    return bytes(data)


def ident(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")


def main():
    os.umask(0o077)
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, 60)
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (40, 40))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    need(0 in os.sched_getaffinity(0), "CPU0_AVAILABLE")
    os.sched_setaffinity(0, {0})
    data = sys.stdin.buffer.read((1 << 20) + 1)
    need(len(data) <= 1 << 20 and hashlib.sha256(data).hexdigest() == sys.argv[1],
         "METADATA_INPUT_SHA_AND_CAP")
    specification = json.loads(data)
    need(specification["schema"] == "hepta.bank-composition.metadata-input.v1", "SCHEMA")
    run = specification["run"]
    need(ROOT == Path(run["transport_root"]).parent and not ROOT.exists()
         and ROOT.parent.resolve(strict=True) == ROOT.parent
         and ROOT.parent.stat().st_uid == os.geteuid(), "FRESH_OWNED_ROOT")
    need(not Path(run["actual_root"]).exists() and not Path(run["host_root"]).exists(),
         "FRESH_SCIENTIFIC_OUTPUTS")
    stats = os.statvfs(ROOT.parent)
    free = stats.f_bavail * stats.f_frsize
    need(free >= 1 << 30, "ONE_GIB_FREE")
    py = Path(sys.executable).resolve(strict=True)
    pyid = {"path": str(py), **{k: ident(read(py, 16 << 20))[k] for k in ("bytes", "sha256")}}
    need(pyid == run["python_identity"] and sys.version == run["python_version"], "PYTHON_IDENTITY")
    names = [row["path"] for row in specification["transport"]]
    need(names == [row["path"] for row in run["transport_files"]]
         and len(names) == len(set(names)) == 7
         and all("/" not in name and name.endswith(".py") for name in names), "SEVEN_TRANSPORT_FILES")
    ast_files = []
    for row, pin in zip(specification["transport"], run["transport_files"]):
        original = row["text"].encode("utf-8")
        need(all(ident(original)[k] == pin[k] for k in ("bytes", "sha256", "git_blob")),
             "TRANSPORT_TEXT_IDENTITY")
        ast.parse(original, filename=row["path"])
        ast_files.append(row["path"])
    ROOT.mkdir(mode=0o700)
    transport = ROOT / "transport"
    transport.mkdir(mode=0o700)
    # Data-only exclusive writes precede importing these pinned stdlib-only helpers.
    for row in specification["transport"]:
        path = transport / row["path"]
        descriptor, primary = None, None
        try:
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            original, offset = row["text"].encode("utf-8"), 0
            while offset < len(original):
                tick()
                count = os.write(descriptor, original[offset:offset + 65536])
                need(count > 0, "WRITE_PROGRESS")
                offset += count
            os.fsync(descriptor)
        except BaseException as error:
            primary = (error, error.__traceback__)
        finally:
            if descriptor is not None:
                try:
                    os.close(descriptor)
                except BaseException as error:
                    if primary is None:
                        primary = (error, error.__traceback__)
        if primary:
            raise primary[0].with_traceback(primary[1])
        need(read(path, 65536) == original, "TRANSPORT_READBACK")
    sys.path.insert(0, str(transport))
    from bank_retention_io import identity, snapshot, own_cgroup, put
    resources = own_cgroup()
    source_before = snapshot(Path(run["source_root"]), run["source_files"], END)
    checks = []
    for category, base, pins in (
            ("private_inputs", run["private_inputs_root"], run["private_inputs"]),
            ("environment", None, run["environment_files"])):
        for pin in pins:
            path = Path(base) / pin["name"] if base else Path(pin["path"])
            need(path.resolve(strict=True) == path, "CANONICAL_PINNED_PATH")
            actual = identity(path, pin["bytes"], END)
            need(actual == {k: pin[k] for k in ("bytes", "sha256")}, "CURRENT_FIXED_PIN")
            checks.append({"kind": category, "path": str(path), **actual})
    for rel in run["import_roots"]:
        path = Path(run["source_root"]) / rel
        need(path.is_dir() and path.resolve(strict=True) == path, "IMPORT_ROOT_IDENTITY")
    run_data = canonical(run)
    need(ident(run_data) == specification["run_identity"], "RUN_TEXT_IDENTITY")
    put(ROOT / "RUN.json", run_data, 1 << 20, END)
    authorization_path = ROOT / "EXECUTION_AUTHORIZATION.json"
    need(not authorization_path.exists(), "AUTH_NOT_INSTALLED_BY_METADATA")
    invocation = {
        "host": "rog", "executable": str(py),
        "args": ["-B", "-I", str(transport / "launch_bank.py"), str(ROOT / "RUN.json"),
                 ident(run_data)["sha256"], str(authorization_path), "REPLACE_AUTH_SHA256"],
        "cwd": str(ROOT), "env": run["execution_environment"],
        "idempotency_key": run["request_id"], "timeout_seconds": 430,
        "cpu_quota_percent": 100, "memory_max_bytes": 2147483648, "nice": 10}
    put(ROOT / "INVOCATION.json", canonical(invocation), 65536, END)
    receipt = {"schema": "hepta.bank-composition.metadata-build.v1",
        "science_calls": 0, "owner_calls": 0, "model_loads": 0, "explicit_scientific_package_imports": 0,
        "metadata_input": ident(data), "run_text": run_data.decode("ascii"),
        "run_identity": ident(run_data), "invocation": invocation,
        "transport_readback": snapshot(transport, run["transport_files"], END),
        "source_readback": source_before, "private_and_environment": checks,
        "ast_only": ast_files, "own_cgroup": resources, "free_bytes_before": free,
        "actual_absent": not Path(run["actual_root"]).exists(),
        "host_absent": not Path(run["host_root"]).exists(), "auth_absent": not authorization_path.exists(),
        "elapsed_seconds_before_final_clock": time.monotonic() - START,
        "authoritative_exit_zero_and_complete_stdout_required": True}
    output = canonical(receipt)
    need(len(output) <= 512 << 10, "BUILD_STDOUT_CAP")
    put(ROOT / "BUILD_RECEIPT.json", output, 512 << 10, END)
    sys.stdout.write(output.decode("ascii"))
    sys.stdout.flush()
    tick()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
