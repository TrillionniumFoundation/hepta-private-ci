"""Self-contained Hepta widening numerical research; no CI or adoption authority."""

import argparse
import base64
from datetime import datetime, timezone
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import resource
import sys
import tarfile
import time
import traceback


PAYLOAD_SHA256 = "__PAYLOAD_SHA256__"
PAYLOAD_B85 = (
__PAYLOAD_LITERAL__
)
SOURCE_REF = "60f4d38498221be8083edd5e7ab19b8c7fcc8de8"


def write_json(path, value):
    pending = path.with_suffix(path.suffix + ".pending")
    pending.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    pending.replace(path)


def git_oid(kind, data):
    return hashlib.sha1(kind.encode() + b" " + str(len(data)).encode() + b"\0" + data).hexdigest()


def verified_sources(manifest, members):
    objects = {}
    for oid, item in manifest["git_objects"].items():
        data = base64.b64decode(item["data_base64"], validate=True)
        if item["type"] not in ("commit", "tree") or git_oid(item["type"], data) != oid:
            raise ValueError("invalid Git proof object")
        objects[oid] = (item["type"], data)
    kind, commit = objects[SOURCE_REF]
    if kind != "commit" or not commit.startswith(b"tree "):
        raise ValueError("source commit proof missing")
    root_tree = commit.split(b"\n", 1)[0][5:].decode()
    if root_tree != manifest["repository_tree"] or manifest["source_ref"] != SOURCE_REF:
        raise ValueError("source tree/ref differs from proof")
    for item in manifest["files"]:
        data = members["vendor/" + item["path"]]
        if (len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]
                or git_oid("blob", data) != item["git_blob"]):
            raise ValueError("source bytes differ: " + item["path"])
        oid = root_tree
        parts = item["path"].split("/")
        for index, part in enumerate(parts):
            kind, tree = objects[oid]
            if kind != "tree":
                raise ValueError("invalid tree path")
            cursor, entry = 0, None
            while cursor < len(tree):
                space = tree.index(b" ", cursor)
                end = tree.index(b"\0", space)
                if tree[space + 1:end].decode() == part:
                    entry = (tree[cursor:space].decode(), tree[end + 1:end + 21].hex())
                cursor = end + 21
            if entry is None:
                raise ValueError("path missing from source proof")
            if index == len(parts) - 1:
                if entry != (item["mode"], item["git_blob"]):
                    raise ValueError("blob differs from source commit")
            else:
                if entry[0] != "40000":
                    raise ValueError("non-directory source ancestor")
                oid = entry[1]


