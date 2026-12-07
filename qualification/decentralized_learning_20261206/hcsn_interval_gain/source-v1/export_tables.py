"""Reconstruct and pin fixed Network32 tables; never run a network or fit."""
import argparse
from datetime import datetime, timezone
import importlib
import json
from pathlib import Path
import resource
import sys
import time
import traceback

sys.dont_write_bytecode = True
import numpy as np
import scipy
from bounds import HERE, make_output, sha, verify_sources, write_json


def pack(value, shape):
    array = np.asarray(value)
    if array.dtype != np.float32 or array.shape != shape or not np.all(np.isfinite(array)):
        raise ValueError("fixed table dtype, shape or finiteness differs")
    return {"dtype": "ieee754-binary32-le", "shape": list(shape),
            "hex": array.astype("<f4", copy=False).tobytes(order="C").hex()}


def check_inputs(args, pins):
    actual = {}
    for item in pins["upstream"]["files"]:
        path = args.upstream / item["path"]
        digest = sha(path)
        if digest != item["sha256"] or path.stat().st_size != item["bytes"]:
            raise ValueError("pinned upstream source differs: " + item["path"])
        actual[item["path"]] = digest
    for name, expected in pins["parent_artifacts"].items():
        digest = sha(args.parent_fit / name)
        if digest != expected:
            raise ValueError("pinned parent differs: " + name)
        actual[name] = digest
    return actual


def export(args, pins):
    runtime = pins["runtime"]
    if (sys.version.split()[0] != runtime["python"] or np.__version__ != runtime["numpy"]
            or scipy.__version__ != runtime["scipy"] or sys.byteorder != "little"):
        raise ValueError("pinned table reconstruction runtime differs")
    inputs = check_inputs(args, pins)
    source = args.upstream / "qualification/hcsn_continuation_20261205/dynamic_network"
    sys.path[:0] = [str(source), str(source / "deployment_precision")]
    backend = importlib.import_module("backend")
    if Path(backend.__file__).resolve() != (source / "deployment_precision/backend.py").resolve():
        raise ValueError("backend import did not resolve to pinned source")
    model = backend.Network32("hcsn")
    physical = {"dt": backend.DT, "diffusion": backend.reference.DIFFUSION,
                "top": backend.reference.TOP, "reference": backend.reference.REFERENCE,
                "dx": model.geo["dx"], "drive_limit": 30}
    tables = {"schema": "hepta.hcsn.fixed-table-export.v1",
              "source_manifest_sha256": args.source_manifest_sha256,
              "pins_sha256": sha(HERE / "PINS.json"),
              "upstream_commit": pins["upstream"]["commit"],
              "parent_fit_commit": pins["parent_fit_commit"],
              "interpretation": "Fresh reconstruction of fixed public tables from pinned source/runtime; not retained table bytes from the old process. No network forward or fit.",
              "physical": {name: pack(np.asarray(value, dtype=np.float32), ()) for name, value in physical.items()},
              "force32": pack(model.geo["force"], (26,)),
              "reset32": pack(model.geo["reset"], (26,)),
              "features32": pack(model.features, (28, 3)), "parents": []}
    for name, expected in sorted(pins["parent_artifacts"].items()):
        with np.load(args.parent_fit / name, allow_pickle=False) as archive:
            recurrent = archive["param_recurrent"]
            tables["parents"].append({"artifact": name, "artifact_sha256": expected,
                                      "recurrent32": pack(recurrent, (8, 24))})
    if check_inputs(args, pins) != inputs:
        raise ValueError("pinned inputs changed during export")
    verify_sources(args.source_manifest_sha256)
    write_json(args.output / "TABLES.json", tables)
    return {"tables_sha256": sha(args.output / "TABLES.json"),
            "input_sha256": inputs, "fixed_geometry_constructions": 1,
            "parents": len(tables["parents"]), "model_forwards": 0,
            "fits": 0, "fresh_episodes": 0,
            "python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--parent-fit", type=Path, required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    make_output(args.output)
    wall, cpu, status, error, summary = time.perf_counter(), time.process_time(), "failed", None, {}
    try:
        pins = verify_sources(args.source_manifest_sha256)
        summary = export(args, pins)
        status = "complete"
    except BaseException:
        error = traceback.format_exc()
        raise
    finally:
        write_json(args.output / "EXPORT_RECEIPT.json", {
            **summary, "status": status, "error": error,
            "source_manifest_sha256": args.source_manifest_sha256,
            "wall_seconds_after_imports": time.perf_counter() - wall,
            "cpu_seconds_after_imports": time.process_time() - cpu,
            "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "optimize": sys.flags.optimize, "debug": __debug__,
            "ended_utc": datetime.now(timezone.utc).isoformat()})
    print(json.dumps(summary, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
