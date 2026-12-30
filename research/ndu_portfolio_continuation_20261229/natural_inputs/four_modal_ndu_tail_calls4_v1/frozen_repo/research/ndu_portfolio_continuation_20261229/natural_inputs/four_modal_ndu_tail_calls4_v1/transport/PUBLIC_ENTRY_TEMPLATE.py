"""Source-only entry; scientific supervision runs in a new OS process."""
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zlib


def main():
    root = Path.cwd().resolve()
    bootstrap = root / "four_modal_ndu_tail_calls4_ca8ebade3ce1_bootstrap_v1"
    bootstrap.mkdir(exist_ok=False)
    packet = zlib.decompress(base64.b64decode("__PACKET_B64__", validate=True))
    driver = zlib.decompress(base64.b64decode("__DRIVER_B64__", validate=True))
    if hashlib.sha256(packet).hexdigest() != "__PACKET_SHA256__":
        raise ValueError("frozen transport packet identity")
    if hashlib.sha256(driver).hexdigest() != "__DRIVER_SHA256__":
        raise ValueError("frozen dedicated driver identity")
    json.loads(packet)
    packet_path = bootstrap / "PACKET.json"
    driver_path = bootstrap / "TRANSPORT_DRIVER.py"
    with packet_path.open("xb") as stream:
        stream.write(packet)
    with driver_path.open("xb") as stream:
        stream.write(driver)
    if not Path(sys.executable).is_absolute():
        raise ValueError("explicit Python executable required")
    command = [sys.executable, "-I", "-S", "-B", str(driver_path),
               "--packet", str(packet_path), "--output-root", str(root)]
    # The dedicated ROG envelope is 600 seconds. The dedicated subreaper enforces
    # the scientific 240-second process-tree bound and gates artifact access.
    # This notebook process does not become a subreaper or inspect outputs.
    completed = subprocess.run(command, check=False, start_new_session=True)
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
