"""Standard-library transport, logging and archive helpers; no science imports."""
import base64
import contextlib
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import runpy
import sys
import time
import traceback
import urllib.parse
import urllib.request
import zipfile
import zlib

OUTPUTS = ("torch_qualification_results.zip", "execution_status.json",
           "runner_stdout.txt", "runner_stderr.txt")
CAP = 33554432


def identity(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def write_json(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2,
                                    allow_nan=False)+"\n", encoding="utf-8")


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def failure(error):
    message = re.sub(r"(?<![A-Za-z0-9])/(?:[^\s'\"]+/)*([^\s'\"]+)",
                     r"<path>/\1", str(error))
    return dict(type=type(error).__name__, message=message,
                frames=[dict(file=Path(x.filename).name, line=x.lineno,
                             function=x.name)
                        for x in traceback.extract_tb(error.__traceback__)])


def materialize(config, payload, root):
    compressed = base64.b64decode(payload, validate=True)
    decoder = zlib.decompressobj()
    raw = decoder.decompress(compressed, config["source_bundle"]["bytes"]+1)
    if (not decoder.eof or decoder.unused_data or decoder.unconsumed_tail
            or len(raw) != config["source_bundle"]["bytes"]
            or hashlib.sha256(raw).hexdigest() != config["source_bundle"]["sha256"]):
        raise ValueError("Embedded source bundle differs")
    sources = json.loads(raw)
    if set(sources) != set(config["embedded_sources"]):
        raise ValueError("Embedded source inventory differs")
    for name, text in sources.items():
        relative = PurePosixPath(name)
        if (relative.is_absolute() or ".." in relative.parts
                or len(relative.parts) != 2 or relative.as_posix() != name):
            raise ValueError("Unsafe source path")
        data = text.encode("utf-8")
        expected = config["embedded_sources"][name]
        if dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest()) != expected:
            raise ValueError("Embedded source bytes differ: "+name)
        path = root.joinpath(*relative.parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as handle:
            handle.write(data)
    return {name: identity(root/name) for name in sources}


def download(spec, destination):
    parsed = urllib.parse.urlparse(spec["url"])
    if parsed.scheme != "https" or parsed.hostname != "raw.githubusercontent.com":
        raise ValueError("Only the frozen public raw GitHub source is allowed")
    count = 0
    with urllib.request.urlopen(spec["url"], timeout=60) as response:
        if urllib.parse.urlparse(response.geturl()).hostname != parsed.hostname:
            raise ValueError("Download host changed")
        received_url = response.geturl()
        with Path(destination).open("xb") as target:
            while True:
                chunk = response.read(min(1048576, spec["bytes"]+1-count))
                if not chunk:
                    break
                target.write(chunk)
                count += len(chunk)
                if count > spec["bytes"]:
                    raise ValueError("Frozen download exceeded its exact size")
    result = identity(destination)
    if result != {key: spec[key] for key in ("bytes", "sha256")}:
        raise ValueError("Frozen download identity differs")
    return dict(result, requested_url=spec["url"], received_url=received_url)


def prerequisite(spec, container, destination):
    if spec.get("member") is None:
        raw = Path(container).read_bytes()
    else:
        with zipfile.ZipFile(container) as archive:
            if archive.namelist() != [spec["member"]] or archive.testzip() is not None:
                raise ValueError("Prerequisite container member or CRC differs")
            raw = archive.read(spec["member"])
    actual = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    if actual != spec["raw_identity"]:
        raise ValueError("Prerequisite original JSON identity differs")
    if json.loads(raw).get("passed") is not True:
        raise ValueError("Retained independent VJP audit did not pass")
    Path(destination).write_bytes(raw)
    return actual

def metadata_readback(expected):
    packages = {}
    for name in expected["packages"]:
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    observed = dict(python=platform.python_version(), packages=packages,
                    torch_already_imported="torch" in sys.modules,
                    torch_import_performed=False)
    spec = importlib.util.find_spec("torch")
    observed["torch_spec_found"] = spec is not None
    observed["passed"] = (observed["python"] == expected["python"]
        and packages == expected["packages"] and spec is not None
        and not observed["torch_already_imported"])
    return observed


class Tee:
    """Python mirror; provider stdout/stderr remain authoritative FD logs."""
    def __init__(self, original, destination):
        self.original, self.destination = original, destination

    def write(self, text):
        self.destination.write(text)
        self.destination.flush()
        return self.original.write(text)

    def flush(self):
        self.destination.flush()
        self.original.flush()

    def __getattr__(self, name):
        return getattr(self.original, name)


def run_frozen(script, arguments, stdout_path, stderr_path):
    argv_before = sys.argv
    started, error = time.perf_counter(), None
    with Path(stdout_path).open("w", encoding="utf-8") as stdout:
        with Path(stderr_path).open("w", encoding="utf-8") as stderr:
            with contextlib.redirect_stdout(Tee(sys.stdout, stdout)):
                with contextlib.redirect_stderr(Tee(sys.stderr, stderr)):
                    try:
                        sys.argv = [str(script), *arguments]
                        runpy.run_path(str(script), run_name="__main__")
                        exit_code = 0
                    except SystemExit as stopped:
                        exit_code = 0 if stopped.code is None else (
                            stopped.code if type(stopped.code) is int else 1)
                        if exit_code:
                            error = dict(type="SystemExit", exit_code=exit_code)
                    except BaseException as caught:
                        exit_code, error = 1, failure(caught)
                        traceback.print_exc()
                    finally:
                        sys.argv = argv_before
    return dict(exit_code=exit_code, error=error,
                wall_seconds=time.perf_counter()-started)


def package_envelope(directory, target):
    files = sorted(p for p in directory.rglob("*") if p.is_file())
    manifest = {p.relative_to(directory).as_posix(): identity(p) for p in files}
    temporary = Path(target).with_suffix(".tmp")
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in files:
            if path.is_symlink():
                raise ValueError("Envelope symlinks are forbidden")
            archive.write(path, path.relative_to(directory).as_posix())
        archive.writestr("FILE_MANIFEST.json", json.dumps(
            dict(files=manifest, self_and_archive_excluded=True),
            sort_keys=True, indent=2)+"\n")
    with zipfile.ZipFile(temporary) as archive:
        if archive.testzip() is not None:
            raise ValueError("Envelope CRC failed")
        if set(archive.namelist()) != set(manifest) | {"FILE_MANIFEST.json"}:
            raise ValueError("Envelope membership differs")
        for name, expected in manifest.items():
            raw = archive.read(name)
            if dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()) != expected:
                raise ValueError("Envelope member identity differs")
    temporary.replace(target)
    return identity(target)


def final_status(status, cwd):
    """Count the final status itself; metadata growth cannot escape the cap."""
    status["artifact_complete_within_profile"] = True
    status["declared_artifact_total_bytes"] = 0
    path = cwd/OUTPUTS[1]
    for _ in range(12):
        write_json(path, status)
        total = sum((cwd/name).stat().st_size for name in OUTPUTS)
        if total > CAP and status["artifact_complete_within_profile"]:
            status.update(phase="artifact_capacity_failed_hold_runtime",
                          artifact_complete_within_profile=False,
                          original_artifact_preserved=True)
        elif total == status["declared_artifact_total_bytes"]:
            return total
        status["declared_artifact_total_bytes"] = total
    raise ValueError("Final artifact accounting did not reach a fixed point")

def identity_snapshot(root, names):
    result = {}
    for name in sorted(names):
        path = Path(root)/name
        if path.is_symlink() or not path.is_file():
            result[name] = dict(error="not_a_regular_file_or_missing")
            continue
        try:
            result[name] = identity(path)
        except OSError as error:
            result[name] = dict(error=type(error).__name__)
    return result
