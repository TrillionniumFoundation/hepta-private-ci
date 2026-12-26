"""One separately authorized isolated wheel deployment; no Hepta or SMT."""
import argparse
from email.parser import BytesParser
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import signal
import stat
import subprocess
import sys
import time
import traceback
import urllib.request
import zipfile

ENTERED = time.monotonic()
WORK_DEADLINE = ENTERED + 270
HERE = Path(__file__).resolve().parent
BASE_PYTHON = "/usr/bin/python3.14"
BASE_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
WHEEL_NAME = "z3_solver-4.15.4.0-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl"
WHEEL_URL = "https://files.pythonhosted.org/packages/21/c9/bb51a96af0091324c81b803f16c49f719f9f6ea0b0bb52200f5c97ec4892/" + WHEEL_NAME
WHEEL_SHA = "7e103a6f203f505b8b8b8e5c931cc407c95b61556512d4921c1ddc0b3f41b08e"
OUTPUT = Path("/home/qian-qi/work/ndu-hia-z3-deployment-29c21622-20261225-v1/first_deployment_v1")
DOWNLOAD_LIMIT, EXPANDED_LIMIT = 32 << 20, 256 << 20

def remaining():
    value = WORK_DEADLINE - time.monotonic()
    if value <= 0:
        raise TimeoutError("deployment work deadline expired; no next operation")
    return value

def source_identity(expected):
    raw = (HERE / "SOURCE_MANIFEST.json").read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("deployment source manifest differs")
    manifest = json.loads(raw)
    for name, row in manifest["files"].items():
        path = HERE / name
        if path.is_symlink() or not path.resolve().is_relative_to(HERE) or not path.is_file():
            raise ValueError("unsafe deployment source member")
        data = path.read_bytes()
        if len(data) != row["bytes"] or sha256(data).hexdigest() != row["sha256"]:
            raise ValueError("deployment source bytes differ")
    return manifest, raw

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("the fixed wheel URL must not redirect")

def download(root, write_json):
    wheel = root / WHEEL_NAME
    write_json(root / "DOWNLOAD_INTENT.json", {
        "url": WHEEL_URL, "expected_sha256": WHEEL_SHA, "limit_bytes": DOWNLOAD_LIMIT})
    remaining()
    opener = urllib.request.build_opener(NoRedirect())
    request = urllib.request.Request(WHEEL_URL, headers={"User-Agent": "Hepta-isolated-dependency/1"})
    with opener.open(request, timeout=min(10.0, remaining())) as response:
        headers = {"status": response.status, "url": response.geturl(),
                   "content_length": response.headers.get("Content-Length")}
        write_json(root / "DOWNLOAD_HEADERS.json", headers)
        if response.status != 200 or response.geturl() != WHEEL_URL:
            raise ValueError("fixed official download response differs")
        length = headers["content_length"]
        if length is not None and not 0 < int(length) < DOWNLOAD_LIMIT:
            raise ValueError("download Content-Length exceeds the strict admission")
        h, total, eof = sha256(), 0, False
        with wheel.open("xb", buffering=0) as output:
            try:
                while total < DOWNLOAD_LIMIT:
                    remaining()
                    block = response.read1(min(1 << 20, DOWNLOAD_LIMIT - total))
                    if not block:
                        eof = True
                        break
                    view = memoryview(block)
                    written = 0
                    while written < len(block):
                        count = output.write(view[written:])
                        if count is None or not 0 < count <= len(block) - written:
                            raise OSError("wheel write made no progress")
                        written += count
                    h.update(block)
                    total += len(block)
            finally:
                os.fsync(output.fileno())
        row = {"bytes": total, "sha256": h.hexdigest(), "eof_observed": eof}
        write_json(root / "DOWNLOAD_RETURNED.json", row)
        if not eof or (length is not None and total != int(length)) or h.hexdigest() != WHEEL_SHA:
            raise ValueError("fixed wheel bytes differ or download admission exhausted")
    return wheel

