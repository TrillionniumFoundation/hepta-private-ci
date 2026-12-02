"""Explicit private evidence closure; no optimizer, model, or external effect."""
from pathlib import Path
import hashlib
import json
import os
import stat
import sys
import time
import traceback
import zipfile

WALL0 = time.monotonic()
CPU0 = time.process_time()


def check():
    assert time.process_time() - CPU0 <= 180 and time.monotonic() - WALL0 <= 360


def write(path, value):
    raw = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def inspect(path, expected=None, destination=None):
    before_path = path.lstat()
    assert stat.S_ISREG(before_path.st_mode) and not path.is_symlink() and before_path.st_nlink == 1
    fields = ("st_dev", "st_ino", "st_size", "st_mode", "st_nlink", "st_mtime_ns", "st_ctime_ns")
    identity = lambda value: tuple(getattr(value, name) for name in fields)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    digest = hashlib.sha256()
    size = 0
    with os.fdopen(descriptor, "rb") as handle:
        before = os.fstat(handle.fileno())
        assert identity(before_path) == identity(before)
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            check()
            size += len(chunk)
            digest.update(chunk)
            if destination is not None:
                destination.write(chunk)
        assert identity(before) == identity(os.fstat(handle.fileno())) == identity(path.lstat())
    pin = {"bytes": size, "sha256": digest.hexdigest()}
    if expected is not None:
        assert pin["sha256"] == expected["sha256"], str(path)
        assert "bytes" not in expected or size == expected["bytes"], str(path)
    return pin


