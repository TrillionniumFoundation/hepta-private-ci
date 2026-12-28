"""Run the unchanged repaired native qualification exactly once in a new directory."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

BASE = "tools/hcsn/direct_stem_20261227/"
PINS = {
    "hia_renewal/__init__.py": "eb8ee94b14f27bd06df6fc902983b453b18bfff9ec6951339543a3f5f5c33163",
    "hia_renewal/native_renewal.py": "48a55c78400ecb5a5d83e7310f5a9e78585f5355e11c79baec588560320e5bbf",
    "hia_renewal/profile.json": "a086dc550d29ad61c09636cffe908c67ebe57f82336c3513ca7f022b5d39f14b",
    "hia_renewal/renewal.core.json": "07daac375ee9eb88502d45febe2612028bf8eced53cd5cf9b64edc494f7213e9",
    "hia_renewal/renewal.so.base64": "7fa7855a28c91c2ea3e31423ecb49b47d0db8b6b387005ced4e389e08d5ee2c0",
    "hia_renewal/workload.json": "20ad3469936b1e52c5b437519069663047c689801395db2e2f8722988f747aae",
    "upstream/__init__.py": "b52478f9ea218c2334c2a1ecd29cd6fcb87e18d2888985fc7dcce9f3b01f5bc0",
    "upstream/config.py": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
    "upstream/model.py": "ae37b71c544e7159ed83d7cf728e53e60badd4c351184ad3b82fc3fbbe52cb26",
}


def source_identity(root):
    result = {}
    for relative, expected in PINS.items():
        data = (root / BASE / relative).read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        if actual != expected:
            raise ValueError("frozen source/input mismatch: " + relative)
        result[BASE + relative] = {"sha256": actual, "bytes": len(data)}
    for name in ("run_native_qualification.py", "verify_native_saved.py", "NATIVE_RETENTION_PROTOCOL.md"):
        data = Path(__file__).with_name(name).read_bytes()
        result["tools/hcsn/runtime_continuation_20261228/" + name] = {
            "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    return result


def publish(path, value):
    data = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        if stream.write(data) != len(data):
            raise OSError("short control write")
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    if path.read_bytes() != data:
        raise OSError("control readback differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if sys.flags.optimize != 0:
        raise RuntimeError("optimization must be disabled")
    sys.dont_write_bytecode = True
    root = args.source_root.resolve()
    identities = source_identity(root)
    args.output.mkdir(parents=True, exist_ok=False)
    publish(args.output / "SOURCE_MANIFEST.json", identities)
    control = {
        "schema": "hepta.hcsn.real-native-retention-run.v1", "passed": False,
        "original_source_commit": "a09f6a410113eea200c5d4651d1c61d8dc7e0fea",
        "source_identities": identities, "python": sys.version,
        "interpreter_sha256": hashlib.sha256(Path(sys.executable).resolve().read_bytes()).hexdigest(),
        "platform": platform.platform(), "python_optimize": sys.flags.optimize,
        "device": "cpu", "automatic_retry": False,
        "external_normal_status_required": True,
        "original_numerical_protocol_changed": False,
    }
    start, cpu = time.perf_counter(), time.process_time()
    try:
        path = root / BASE / "hia_renewal/native_renewal.py"
        spec = importlib.util.spec_from_file_location("frozen_native_retention_20261228", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        result = module.qualify(root / BASE / "hia_renewal", args.output / "qualification", root)
        if source_identity(root) != identities:
            raise RuntimeError("source or input bytes changed during execution")
        if result["native_calls"] != 12852:
            raise RuntimeError("full original scientific path was not completed")
        control["passed"] = True
        control["native_calls"] = result["native_calls"]
        control["journal_records"] = result["native_return_retention"]["durable_records"]
    except BaseException as error:
        control.update(error_type=type(error).__name__, error_message=str(error),
                       traceback=traceback.format_exc())
        raise
    finally:
        control["wall_seconds"] = time.perf_counter() - start
        control["cpu_seconds"] = time.process_time() - cpu
        control["timing_scope"] = "one complete original qualification including per-call retention; not a speed comparison"
        publish(args.output / "RUN_CONTROL.json", control)
    print(json.dumps({"passed": control["passed"], "native_calls": control["native_calls"],
                      "journal_records": control["journal_records"],
                      "wall_seconds": control["wall_seconds"]}, sort_keys=True))


if __name__ == "__main__":
    main()
