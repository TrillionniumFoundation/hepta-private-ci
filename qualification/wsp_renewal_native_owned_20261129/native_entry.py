"""Lower the qualified child's budget, verify its capsule, run one frozen probe."""
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import runpy
import sys
import time

START = time.monotonic()

def read(path, expected, cap=32 << 20):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("source symlink")
    with path.open("rb") as stream:
        raw = stream.read(cap + 1)
    if len(raw) > cap or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("complete source identity")
    return raw

def main():
    resource.setrlimit(resource.RLIMIT_CPU, (180, 185))
    request_path, request_sha, owner_protocol_sha = sys.argv[1:4]
    owner_protocol = json.loads(read(Path(__file__).parent/"OWNER_PROTOCOL.json", owner_protocol_sha, 65536))
    archive_path = Path(__file__).parent/"native_artifacts.py"
    read(archive_path, owner_protocol["local_sources"]["native_artifacts.py"])
    archive_spec = importlib.util.spec_from_file_location("_native_archive", archive_path)
    archive_module = importlib.util.module_from_spec(archive_spec)
    archive_spec.loader.exec_module(archive_module)
    def budget():
        own = resource.getrusage(resource.RUSAGE_SELF)
        children = resource.getrusage(resource.RUSAGE_CHILDREN)
        if own.ru_utime+own.ru_stime+children.ru_utime+children.ru_stime > 180 or time.monotonic()-START > 240:
            raise TimeoutError("complete native child budget")
    request = json.loads(read(request_path, request_sha, 65536))
    profile = json.loads(read(request["profile"]["path"], request["profile"]["sha256"]))
    helper = request["numeric_helper"]
    read(helper["path"], helper["sha256"])
    spec = importlib.util.spec_from_file_location("_native_owned_numeric", helper["path"])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    control = Path(request["data"]) / "numeric/mxcsr.so"
    read(control, request["numeric_reader_sha256"])
    actual = module.runtime_record(control, request["numeric_reader_sha256"])
    expected = profile["numeric_capsule"]
    without_sticky = lambda x: {k: v for k, v in x.items() if k != "mxcsr_hex"}
    if without_sticky(actual) != without_sticky(expected):
        raise ValueError("qualified numerical capsule changed")
    program = request["program"]
    read(program["path"], program["sha256"])
    read(Path(program["path"]).parent / "PROTOCOL.json", request["protocol_sha256"])
    config_path = Path(request["owned_root"]) / "CONFIG.json"
    config = {"data": request["data"], "native": request["native"]["path"],
              "output": str(Path(request["owned_root"]) / "attempt")}
    raw = (json.dumps(config, sort_keys=True, separators=(",", ":")) + "\n").encode()
    import os
    with config_path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(config_path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    sys.argv = [program["path"], "--config", str(config_path),
                "--protocol-sha256", request["protocol_sha256"]]
    program_exit = 0
    try:
        runpy.run_path(program["path"], run_name="__main__")
    except SystemExit as exc:
        program_exit = exc.code
    result = json.loads(archive_module.read(Path(request["owned_root"])/"attempt/RESULT.json"))
    budget()
    archive_module.package(request["owned_root"], result, request["protocol_sha256"], budget)
    budget()
    if program_exit:
        raise SystemExit(program_exit)

if __name__ == "__main__":
    main()
