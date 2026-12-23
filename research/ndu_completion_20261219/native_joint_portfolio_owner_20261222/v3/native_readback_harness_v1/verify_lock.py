"""Offline lock admission only; never compiles or executes Native."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tomllib


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("core", "state_id"):
        raise ValueError("STAGE_REQUIRED")
    stage = sys.argv[1]
    base = Path(__file__).resolve().parent
    prepared = base / "prepared_v1"
    pin = json.loads((prepared / "PREPARED.json").read_bytes())
    native = Path(pin["native_checkout"]) / "codex-rs/Cargo.lock"
    original_bytes = native.read_bytes()
    if hashlib.sha256(original_bytes).hexdigest() != pin["native_lock_sha256"]:
        raise ValueError("ORIGINAL_NATIVE_LOCK_CHANGED")
    current = (prepared / stage / "Cargo.lock").read_bytes()
    original, new = tomllib.loads(original_bytes.decode()), tomllib.loads(current.decode())
    def package_id(item):
        return tuple(item.get(key) for key in ("name", "version", "source", "checksum"))
    allowed = {package_id(item) for item in original["package"]}
    root_name = ("hepta-native-target-readback-reference" if stage == "core"
                 else "hepta-native-state-id-readback-reference")
    added = [package_id(item) for item in new["package"] if package_id(item) not in allowed]
    if added != [(root_name, "0.1.0", None, None)]:
        raise ValueError("DEPENDENCY_IDENTITY_DRIFT")
    report = dict(schema="hepta.native-readback.lock-admission.v1", stage=stage,
                  native_lock_sha256=pin["native_lock_sha256"],
                  external_lock_sha256=hashlib.sha256(current).hexdigest(),
                  external_manifest_sha256=hashlib.sha256(
                      (prepared / stage / "Cargo.toml").read_bytes()).hexdigest(),
                  allowed_new_root_package=root_name, locked_dependencies_match_native=True,
                  native_compiled=False, tests_run=False)
    data = (json.dumps(report, sort_keys=True, separators=(",", ":")) + "\n").encode()
    path = prepared / stage / "LOCK_ADMISSION.json"
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    print(json.dumps(dict(path=str(path), sha256=hashlib.sha256(data).hexdigest())))
if __name__ == "__main__":
    main()
