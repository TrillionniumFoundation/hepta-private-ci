"""Public source entry: materialize frozen bytes, launch a fresh OS driver."""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import zlib

PAYLOADS = __PAYLOADS__


def main():
    work = Path.cwd() / "finite_census_interval_work"
    work.mkdir(mode=0o700, exist_ok=False)
    control = work / "control"
    control.mkdir(mode=0o700)
    if set(PAYLOADS) != {"TRANSPORT_DRIVER.py", "transport_io.py",
                         "baseline_setup_supervisor_v1.py", "SCIENCE_CHILD.py", "PACKET.json"}:
        raise ValueError("fixed public entry payload names")
    for name, item in PAYLOADS.items():
        data = zlib.decompress(base64.b64decode(item["zlib_b64"], validate=True))
        if (len(data), hashlib.sha256(data).hexdigest()) != (item["bytes"], item["sha256"]):
            raise ValueError("embedded public payload identity")
        if len(data) > 1 * 1024 * 1024:
            raise ValueError("bounded embedded payload")
        with (control / name).open("xb") as stream:
            stream.write(data)
    argv = [sys.executable, "-I", "-S", "-B", str(control / "TRANSPORT_DRIVER.py"),
            "--packet", str(control / "PACKET.json"), "--packet-sha256",
            PAYLOADS["PACKET.json"]["sha256"], "--work", str(work)]
    # All process resource changes occur in the independent driver, never in a
    # resident notebook kernel. The installed public runner enforces the task wall.
    child = subprocess.Popen(argv, cwd=work, stdin=subprocess.DEVNULL)
    code = child.wait()
    print(json.dumps({"schema": "hepta.finite-census-interval-public-entry.v1",
                      "driver_returncode": code, "driver_pid": child.pid,
                      "resident_kernel_limits_modified": False}), flush=True)
    if code:
        raise RuntimeError("frozen finite-census interval driver failed; retained evidence unchanged")


if __name__ == "__main__":
    main()
