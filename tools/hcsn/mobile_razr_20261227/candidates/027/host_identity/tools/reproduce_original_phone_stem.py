#!/usr/bin/env python3
"""Reproduce the exact original phone stem using its unmodified historical exporter.

HOST artifact recovery only. No training, device operations, runtime admission,
action selection, WSP utility or new model adoption are performed.
"""
import argparse
import hashlib
import importlib.util
import importlib.machinery
import json
import os
from pathlib import Path
import platform
import stat
import sys
import traceback
import types

sys.dont_write_bytecode = True
HISTORICAL_REF = "a344ea8e4c45f4105bd9aa1bc7ac6109be872c24"
NPZ_PATH = "tools/hcsn/leased_stem_20261230/hepta_hcsn_leased_stem_v1.npz"
NPZ_PIN = (156746, "a6033e935f82dbb06b7c54c66f9ec9e7103404314e0f5670a09ebcc216f5614e")
STEM_PIN = (151768, "101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6")
EXPORTER_PATH = "tools/hcsn/mobile_razr_20261227/candidates/renewal_gles/reference-source/export_reference.py"
EXPORTER_GIT = "105d68c4391d6617dd1b68aff611a1b098ecac65"
SOURCE_PINS = {
    "tools/hcsn/leased_stem_20261230/model.py": "8f8a92a1b9516e702660f2f103d491989348666c",
    "tools/hcsn/leased_stem_20261230/hia_kernel.py": "04e99b214cf4a65c087bf557ee2b105b817781b7",
    "tools/hcsn/leased_stem_20261230/affine_step.hepta": "9612a941587573ef72be2b1f5452f83bf9cd3e91",
    "tools/hcsn/direct_stem_20261227/program.py": "dea5f6e00ac187ce3538e9e5f9c7c45d171fc950",
    "tools/hcsn/direct_stem_20261227/upstream/config.py": "2d8cece354840fc1aa952d3d54ea67e97fe9d892",
    "tools/hcsn/theta_memory_20261229/memory.py": "b65e4ad9439284301ed2e1b6d898b758874d5517",
    "tools/hcsn/direct_stem_20261227/source_profiles.py": "78ed062dd3ebb4cedc8b94f082f1ad0dbca5e04f",
    "tools/hcsn/foundation_20261227/artifacts.py": "e654088f3b7709cf71b32df1aafd714835a860b4",
    "tools/hcsn/direct_stem_20261227/__init__.py": "87d6df3f039729fe9c9b2d084dc59dcebd078e00",
    "tools/hcsn/direct_stem_20261227/upstream/__init__.py": "5780ec29fad9e360e58f77d0ee711e837ab422af",
}


def read_source(root, relative, limit):
    root = root.resolve(strict=True)
    path = root / relative
    resolved = path.resolve(strict=True)
    if path.is_symlink() or not resolved.is_relative_to(root):
        raise ValueError("source path escaped its original root")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= limit:
            raise ValueError("source is not a bounded regular file")
        raw = stream.read(limit + 1)
        if len(raw) != info.st_size:
            raise ValueError("source changed while reading")
    return raw


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def record(raw):
    return {"bytes": len(raw), "sha256": sha(raw), "git_blob": blob(raw)}


