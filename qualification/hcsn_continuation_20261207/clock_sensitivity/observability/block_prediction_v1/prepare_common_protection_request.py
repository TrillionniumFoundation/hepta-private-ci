"""Freeze exact remote request metadata; do not invoke a remote process."""
import ast
import hashlib
import io
import json
from pathlib import Path
import tarfile
import time

ROOT = Path(__file__).resolve().parent


def main():
    began, cpu = time.perf_counter(), time.process_time()
    wrapper = (ROOT / "launch_common_protection.py").read_bytes()
    compile(ast.parse(wrapper), "launch_common_protection.py", "exec")
    packet = json.loads((ROOT / "COMMON_PROTECTION_SOURCE_PACKET.json").read_bytes())
    raw = Path(packet["path"]).read_bytes()
    if len(raw) != packet["bytes"] or hashlib.sha256(raw).hexdigest() != packet["sha256"]:
        raise ValueError("exact sealed source packet required")
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        if len(archive.getmembers()) != 20:
            raise ValueError("exact source roster")
        pins_raw = archive.extractfile("SOURCE_PINS.json").read()
        if hashlib.sha256(pins_raw).hexdigest() != packet["manifest_sha256"]:
            raise ValueError("source manifest identity")
        pins = json.loads(pins_raw)
        for name, pin in pins["files"].items():
            member = archive.extractfile(name).read()
            if len(member) != pin["bytes"] or hashlib.sha256(member).hexdigest() != pin["sha256"]:
                raise ValueError("complete exact source member")
    request = {"host": "rog", "executable": "/usr/bin/python3", "args": ["-I", "-B", "-u", "-c", wrapper.decode()],
        "cwd": "/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2",
        "env": {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "PYTHONDONTWRITEBYTECODE": "1"},
        "idempotency_key": "ca1a-k20-common-protection-direction-v1-20261208", "timeout_seconds": 180,
        "cpu_quota_percent": 200, "memory_max_bytes": 2147483648, "nice": 10}
    request_raw = (json.dumps(request, indent=2, allow_nan=False) + "\n").encode()
    with (ROOT / "COMMON_PROTECTION_FROZEN_REQUEST.json").open("xb") as stream:
        stream.write(request_raw)
    receipt = {"schema": "hepta.common-protection-launch-static-preflight.v1",
        "source_epoch": packet["source_commit"], "source_manifest_sha256": packet["manifest_sha256"],
        "source_packet_sha256": packet["sha256"], "source_packet_bytes": len(raw),
        "request_bytes": len(request_raw), "request_sha256": hashlib.sha256(request_raw).hexdigest(),
        "wrapper_bytes": len(wrapper), "wrapper_sha256": hashlib.sha256(wrapper).hexdigest(),
        "wrapper_AST_compile": "PASS", "wrapper_invoked": False, "NumPy_imported": False,
        "NPZ_opened": 0, "predictive_fits": 0, "KKT_solves": 0, "new_directions": 0,
        "remote_calls": 0, "status": "SEALED_NOT_INVOKED_REQUIRES_ROOT_EXECUTION_AUTHORIZATION",
        "wall_seconds": time.perf_counter() - began, "CPU_seconds": time.process_time() - cpu}
    with (ROOT / "COMMON_PROTECTION_REQUEST_PREFLIGHT.json").open("x") as stream:
        json.dump(receipt, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