def main():
    root, base, jobs_root = map(Path, sys.argv[1:4])
    out = root / "evidence_v1"
    out.mkdir(mode=0o700, exist_ok=False)
    os.umask(0o077)
    contract = json.loads((root / "PROTOCOL.design.json").read_bytes())
    seal = json.loads((root / "SOURCE_SEAL.json").read_bytes())
    logical, objects = {}, {}
    error = None
    completed = None

    def add(name, path, expected=None):
        assert name not in logical and not name.startswith("/") and ".." not in Path(name).parts
        pin = inspect(path, expected)
        record = dict(pin, source=str(path), object="objects/" + pin["sha256"])
        logical[name] = record
        old = objects.get(pin["sha256"])
        if old is not None:
            assert old["bytes"] == pin["bytes"]
        else:
            objects[pin["sha256"]] = dict(pin, path=path,
                stored=path.suffix in (".npz", ".zip"))
        return path

    try:
        assert seal["schema"] == "hepta.b49.complete-evidence.source-seal.v1"
        add("archive_source/SOURCE_SEAL.json", root / "SOURCE_SEAL.json")
        for name, pin in seal["files"].items():
            assert Path(name).name == name
            add("archive_source/" + name, root / name, pin)
        scope_results = {}
        for label, scope in contract["scopes"].items():
            directory = base / scope["directory"]
            manifest_path = add("studies/" + label + "/MANIFEST.json", directory / "MANIFEST.json", scope["manifest"])
            manifest = json.loads(manifest_path.read_bytes())
            for name, pin in manifest.items():
                assert not name.startswith("/") and ".." not in Path(name).parts
                add("studies/" + label + "/" + name, directory / name, pin)
            result = json.loads((directory / "RESULT.json").read_bytes())
            assert result["status"] == scope["expected_status"]
            scope_results[label] = {"status": result["status"], "result_sha256": manifest["RESULT.json"]["sha256"]}
        original = base / "original4324_belief_actions_v1"
        lineage = json.loads((original / "proposal_v1/INPUT_LINEAGE.private.json").read_bytes())
        assert len(lineage) == 262
        for i, (path, pin) in enumerate(sorted(lineage.items())):
            add("registered_inputs/" + str(i).zfill(4) + "/" + Path(path).name, Path(path), pin)
        protocol_path = add("original_protocol/PROTOCOL.json", original / "PROTOCOL.json", contract["original_protocol"])
        protocol = json.loads(protocol_path.read_bytes())
        runtime = protocol["runtime"]
        extra = [runtime["receipt"], protocol["python_environment"],
                 protocol["solver_environment_source"], protocol["parent_protocol"]]
        extra += list(runtime["binaries"].values()) + runtime["libraries"]
        python = json.loads(Path(protocol["python_environment"]["path"]).read_bytes())
        extra += [python[k] for k in ("python_executable", "numpy_init", "numpy_ufunc_kernel")]
        solver = json.loads(Path(protocol["solver_environment_source"]["path"]).read_bytes())["runtime"]
        extra += [item["file"] for item in solver["modules"].values()]
        receipt_path = Path(runtime["receipt"]["path"])
        receipt = json.loads(receipt_path.read_bytes())
        extra += [dict(pin, path=str(receipt_path.parent / name)) for name, pin in receipt["serde"].items()]
        for i, pin in enumerate(extra):
            path = Path(pin["path"])
            add("runtime/" + str(i).zfill(3) + "/" + path.name, path, pin)
        for label, item in contract["extra_files"].items():
            add("additional_evidence/" + label, base / item["relative_path"], item)
        job_closures = {}
        for label, job in contract["closed_jobs"].items():
            directory = jobs_root / job["job_id"]
            exit_path = directory / "exit.json"
            closure = json.loads(exit_path.read_bytes())
            assert closure["job_id"] == job["job_id"] and closure["exit_code"] == job["exit_code"]
            assert closure["output_complete"] and closure["output_durable"]
            for name in ("request.json", "started.json", "child.json", "exit.json", "exit.witness.json", "stdout.log", "stderr.log"):
                add("durable_jobs/" + label + "/" + name, directory / name)
            job_closures[label] = {"job_id": job["job_id"], "exit_code": job["exit_code"],
                "output_complete": True, "output_durable": True,
                "exit_sha256": logical["durable_jobs/" + label + "/exit.json"]["sha256"]}
        # Preserve the known import failure without traversing its unrelated directories.
        failed_root = base / "original4324_belief_support_v1"
        failed_seal = json.loads((failed_root / "SOURCE_SEAL.json").read_bytes())
        add("failed_support_v1/SOURCE_SEAL.json", failed_root / "SOURCE_SEAL.json", contract["failed_support_seal"])
        for name, pin in failed_seal["files"].items():
            assert Path(name).name == name
            add("failed_support_v1/" + name, failed_root / name, pin)
        for name in ("DIAGNOSTIC_PROCESS_RECEIPT.json", "LAUNCHER_RESULT.json"):
            add("failed_support_v1/" + name, failed_root / name)
        history = {"schema": "hepta.b49.evidence-history.v1", "unknown_prior_postprocessing": contract["unknown_prior_postprocessing"],
            "closed_jobs": job_closures, "scientific_solver_calls_so_far": 3,
            "new_solver_calls_in_archive_scope": 0, "new_model_calls": 0, "new_native_calls": 0,
            "new_owner_calls": 0, "new_worlds": 0, "scope_results": scope_results}
        history_pin = write(out / "HISTORY.private.json", history)
        add("HISTORY.private.json", out / "HISTORY.private.json", history_pin)
        package = {"schema": "hepta.b49.content-addressed-evidence.v1", "files": logical,
            "logical_files": len(logical), "unique_objects": len(objects),
            "reconstruction": "Each logical file maps to its exact bytes in object; source paths are provenance, not extraction instructions."}
        manifest_pin = write(out / "PACKAGE_MANIFEST.private.json", package)
        archive_path = out / "original4324_belief_studies_complete.private.zip"
        with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=4, allowZip64=True) as archive:
            archive.write(out / "PACKAGE_MANIFEST.private.json", "PACKAGE_MANIFEST.private.json")
            for digest, item in sorted(objects.items()):
                check()
                info = zipfile.ZipInfo("objects/" + digest)
                info.compress_type = zipfile.ZIP_STORED if item["stored"] else zipfile.ZIP_DEFLATED
                info.external_attr = 0o600 << 16
                with archive.open(info, "w", force_zip64=True) as destination:
                    inspect(item["path"], item, destination)
        with zipfile.ZipFile(archive_path) as archive:
            assert set(archive.namelist()) == {"PACKAGE_MANIFEST.private.json"} | {"objects/" + digest for digest in objects}
            raw = archive.read("PACKAGE_MANIFEST.private.json")
            assert len(raw) == manifest_pin["bytes"] and hashlib.sha256(raw).hexdigest() == manifest_pin["sha256"]
            for digest, item in objects.items():
                check()
                sha = hashlib.sha256()
                size = 0
                with archive.open("objects/" + digest) as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        check()
                        size += len(chunk)
                        sha.update(chunk)
                assert size == item["bytes"] and sha.hexdigest() == digest
        for record in logical.values():
            inspect(Path(record["source"]), record)
        check()
        archive_pin = inspect(archive_path)
        completed = {"status": "COMPLETE_PRIVATE_EVIDENCE_VERIFIED", "archive": archive_path.name,
            **archive_pin, "package_manifest": manifest_pin, "logical_files": len(logical),
            "unique_objects": len(objects), "scope_results": scope_results,
            "crc_and_sha256_verified_for_every_object": True, "all_source_files_reverified_after_archive": True,
            "new_solver_calls": 0, "new_model_calls": 0, "new_native_calls": 0,
            "new_owner_calls": 0, "new_worlds": 0, "prior_unknown_job_replayed": False,
            "cpu_seconds": time.process_time() - CPU0, "wall_seconds": time.monotonic() - WALL0}
        write(out / "COMPLETE.json", completed)
    except BaseException as exception:
        error = repr(exception)
        write(out / "ERROR.json", {"status": "ARCHIVE_FAILED_OR_INCOMPLETE", "error": error,
            "traceback": traceback.format_exc(), "new_solver_calls": 0, "new_model_calls": 0})
    print(json.dumps(completed if completed is not None else {"status": "ARCHIVE_FAILED_OR_INCOMPLETE", "error": error}), flush=True)
    return 0 if error is None else 1


if __name__ == "__main__":
    sys.exit(main())
