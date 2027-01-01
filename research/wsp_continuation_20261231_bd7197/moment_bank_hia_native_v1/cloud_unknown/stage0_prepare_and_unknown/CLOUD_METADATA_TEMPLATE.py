"""One normal-Colab metadata task; no worker import or native target load/call."""
import sys
sys.dont_write_bytecode = True
import base64, hashlib, io, json, os, time, zipfile
from pathlib import Path, PurePosixPath

REQUEST_ID = "wsp-bd719729-q29-meta-colab-qiqian-v1"
ARCHIVE_NAME = "MOMENT_BANK_Q29_PREPARATION_EVIDENCE.zip"
ARCHIVE_SHA = "689390ff3cf69f312368c6fce851d785761357f53b46cb799ca305f8a592a927"
ARCHIVE_BYTES = 1046195
FREEZE_SHA = "fcf1907150e3b555ff4b1571fdf3b47d721cf917d5af8d645a3602fd952ccbab"
PROFILE = "public-ml-600s-work1g-art32m-v1"
PROFILE_CONTRACT_SHA = "ae67f2071ef73784efbfd9ffdff3e5a8c36cdbcda4095247412ae3c14525d1cc"
PAYLOAD_B64 = "__EXACT_ORIGINAL_ARCHIVE_BASE64__"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def durable_bytes(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise RuntimeError("durable byte readback mismatch: " + path.name)

def safe_name(name):
    p = PurePosixPath(name)
    if (not name or not p.parts or p.is_absolute() or ".." in p.parts or "." in p.parts
            or "\\" in name or ":" in name or str(p) != name):
        raise ValueError("unsafe archive or manifest member")
    return p

def main():
    started = time.monotonic()
    os.umask(0o077)
    base = Path.cwd().resolve()
    root = base / "q29_frozen_source_only"
    report = {
        "schema": "hepta.moment-bank-q29.colab-metadata.v1",
        "request_id": REQUEST_ID,
        "task_kind": "METADATA_ONLY_NO_TARGET_EXECUTION",
        "source_freeze_sha256": FREEZE_SHA,
        "original_archive": {"path": ARCHIVE_NAME, "bytes": ARCHIVE_BYTES, "sha256": ARCHIVE_SHA},
        "requested_provider": "colab", "requested_account": "qiqian", "requested_accelerator": "cpu",
        "requested_profile": PROFILE, "requested_profile_contract_sha256": PROFILE_CONTRACT_SHA,
        "provider_contract_requires_external_plan_receipt": True,
        "original_frozen_files_modified": False,
        "scientific_execution_admitted": False,
        "worker_imports": 0, "compiled_source_executions": 0,
        "target_elf_loads": 0, "native_calls": 0, "head_calls": 0,
        "model_calls": 0, "reference_calls": 0, "training_steps": 0, "production_adoptions": 0,
        "automatic_retry": False,
        "audit_guard_scope": "Python events only; not an OS-level syscall sandbox",
        "guard_refusals": 0,
    }
    code = 1
    def audit(event, args):
        denied = event in ("ctypes.dlopen", "subprocess.Popen", "os.system", "os.posix_spawn", "os.fork")
        if event == "import" and args:
            denied = denied or str(args[0]).split(".", 1)[0] in {"numpy", "scipy", "ctypes", "torch", "tensorflow", "jax"}
        if event == "exec" and args:
            denied = denied or str(getattr(args[0], "co_filename", "")).startswith(str(root) + os.sep)
        if denied:
            report["guard_refusals"] += 1
            raise PermissionError("forbidden metadata event: " + event)
    sys.addaudithook(audit)
    try:
        report["actual_environment"] = {
            "python_version": sys.version,
            "python_executable": sys.executable,
            "python_implementation": sys.implementation.name,
            "python_version_info": list(sys.version_info),
            "python_optimization_level": sys.flags.optimize,
            "python_dont_write_bytecode": sys.dont_write_bytecode,
            "os_uname": dict(zip(("sysname", "nodename", "release", "version", "machine"), os.uname())),
            "byteorder": sys.byteorder, "sys_maxsize": sys.maxsize,
        }
        if not (os.uname().sysname == "Linux" and os.uname().machine == "x86_64" and sys.byteorder == "little" and sys.maxsize == 2**63 - 1):
            raise RuntimeError("native target platform metadata mismatch")
        raw = base64.b64decode(PAYLOAD_B64, validate=True)
        if len(raw) != ARCHIVE_BYTES or sha(raw) != ARCHIVE_SHA:
            raise ValueError("original archive identity mismatch")
        durable_bytes(base / ARCHIVE_NAME, raw)
        root.mkdir(mode=0o700, exist_ok=False)
        with zipfile.ZipFile(io.BytesIO(raw), "r") as archive:
            entries = archive.infolist()
            names = [item.filename for item in entries]
            if len(entries) != 69 or len(set(names)) != 69 or sum(item.file_size for item in entries) != 5708074:
                raise ValueError("archive closure size mismatch")
            for item in entries:
                safe_name(item.filename)
                kind = (item.external_attr >> 16) & 0o170000
                if item.is_dir() or kind not in (0, 0o100000) or item.file_size < 0 or item.file_size > 2*1024*1024:
                    raise ValueError("non-regular or oversized archive member")
            freeze_raw = archive.read("SOURCE_FREEZE.json")
            if len(freeze_raw) != 12211 or sha(freeze_raw) != FREEZE_SHA:
                raise ValueError("frozen source identity mismatch")
            freeze = json.loads(freeze_raw)
            if freeze["schema"] != "hepta.moment-bank-q29.source-input-freeze.v1":
                raise ValueError("freeze schema mismatch")
            files = freeze["files"]
            expected = {item["path"] for item in files}
            if len(files) != 68 or len(expected) != 68 or set(names) != expected | {"SOURCE_FREEZE.json"}:
                raise ValueError("exact archive versus freeze member set mismatch")
            for item in files:
                safe_name(item["path"])
                data = archive.read(item["path"])
                if len(data) != item["bytes"] or sha(data) != item["sha256"]:
                    raise ValueError("frozen member hash mismatch: " + item["path"])
            if archive.testzip() is not None:
                raise ValueError("ZIP CRC failure")
            for item in entries:
                path = root / item.filename
                path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                durable_bytes(path, archive.read(item.filename))
        compiled = []
        for item in files:
            path = root / item["path"]
            data = path.read_bytes()
            if len(data) != item["bytes"] or sha(data) != item["sha256"]:
                raise ValueError("materialized frozen member mismatch")
            if path.suffix == ".py":
                compile(data, str(path), "exec", dont_inherit=True, optimize=0)
                compiled.append(item["path"])
        for item in files:
            data = (root / item["path"]).read_bytes()
            if len(data) != item["bytes"] or sha(data) != item["sha256"]:
                raise ValueError("post-compile source changed")
        if sha((root / "SOURCE_FREEZE.json").read_bytes()) != FREEZE_SHA or report["guard_refusals"] != 0:
            raise ValueError("freeze changed or forbidden action attempted")
        if (root / "actual_once").exists():
            raise ValueError("scientific output directory must remain absent")
        report.update(status="METADATA_PASS_NOT_EXECUTION_ADMISSION", metadata_pass=True,
                      archive_members_verified=69, original_freeze_bindings_verified=68,
                      archive_uncompressed_bytes=5708074, all_zip_crc_verified=True,
                      all_frozen_bytes_unchanged_after_compile=True,
                      compiled_python_paths=compiled, compiled_python_file_count=len(compiled),
                      scientific_output_directory_exists=False, original_source_freeze=freeze)
        code = 0
    except BaseException as exc:
        report.update(status="METADATA_FAILED", metadata_pass=False, error=type(exc).__name__ + ": " + str(exc))
    finally:
        report["elapsed_seconds"] = time.monotonic() - started
        report["proposed_process_exit_code"] = code
        data = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")
        durable_bytes(base / "CLOUD_METADATA.json", data)
        print(json.dumps({"status": report["status"], "metadata_pass": report.get("metadata_pass", False),
                          "metadata_bytes": len(data), "metadata_sha256": sha(data),
                          "target_elf_loads": 0, "native_calls": 0, "proposed_process_exit_code": code}), flush=True)
    return code

if __name__ == "__main__":
    raise SystemExit(main())
