"""Source-only AST and fresh physical binding. Never imports candidate files."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import shlex
import stat
import sys

KEY = "ndu-contact-regions-282018-r399-v2"
RUN_FILES = ("RUN_OWNER.py", "finite_terminal_control.py", "finite_terminal_reference.py",
             "contact_region_helpers.py", "contact_region_control.py", "qualify_contact_regions.py")
CAPS = {"cpu_soft_seconds": 10, "cpu_hard_seconds": 15,
        "address_space_bytes": 536870912, "work_alarm_seconds": 40,
        "total_wall_seconds": 45, "per_file_bytes": 16777216,
        "all_output_bytes": 67108864, "minimum_free_bytes": 134217728,
        "open_files": 64}


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def identity(info):
    return tuple(getattr(info, "st_" + k) for k in
                 ("dev", "ino", "mode", "uid", "gid", "nlink", "size", "mtime_ns", "ctime_ns"))


def read(path, cap, row):
    row["path"] = str(path)
    before = os.lstat(path)
    if not stat.S_ISREG(before.st_mode) or before.st_size > cap:
        raise ValueError("source-only read bound")
    fd, primary = None, None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        if identity(os.fstat(fd)) != identity(before):
            raise ValueError("source open identity")
        chunks, size = [], 0
        while True:
            block = os.read(fd, min(65536, cap + 1 - size))
            if not block:
                break
            chunks.append(block)
            size += len(block)
            if size > cap:
                raise ValueError("source read cap")
        raw = b"".join(chunks)
        row["pin"] = pin(raw)
        if size != before.st_size or identity(os.fstat(fd)) != identity(before) or identity(os.lstat(path)) != identity(before):
            raise ValueError("source identity or EOF")
        row["stat_decimal"] = [str(x) for x in identity(before)]
    except BaseException as error:
        primary = error
        row["first_error"] = {"type": type(error).__name__, "message": str(error)}
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                row.setdefault("close_errors", []).append({"type": type(error).__name__, "message": str(error)})
                if primary is None:
                    primary = error
    if primary is not None:
        raise primary
    return raw


def save(path, data, row):
    raw = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii") + b"\n"
    if len(raw) > 65536:
        raise ValueError("preparation output cap")
    row.update({"path": str(path), "expected_pin": pin(raw), "written_bytes": 0})
    fd = dfd = None
    primary = None
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        while row["written_bytes"] < len(raw):
            offset = row["written_bytes"]
            count = os.write(fd, raw[offset:])
            if count <= 0:
                raise OSError("preparation short write")
            row["written_bytes"] += count
            row["prefix_sha256"] = hashlib.sha256(raw[:row["written_bytes"]]).hexdigest()
        os.fsync(fd)
        row["file_fsynced"] = True
    except BaseException as error:
        primary = error
        row["first_error"] = {"type": type(error).__name__, "message": str(error)}
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                row.setdefault("cleanup_errors", []).append(str(error))
                if primary is None:
                    primary = error
        try:
            dfd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            os.fsync(dfd)
            row["parent_fsynced"] = True
        except BaseException as error:
            row.setdefault("cleanup_errors", []).append(str(error))
            if primary is None:
                primary = error
        finally:
            if dfd is not None:
                try:
                    os.close(dfd)
                except BaseException as error:
                    row.setdefault("cleanup_errors", []).append(str(error))
                    if primary is None:
                        primary = error
    if primary is not None:
        raise primary
    return pin(raw)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    source_root = Path(__file__).resolve().parent
    report = {"schema": "hepta.contact-region.prepare-only.v2", "key": KEY,
              "candidate_imports": 0, "candidate_calls": 0, "reads": [], "AST": [],
              "outputs": {}, "status": "ENTERED"}
    try:
        if sys.platform != "linux" or sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 12):
            raise ValueError("Linux CPython3.12 required")
        if not sys.flags.isolated or not sys.dont_write_bytecode:
            raise ValueError("use isolated no-bytecode invocation")
        row = {}
        report["reads"].append(row)
        manifest_raw = read(source_root / "SOURCE_INPUTS.json", 65536, row)
        if pin(manifest_raw)["sha256"] != args.manifest_sha256:
            raise ValueError("logical manifest pin")
        manifest = json.loads(manifest_raw)
        if (manifest["schema"] != "hepta.contact-region.source-inputs.v2" or
                manifest["key"] != KEY or tuple(manifest["run_files"]) != RUN_FILES):
            raise ValueError("source manifest identity")
        expected_names = set(RUN_FILES) | {"PREPARE_SOURCE_ONLY.py", "DECODE_RESULT.py", "CONTACT_INPUTS.json"}
        if set(manifest["files"]) != expected_names:
            raise ValueError("complete source-only materialization required")
        for name, expected in manifest["files"].items():
            row = {}
            report["reads"].append(row)
            raw = read(source_root / name, 262144, row)
            if pin(raw) != expected:
                raise ValueError("source pin " + name)
            if name.endswith(".py"):
                ast_row = {"name": name, "pin": expected, "attempted": True}
                report["AST"].append(ast_row)
                tree = ast.parse(raw, filename=str(source_root / name), mode="exec")
                ast_row.update({"returned": True, "nodes": sum(1 for _ in ast.walk(tree))})
        execution_root = Path("/home/agent") / KEY
        if os.path.lexists(execution_root):
            raise FileExistsError("execution root already exists")
        fs = os.statvfs(execution_root.parent)
        report["free_bytes"] = fs.f_bavail * fs.f_frsize
        if report["free_bytes"] < CAPS["minimum_free_bytes"]:
            raise ValueError("physical free-space floor")
        interpreter = Path(sys.executable).resolve(strict=True)
        row = {}
        report["reads"].append(row)
        python_raw = read(interpreter, 33554432, row)
        freeze = {"schema": "hepta.contact-region.freeze.v2", "key": KEY,
                  "source_root": str(source_root), "execution_root": str(execution_root),
                  "sources": [{"name": name, "pin": manifest["files"][name]} for name in RUN_FILES],
                  "input": {"name": "CONTACT_INPUTS.json", "pin": manifest["files"]["CONTACT_INPUTS.json"]},
                  "interpreter": {"path": str(interpreter), "version": sys.version, "pin": pin(python_raw)},
                  "caps": CAPS, "logical_manifest_pin": pin(manifest_raw),
                  "preparation_source_pin": manifest["files"]["PREPARE_SOURCE_ONLY.py"]}
        freeze_path = source_root / "RUN_FREEZE.json"
        freeze_row = {}
        report["outputs"]["RUN_FREEZE.json"] = freeze_row
        freeze_pin = save(freeze_path, freeze, freeze_row)
        argv = [str(interpreter), "-I", "-B", str(source_root / "RUN_OWNER.py"),
                "--freeze", str(freeze_path), "--freeze-sha256", freeze_pin["sha256"]]
        request = {"key": KEY, "source_only_prepared": True, "candidate_launched": False,
                   "freeze_pin": freeze_pin, "argv": argv,
                   "tool": "exec_command", "arguments": {"cmd": shlex.join(argv),
                   "workdir": str(source_root), "yield_time_ms": 1000, "max_output_tokens": 4000}}
        request_row = {}
        report["outputs"]["EXECUTION_REQUEST.json"] = request_row
        save(source_root / "EXECUTION_REQUEST.json", request, request_row)
        report["status"] = "SOURCE_BOUND_NO_CANDIDATE_EXECUTION"
    except BaseException as error:
        report["status"] = "FAILED"
        report["first_error"] = {"type": type(error).__name__, "message": str(error)}
    saved = {}
    try:
        save(source_root / "PREPARE_RESULT.json", report, saved)
    except BaseException as error:
        report["retention_error"] = {"type": type(error).__name__, "message": str(error)}
        report["status"] = "FAILED"
    print(json.dumps({"status": report["status"], "key": KEY, "candidate_calls": 0,
                      "prepare_result": saved, "outputs": report["outputs"],
                      "first_error": report.get("first_error"),
                      "retention_error": report.get("retention_error")}, sort_keys=True))
    return 0 if report["status"] == "SOURCE_BOUND_NO_CANDIDATE_EXECUTION" else 1


if __name__ == "__main__":
    raise SystemExit(main())