def inspect_wheel(wheel, root, write_json):
    rows, expanded = {}, 0
    with zipfile.ZipFile(wheel) as source:
        infos = source.infolist()
        if not 1 <= len(infos) <= 4096:
            raise ValueError("wheel entry count outside fixed admission")
        for item in infos:
            remaining()
            name = item.filename
            path = Path(name)
            if (not name or path.is_absolute() or ".." in path.parts or "\\" in name
                    or name in rows or stat.S_ISLNK(item.external_attr >> 16)):
                raise ValueError("unsafe wheel member")
            expanded += item.file_size
            if expanded > EXPANDED_LIMIT:
                raise ValueError("wheel declared expansion exceeds 256 MiB")
            h, count = sha256(), 0
            with source.open(item) as stream:
                while block := stream.read(1 << 20):
                    remaining()
                    count += len(block)
                    if count > item.file_size or count > EXPANDED_LIMIT:
                        raise ValueError("wheel actual expansion exceeds its admitted size")
                    h.update(block)
            if count != item.file_size:
                raise ValueError("wheel member size differs")
            rows[name] = {"bytes": count, "sha256": h.hexdigest(), "crc32": item.CRC}
        metadata_names = [name for name in rows if name.endswith(".dist-info/METADATA")]
        if len(metadata_names) != 1:
            raise ValueError("wheel distribution metadata is ambiguous")
        if rows[metadata_names[0]]["bytes"] > 1 << 20:
            raise ValueError("wheel metadata exceeds the fixed 1 MiB admission")
        metadata = BytesParser().parsebytes(source.read(metadata_names[0]))
        if metadata.get("Name", "").lower().replace("_", "-") != "z3-solver" or metadata.get("Version") != "4.15.4.0":
            raise ValueError("wheel distribution metadata differs")
    write_json(root / "WHEEL_INSPECTION.json", {"files": rows, "expanded_bytes": expanded,
               "max_expanded_bytes": EXPANDED_LIMIT, "wheel_sha256": WHEEL_SHA})

def run_stage(root, label, argv, job, environment, io, observe_job, require_same_job):
    started = time.monotonic()
    state = {"label": label, "argv": argv, "runtime_job": job, "launch_attempts": 0}
    io.write_json(root / (label + ".INTENT.json"), state)
    process, stdout, stderr, caught = None, None, None, None
    errors = []
    try:
        stdout = (root / (label + ".stdout.bin")).open("xb", buffering=0)
        stderr = (root / (label + ".stderr.bin")).open("xb", buffering=0)
        require_same_job(job, observe_job(os.environ))
        require_same_job(job, observe_job(environment))
        timeout = remaining()
        process = subprocess.Popen(argv, stdout=stdout, stderr=stderr,
                                   env=environment, start_new_session=True)
        state.update(launch_attempts=1, pid=process.pid, wait_seconds=timeout)
        state["returncode"] = process.wait(timeout=remaining())
    except BaseException as exc:
        caught = exc
        state["error"] = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
                state["returncode"] = process.wait(timeout=5)
            except BaseException as exc:
                errors.append({"phase": "termination", "type": type(exc).__name__, "message": str(exc)})
        for stream, name in ((stdout, "stdout"), (stderr, "stderr")):
            if stream is not None:
                for phase, action in (("fsync", lambda s=stream: os.fsync(s.fileno())),
                                      ("close", lambda s=stream: s.close())):
                    try:
                        action()
                    except BaseException as exc:
                        errors.append({"phase": name + "_" + phase,
                                       "type": type(exc).__name__, "message": str(exc)})
        for name in ("stdout", "stderr"):
            try:
                path = root / (label + "." + name + ".bin")
                state[name] = io.digest_file(path) if path.exists() else None
            except BaseException as exc:
                errors.append({"phase": name + "_identity",
                               "type": type(exc).__name__, "message": str(exc)})
        state["finalization_errors"] = list(errors)
        state["wall_seconds_before_return_record"] = time.monotonic() - started
        try:
            io.write_json(root / (label + ".RETURNED.json"), state)
        except BaseException as exc:
            errors.append({"phase": "returned_write", "type": type(exc).__name__, "message": str(exc)})
        for row in errors:
            print(json.dumps({"stage": label, **row}), file=sys.stderr, flush=True)
    if caught is not None:
        raise caught
    if state.get("returncode") != 0 or errors:
        raise RuntimeError("deployment stage or its preservation did not succeed")
    require_same_job(job, observe_job(os.environ))
    return state

