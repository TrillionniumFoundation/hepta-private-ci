"""One guarded process for a complete streamed link; no ELF output algorithm."""
import hashlib
import json
from pathlib import Path
import resource
import stat
import struct
import subprocess
import sys
import time

CAPACITY, MAX_OBJECT, MAX_ARTIFACT = 1 << 20, (1 << 20) + 1024, 2 << 20
HERE = Path(__file__).resolve().parent
LIMITS = {
    resource.RLIMIT_CPU: (10, 10), resource.RLIMIT_AS: (256 << 20, 256 << 20),
    resource.RLIMIT_STACK: (8 << 20, 8 << 20), resource.RLIMIT_FSIZE: (16 << 20, 16 << 20),
    resource.RLIMIT_NOFILE: (32, 32), resource.RLIMIT_CORE: (0, 0),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate invocation field")
        result[key] = value
    return result



def bounded(path, maximum):
    path = Path(path)
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > maximum:
        raise ValueError("bounded regular input required")
    with path.open("rb") as stream:
        data = stream.read(maximum + 1)
    if len(data) > maximum:
        raise ValueError("input grew beyond its closed extent")
    return data


def invoke(image, expected_image_sha256, source, directory, *, fd_profile=None, fd_adapter=None):
    started = time.monotonic()
    deadline = started + 20
    def check_deadline():
        if time.monotonic() >= deadline:
            raise TimeoutError("complete shared invocation exceeded 20 seconds")
    image, source, directory = Path(image), Path(source), Path(directory)
    image_bytes, policy_bytes = bounded(image, 4 * CAPACITY), bounded(source, MAX_OBJECT)
    adapter_bytes = b""
    if fd_profile is None:
        if fd_adapter is not None:
            raise ValueError("FD adapter requires its closed packet profile")
        source_bytes = policy_bytes
    else:
        if type(fd_profile) is not int or fd_profile not in (1, 2):
            raise ValueError("unknown FD packet profile")
        if fd_adapter is not None:
            adapter_bytes = bounded(fd_adapter, 1176)
        source_bytes = struct.pack("<8sQQQ", b"HIAFDL01", fd_profile,
                                   len(adapter_bytes), len(policy_bytes)) + adapter_bytes + policy_bytes
    check_deadline()
    if sha(image_bytes) != expected_image_sha256:
        raise ValueError("selected flat image differs")
    if not 0 < len(image_bytes) <= 4 * CAPACITY or not 64 <= len(source_bytes) <= MAX_OBJECT:
        raise ValueError("closed native input extent differs")
    observer = bounded(HERE / "child.py", CAPACITY)
    check_deadline()
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "observer.py").write_bytes(observer)
    (directory / "input.o").write_bytes(source_bytes)
    request = {
        "schema": "codex.hia.shared-stream-request.v1", "image": str(image.resolve(strict=True)),
        "image_sha256": expected_image_sha256, "source": str((directory / "input.o").resolve(strict=True)),
        "source_sha256": sha(source_bytes), "output": str((directory / "output.partial.bin").resolve()),
    }
    raw = (json.dumps(request, indent=2, sort_keys=True) + "\n").encode()
    (directory / "request.json").write_bytes(raw)
    command = [sys.executable, "-B", str(directory / "observer.py"), str(directory / "request.json")]
    result_record = {
        "schema": "codex.hia.shared-stream-driver.v1", "status": "running",
        "command": command, "request_sha256": sha(raw), "observer_sha256": sha(observer),
        "image_sha256": expected_image_sha256, "source_sha256": sha(source_bytes),
        "budget_wall_seconds": 20, "budget_cpu_seconds": 10, "segments_share_one_process": True,
        "runtime_python": True, "runtime_linker": False,
        "budget_scope": "one child CPU limit for all windows; cumulative invoke wall deadline includes host custody",
        "bounded_host_reads": True,
    }
    try:
        check_deadline()
        with (directory / "stdout").open("xb") as stdout, (directory / "stderr").open("xb") as stderr:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("complete shared invocation exceeded 20 seconds before launch")
            result = subprocess.run(command, stdout=stdout, stderr=stderr, timeout=remaining)
        result_record["returncode"] = result.returncode
        if result.returncode != 0:
            raise RuntimeError("native shared stream failed: " + bounded(directory / "stderr", CAPACITY).decode(errors="replace")[-2000:])
        invocation = json.loads(bounded(directory / "stdout", CAPACITY), object_pairs_hook=unique)
        expected = {
            "schema": "codex.hia.shared-stream-invocation.v1", "status": "returned",
            "request_sha256": sha(raw), "image_sha256": expected_image_sha256,
            "source_sha256": sha(source_bytes), "source_bytes": len(source_bytes),
            "input_unchanged": True, "dumpable": 0, "per_buffer_capacity": CAPACITY,
            "maximum_workspace_bytes": 256 + max(0, len(source_bytes) - CAPACITY),
            "one_process_for_complete_operation": True, "per_segment_limit_reset": False,
            "runtime_python": True, "runtime_linker": False, "forbidden_compiler_modules_loaded": [],
            "limits": {str(number): list(value) for number, value in LIMITS.items()},
        }
        if any(type(invocation.get(key)) is not type(value) or invocation[key] != value for key, value in expected.items()):
            raise RuntimeError("native shared invocation custody, limits or status differs")
        output = directory / "output.partial.bin"
        with output.open("rb") as stream:
            data = stream.read(MAX_ARTIFACT + 1)
        size = invocation.get("output_bytes")
        if type(size) is not int or not 0 < size <= MAX_ARTIFACT or len(data) != size or sha(data) != invocation.get("output_sha256"):
            raise RuntimeError("native shared complete output differs")
        chunks = invocation.get("chunks")
        if not isinstance(chunks, list) or not 1 <= len(chunks) <= 2:
            raise RuntimeError("native shared chunk inventory differs")
        offset = 0
        for chunk in chunks:
            written = chunk.get("written")
            if (type(written) is not int or written != min(CAPACITY, size - offset)
                    or chunk.get("offset") != offset or chunk.get("total") != size
                    or chunk.get("pid") != invocation.get("pid")
                    or chunk.get("process_start_ticks") != invocation.get("process_start_ticks")
                    or chunk.get("input_unchanged") is not True
                    or chunk.get("request_tail_guards_unchanged") is not True
                    or chunk.get("sha256") != sha(data[offset:offset + written])):
                raise RuntimeError("native shared segment sequence or process identity differs")
            offset += written
        if offset != size:
            raise RuntimeError("native shared segment stream is truncated")
        if (bounded(image, 4 * CAPACITY) != image_bytes or bounded(source, MAX_OBJECT) != policy_bytes
                or fd_adapter is not None and bounded(fd_adapter, 1176) != adapter_bytes):
            raise RuntimeError("selected image or source changed")
        if bounded(HERE / "child.py", CAPACITY) != observer or bounded(directory / "observer.py", CAPACITY) != observer:
            raise RuntimeError("stream observer changed")
        if bounded(directory / "input.o", MAX_OBJECT) != source_bytes or bounded(directory / "request.json", 65536) != raw:
            raise RuntimeError("captured stream request changed")
        (directory / "invocation.json").write_text(json.dumps(invocation, indent=2, sort_keys=True) + "\n")
        check_deadline()
        result_record.update(status="returned", output_bytes=size, output_sha256=sha(data),
                             chunks=len(chunks), invocation_sha256=sha(bounded(directory / "invocation.json", CAPACITY)))
        return result_record, data
    except BaseException as error:
        result_record.update(status="failed", error=type(error).__name__ + ": " + str(error))
        raise
    finally:
        successful = result_record["status"] == "returned"
        result_record["elapsed_seconds"] = time.monotonic() - started
        for name in ("stdout", "stderr"):
            path = directory / name
            if path.exists():
                result_record[name + "_sha256"] = sha(bounded(path, CAPACITY))
        expired = time.monotonic() >= deadline
        if successful and expired:
            result_record.update(status="failed", error="TimeoutError: complete invocation exceeded 20 seconds")
        (directory / "driver.json").write_text(json.dumps(result_record, indent=2, sort_keys=True) + "\n")
        if successful and (expired or time.monotonic() >= deadline):
            result_record.update(status="failed", error="TimeoutError: complete invocation exceeded 20 seconds",
                                 elapsed_seconds=time.monotonic() - started)
            (directory / "driver.json").write_text(json.dumps(result_record, indent=2, sort_keys=True) + "\n")
            raise TimeoutError("complete shared invocation exceeded 20 seconds")