def write_json(path, value):
    data = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--historical-source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=False, exist_ok=False)
    result = {
        "schema": "hepta.phone-stem.exact-original-reproduction.v1",
        "scope": "HOST original artifact reproduction",
        "passed": False,
        "historical_source_ref": HISTORICAL_REF,
        "original_source_checks": [],
        "original_exporter_executed": False,
        "export_model_attempted": False,
        "export_model_completed": False,
        "phone_calls": 0,
        "qnn_calls": 0,
        "native_HIA_calls": 0,
        "weights_trained": False,
        "new_task_training": False,
        "business_adoption_allowed": False,
        "actual_signed_apk_accessed": False,
        "phone_asset_readback": False,
        "runtime_identity_override": False,
        "runtime": {"python": platform.python_version(), "machine": platform.machine(), "byteorder": sys.byteorder},
    }
    snapshots = []
    try:
        # Both the exact historical sources and the exporter are checked before import.
        for relative, expected in SOURCE_PINS.items():
            raw = read_source(args.historical_source, relative, 2 * 1024 * 1024)
            if blob(raw) != expected:
                raise ValueError("historical Git source identity mismatch: " + relative)
            result["original_source_checks"].append({"path": relative, **record(raw)})
            snapshots.append((args.historical_source, relative, raw))
        raw = read_source(args.historical_source, NPZ_PATH, 256 * 1024)
        if (len(raw), sha(raw)) != NPZ_PIN:
            raise ValueError("original NPZ identity mismatch")
        result["source_npz"] = record(raw)
        snapshots.append((args.historical_source, NPZ_PATH, raw))
        exporter_raw = read_source(args.repo, EXPORTER_PATH, 64 * 1024)
        if blob(exporter_raw) != EXPORTER_GIT:
            raise ValueError("original exporter identity mismatch")
        result["exporter"] = record(exporter_raw)
        snapshots.append((args.repo, EXPORTER_PATH, exporter_raw))

        import numpy as np
        import scipy
        result["runtime"]["numpy"] = np.__version__
        result["runtime"]["scipy"] = scipy.__version__
        # Import only the byte-verified module set, with namespace packages where
        # no initializer is required. Do not import unrelated checkout modules.
        import_root = args.out / "verified-source"
        for root, relative, original in snapshots:
            if root != args.historical_source or relative == NPZ_PATH:
                continue
            destination = import_root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as stream:
                stream.write(original)
        if any(name == "tools" or name.startswith("tools.") for name in sys.modules):
            raise ValueError("an unrelated tools package is already imported")
        namespace = types.ModuleType("tools")
        namespace.__package__ = "tools"
        namespace.__path__ = [str(import_root.resolve(strict=True) / "tools")]
        namespace.__spec__ = importlib.machinery.ModuleSpec("tools", None, is_package=True)
        sys.modules["tools"] = namespace
        from tools.hcsn.leased_stem_20261230.model import Stem, runtime_id
        observed_runtime = runtime_id()
        with np.load(__import__("io").BytesIO(raw), allow_pickle=False) as archive:
            original_metadata = json.loads(archive["metadata"].tobytes())
        result["original_runtime_id"] = original_metadata["runtime"]
        result["observed_runtime_id"] = observed_runtime
        if observed_runtime != original_metadata["runtime"]:
            raise ValueError("actual historical runtime identity mismatch; no override is permitted")
        released = Stem.loads(raw)
        if released.backend != "hia-f64" or released.exact_receipt is not True:
            raise ValueError("original released profile mismatch")
        oracle = Stem(
            released.config, released.core, released.readout, released.rates,
            released.memory_weights, encoder=released.encoder, backend="numpy",
            parent=released.identity, contract=released.contract,
            exact_receipt=released.exact_receipt,
        )
        if oracle.identity == released.identity or oracle.core_id == released.core_id:
            raise ValueError("distinct HOST reference identity missing")
        exporter_snapshot = args.out / "original-exporter.py"
        with exporter_snapshot.open("xb") as stream:
            stream.write(exporter_raw)
        spec = importlib.util.spec_from_file_location(
            "hepta_original_phone_exporter", exporter_snapshot)
        exporter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(exporter)
        if exporter.Stem is not Stem or exporter.SOURCE_REF != HISTORICAL_REF or exporter.NPZ_SHA != NPZ_PIN[1]:
            raise ValueError("original exporter source contract changed")
        output = args.out / "leased-stem-java-f64.original-reproduced.bin"
        result["export_model_attempted"] = True
        detail = exporter.export_model(output, oracle, released, raw)
        result["export_model_completed"] = True
        result["original_exporter_executed"] = True
        produced = read_source(args.out, output.name, 256 * 1024)
        result["output"] = record(produced)
        result["portable_core_payload_sha256"] = detail["portable_core_payload_sha256"]
        result["parameter_counts"] = detail["parameter_counts"]
        result["source_identity"] = {"released_model": released.identity, "released_core": released.core_id,
                                     "reference_model": oracle.identity, "reference_core": oracle.core_id}
        if (len(produced), sha(produced)) != STEM_PIN:
            raise ValueError("export did not reproduce the exact previously pinned phone asset")
        if detail["portable_core_payload_sha256"] != "58271c3b2e804d9e6724a97ed5aea2a0c21459144a26b5c234e58169ae4d8b09":
            raise ValueError("portable core identity mismatch")
        for root, relative, original in snapshots:
            if read_source(root, relative, max(len(original), 1)) != original:
                raise ValueError("original source changed: " + relative)
        result["all_original_inputs_unchanged"] = True
        result["passed"] = True
    except Exception as exc:
        result["error_type"] = type(exc).__name__
        result["error"] = str(exc)
        traceback.print_exc()
    write_json(args.out / "RESULT.json", result)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