def main(args):
    manifest, source_raw = source_identity(args.source_manifest)
    sys.path.insert(0, str(HERE))
    import deployment_io as io
    from runtime_job_identity import observe_job, require_same_job
    root = Path(args.output)
    if root != OUTPUT or root.resolve(strict=False) != OUTPUT:
        raise ValueError("only the fixed new work output is admitted")
    root.mkdir(exist_ok=False)
    state = {"schema": "hia.isolated-z3.deployment.v1", "commit": args.commit,
             "source_manifest_sha256": args.source_manifest, "retry_count": 0,
             "work_completed": False, "solver_checks": 0, "hepta_imports": 0,
             "z3_imports": 0, "native_calls": 0, "system_install_requested": False}
    job, error, errors, archive = None, None, [], None
    try:
        if len(args.commit) != 40 or any(c not in "0123456789abcdef" for c in args.commit):
            raise ValueError("root must supply the actual source publication commit")
        job = observe_job(os.environ)
        io.write_json(root / "RUNTIME_JOB_BEFORE.json", job)
        if (str(Path(sys.executable).resolve()) != BASE_PYTHON
                or io.digest_file(BASE_PYTHON)["sha256"] != BASE_SHA
                or platform.python_version() != "3.14.4"
                or platform.python_implementation() != "CPython"
                or platform.system() != "Linux" or platform.machine() not in ("x86_64", "amd64")
                or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode):
            raise ValueError("fixed base interpreter or invocation differs")
        if os.getpriority(os.PRIO_PROCESS, 0) != 15:
            raise ValueError("the normal operator caller must select nice 15")
        free = shutil.disk_usage(root).free
        if free < 1 << 30:
            raise ValueError("less than 1 GiB free before deployment")
        stdlib = {}
        for name in ("venv", "ensurepip"):
            spec = importlib.util.find_spec(name)
            if spec is None or spec.origin is None:
                raise ValueError("standard venv/ensurepip unavailable; no bootstrap fallback")
            stdlib[name] = {"path": spec.origin, **io.digest_file(spec.origin)}
        io.write_json(root / "ADMISSION.json", {
            **state, "runtime_job": job, "base_python": BASE_PYTHON,
            "base_python_sha256": BASE_SHA, "free_bytes": free, "stdlib": stdlib,
            "requested_normal_host_limits": {"wall_seconds": 300, "memory_bytes": 1 << 30,
                                             "cpu_quota_percent": 100, "nice": 15},
            "actual_process_limits": {name: list(resource.getrlimit(getattr(resource, name)))
                for name in ("RLIMIT_AS", "RLIMIT_CPU", "RLIMIT_FSIZE", "RLIMIT_NOFILE", "RLIMIT_CORE")}})
        for name in manifest["files"]:
            io.write_bytes(root / "source" / name, (HERE / name).read_bytes())
        io.write_bytes(root / "source" / "SOURCE_MANIFEST.json", source_raw)
        wheel = download(root, io.write_json)
        inspect_wheel(wheel, root, io.write_json)
        venv = root / "venv"
        (root / "tmp").mkdir()
        environment = dict(os.environ)
        environment.update(TMPDIR=str(root / "tmp"), PYTHONDONTWRITEBYTECODE="1")
        run_stage(root, "01_venv", [BASE_PYTHON, "-I", "-S", "-B", "-m", "venv",
                  "--copies", str(venv)], job, environment, io, observe_job, require_same_job)
        python = venv / "bin" / "python"
        config = (venv / "pyvenv.cfg").read_text()
        if (python.is_symlink() or python.stat().st_nlink != 1
                or io.digest_file(python)["sha256"] != BASE_SHA
                or "include-system-site-packages = false" not in config):
            raise ValueError("venv copies or system-site isolation differs")
        requirement = str(wheel) + " --hash=sha256:" + WHEEL_SHA + "\n"
        io.write_bytes(root / "requirements.lock.txt", requirement.encode())
        run_stage(root, "02_pip", [str(python), "-I", "-B", "-m", "pip",
            "--isolated", "--disable-pip-version-check", "install",
            "--no-index", "--no-deps", "--no-cache-dir", "--no-compile",
            "--only-binary=:all:", "--require-hashes", "-r", str(root / "requirements.lock.txt")],
            job, environment, io, observe_job, require_same_job)
        installed = io.snapshot(venv)
        io.write_json(root / "VENV_INSTALLED_MANIFEST.json", installed)
        if installed["total_bytes"] > EXPANDED_LIMIT:
            raise ValueError("installed venv exceeds the fixed 256 MiB prefix admission")
        run_stage(root, "03_metadata", [str(python), "-I", "-B",
            str(root / "source" / "installed_metadata_probe.py"), "--venv", str(venv),
            "--runtime-job-id", job["job_id"], "--base-python-sha256", BASE_SHA],
            job, environment, io, observe_job, require_same_job)
        returned_path = root / "03_metadata.stdout.bin"
        if returned_path.stat().st_size > 4 << 20:
            raise ValueError("installed metadata response exceeds admission")
        metadata = json.loads(returned_path.read_bytes())
        if (metadata.get("metadata_verified") is not True or metadata.get("version") != "4.15.4.0"
                or metadata.get("z3_imported") is not False or metadata.get("hepta_imported") is not False):
            raise ValueError("installed metadata contract differs")
        require_same_job(job, metadata["runtime_job"])
        if io.digest_file(wheel)["sha256"] != WHEEL_SHA:
            raise ValueError("retained wheel changed during installation")
        state.update(work_completed=True, python_executable=str(python),
                     installed_metadata=metadata, runtime_job=job)
        io.write_json(root / "RESULT.json", state)
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        state["error"] = error
    finally:
        def preserve_after():
            after = observe_job(os.environ)
            io.write_json(root / "RUNTIME_JOB_AFTER.json", after)
            require_same_job(job, after)
            if io.digest_file(BASE_PYTHON)["sha256"] != BASE_SHA:
                raise ValueError("base Python changed")
        for label, action in (
            ("runtime_job_after", preserve_after),
            ("failure", lambda: io.write_json(root / "FAILURE.json", error) if error else None),
            ("execution", lambda: io.write_json(root / "EXECUTION.json", {
                **state, "error": error, "finalization_errors": list(errors),
                "wall_seconds_before_archive": time.monotonic() - ENTERED})),
            ("manifest", lambda: io.write_json(root / "FILE_MANIFEST.json", {
                **io.snapshot(root), "finalization_errors": list(errors)}))):
            try:
                action()
            except BaseException as exc:
                row = {"phase": label, "type": type(exc).__name__, "message": str(exc)}
                errors.append(row)
                print(json.dumps(row), file=sys.stderr, flush=True)
        try:
            archive = io.archive(root, root.with_name(root.name + ".original.zip"))
        except BaseException as exc:
            row = {"phase": "archive", "type": type(exc).__name__, "message": str(exc)}
            errors.append(row)
            print(json.dumps(row), file=sys.stderr, flush=True)
        passed = bool(state["work_completed"]) and error is None and not errors
        receipt = {"passed": passed, "execution": state, "error": error,
                   "finalization_errors": list(errors), "archive": archive,
                   "wall_seconds_before_receipt": time.monotonic() - ENTERED,
                   "metadata_lock_or_scientific_authorization": False}
        try:
            io.write_json(root.with_name(root.name + ".receipt.json"), receipt)
        except BaseException as exc:
            errors.append({"phase": "receipt", "type": type(exc).__name__, "message": str(exc)})
            print(json.dumps(errors[-1]), file=sys.stderr, flush=True)
        print(json.dumps({"passed": passed and not errors, "output": str(root),
                          "archive": archive, "finalization_errors": errors}), flush=True)
    return 0 if state["work_completed"] and error is None and not errors else 1

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("commit", "source-manifest", "output"):
        parser.add_argument("--" + key, required=True)
    raise SystemExit(main(parser.parse_args()))