def normalized_arguments(arguments, source_path):
    """Remove only a leading runner-supplied path to this very source file."""
    arguments = list(arguments)
    removed = None
    if arguments and source_path is not None and not arguments[0].startswith("-"):
        if Path(arguments[0]).resolve() == Path(source_path).resolve():
            removed = arguments.pop(0)
    return arguments, removed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--attempt", type=Path, default=Path("structural-widening-attempt"))
    parser.add_argument("--artifact", type=Path, default=Path("structural-widening-results.tar.gz"))
    received_arguments = list(sys.argv[1:] if argv is None else argv)
    effective_arguments, removed_source_argument = normalized_arguments(received_arguments, globals().get("__file__"))
    args = parser.parse_args(effective_arguments)
    attempt, artifact = args.attempt.resolve(), args.artifact.resolve()
    if artifact.exists() or artifact.is_relative_to(attempt):
        parser.error("artifact exists or lies inside the attempt")
    attempt.mkdir(parents=True, exist_ok=False)
    artifact.parent.mkdir(parents=True, exist_ok=True)
    wall, cpu = time.perf_counter(), time.process_time()
    child_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = dict(
        schema="hepta.structural-widening-launch.v1", status="running",
        source_control_commit=None, source_ref=SOURCE_REF, source_ref_role="Original vendored files, not a full checkout",
        independent_scientific_tasks=0, ci_approval_authority=False, merge_authority=False,
        adoption_authority=False, package_installation_attempted=False, package_download_attempted=False,
        worker_dispatch_attempted=False,
        launcher_arguments=dict(received=received_arguments, effective=effective_arguments,
                                removed_runner_source_argument=removed_source_argument),
        started_at=datetime.now(timezone.utc).isoformat(), python=sys.version,
        python_executable=sys.executable, payload_sha256=PAYLOAD_SHA256)
    code = 2
    sys.dont_write_bytecode = True
    os.environ.update(PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
                      MKL_NUM_THREADS="1", BLIS_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")
    try:
        write_json(attempt / "LAUNCH.json", receipt)
        compressed = base64.b85decode(PAYLOAD_B85.encode())
        if hashlib.sha256(compressed).hexdigest() != PAYLOAD_SHA256:
            raise ValueError("embedded payload hash mismatch")
        payload = json.loads(gzip.decompress(compressed))
        members = {}
        for name, item in payload["files"].items():
            path = PurePosixPath(name)
            if path.is_absolute() or path.as_posix() != name or ".." in path.parts or ".git" in path.parts or "\\" in name:
                raise ValueError("unsafe payload path")
            data = base64.b64decode(item["base64"], validate=True)
            if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
                raise ValueError("payload member hash mismatch")
            members[name] = data
        manifest = json.loads(members["source_manifest.json"])
        protocol = json.loads(members["protocol.json"])
        verified_sources(manifest, members)
        for name, data in members.items():
            path = attempt / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
        if "__file__" in globals() and Path(__file__).is_file():
            launcher = Path(__file__).read_bytes()
            (attempt / "launcher_source.py").write_bytes(launcher)
            receipt["launcher_sha256"] = hashlib.sha256(launcher).hexdigest()
        receipt.update(protocol_sha256=hashlib.sha256(members["protocol.json"]).hexdigest(),
                       runner_sha256=hashlib.sha256(members["run_job.py"]).hexdigest(),
                       source_manifest_sha256=hashlib.sha256(members["source_manifest.json"]).hexdigest(),
                       source_files_verified=len(manifest["files"]), git_objects_verified=len(manifest["git_objects"]),
                       expected_cases=protocol["expected_cases"],
                       expected_physical_optimizer_steps=protocol["expected_physical_optimizer_steps"])
        try:
            import numpy
            receipt.update(numpy=numpy.__version__, numpy_file=numpy.__file__)
        except Exception as error:
            receipt.update(numpy=None, numpy_import_error=f"{type(error).__name__}: {error}")
        compatible = sys.version_info[:2] >= (3, 10) and receipt["numpy"] is not None
        write_json(attempt / "PREFLIGHT.json", dict(
            python=sys.version, python_executable=sys.executable, numpy=receipt["numpy"],
            numpy_file=receipt.get("numpy_file"), compatible=compatible, required_python=">=3.10",
            numpy_policy=protocol["environment"]["numpy_policy"],
            repository_numpy_pin_satisfied=receipt["numpy"] == "2.3.5", package_installation_attempted=False))
        if not compatible:
            receipt["status"] = "rejected_environment"
        else:
            if hasattr(os, "sched_getaffinity"):
                receipt["initial_cpu_affinity"] = sorted(os.sched_getaffinity(0))
                try:
                    os.sched_setaffinity(0, {receipt["initial_cpu_affinity"][0]})
                    receipt["cpu_affinity"] = sorted(os.sched_getaffinity(0))
                except OSError as error:
                    receipt["cpu_affinity_error"] = str(error)
            spec = importlib.util.spec_from_file_location(
                "widening_bounded_executor", attempt / "vendor/scripts/hepta_ci_exec.py")
            executor = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(executor)
            command = [sys.executable, "-B", "-u", str(attempt / "run_job.py")]
            receipt["command"] = command
            receipt["worker_dispatch_attempted"] = True
            write_json(attempt / "LAUNCH.json", receipt)
            execution = executor.execute_logged(
                command, attempt / "worker.stdout.log",
                maximum_bytes=protocol["maximum_stdout_bytes"],
                timeout_seconds=protocol["worker_timeout_seconds"])
            receipt["execution"] = execution
            code = execution["returncode"] if execution["returncode"] >= 0 else 128 - execution["returncode"]
            if execution["timed_out"]:
                code = 124
            elif execution["output_limit_exceeded"]:
                code = code or 1
            result_path = attempt / "output/RESULT.json"
            worker_result = json.loads(result_path.read_text()) if result_path.exists() else {}
            receipt["worker_status"] = worker_result.get("status")
            if code == 0 and worker_result.get("status") != "passed":
                code = 1
            receipt["status"] = "passed" if code == 0 else "failed"
    except BaseException as error:
        code = 130 if isinstance(error, KeyboardInterrupt) else 2
        receipt.update(status="launcher_failed", error=f"{type(error).__name__}: {error}")
        (attempt / "launcher.exception.txt").write_text(traceback.format_exc())
    finally:
        if receipt.get("cpu_affinity") and receipt.get("initial_cpu_affinity"):
            try:
                os.sched_setaffinity(0, set(receipt["initial_cpu_affinity"]))
                receipt["cpu_affinity_restored"] = True
            except OSError as error:
                receipt["cpu_affinity_restore_error"] = str(error)
        if not (attempt / "worker.stdout.log").exists():
            message = ("A worker dispatch was attempted, but no worker log was produced.\n"
                       if receipt["worker_dispatch_attempted"] else "No worker command was dispatched.\n")
            (attempt / "worker.stdout.log").write_text(message)
        if not (attempt / "output/RESULT.json").exists():
            (attempt / "output").mkdir(exist_ok=True)
            write_json(attempt / "output/RESULT.json", dict(
                schema="hepta.structural-widening-result.v1", status=receipt["status"],
                exit_code=code, physical_optimizer_steps=None if receipt["worker_dispatch_attempted"] else 0,
                physical_optimizer_steps_status="unknown after dispatch attempt" if receipt["worker_dispatch_attempted"] else "no dispatch attempted",
                independent_scientific_tasks=0,
                ci_approval_authority=False, adoption_authority=False, error=receipt.get("error")))
        child_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt.update(exit_code=code, launch_wall_seconds=time.perf_counter() - wall,
                       launcher_process_cpu_seconds=time.process_time() - cpu,
                       worker_user_cpu_seconds=child_after.ru_utime - child_before.ru_utime,
                       worker_system_cpu_seconds=child_after.ru_stime - child_before.ru_stime,
                       accounting_scope="Launcher through child reap; worker CPU separately measured; excludes final outer tar creation and remote transport.",
                       finished_at=datetime.now(timezone.utc).isoformat())
        write_json(attempt / "LAUNCH.json", receipt)
    members = []
    for path in sorted(attempt.rglob("*")):
        if path.is_file():
            data = path.read_bytes()
            members.append(dict(path=path.relative_to(attempt).as_posix(), bytes=len(data),
                                sha256=hashlib.sha256(data).hexdigest()))
    write_json(attempt / "ARCHIVE_MEMBERS.json", dict(files=members, excludes=["ARCHIVE_MEMBERS.json"]))
    with artifact.open("xb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as zipped:
            with tarfile.open(fileobj=zipped, mode="w") as tar:
                tar.add(attempt, arcname="structural-widening-attempt")
    data = artifact.read_bytes()
    print(json.dumps(dict(artifact=str(artifact), artifact_sha256=hashlib.sha256(data).hexdigest(),
                          artifact_bytes=len(data), exit_code=code, status=receipt["status"],
                          independent_scientific_tasks=0), sort_keys=True), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
