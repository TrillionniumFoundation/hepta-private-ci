"""Externally pinned warm/cold circuit runner; no evaluator or learner is fitted."""

import argparse
import datetime
import hashlib
import json
import sys
import time
import traceback
from pathlib import Path

sys.dont_write_bytecode = True


def hex_value(value, length):
    return (
        type(value) is str
        and len(value) == length
        and all(character in "0123456789abcdef" for character in value)
    )


def verify_before_import(path, expected):
    raw = path.read_bytes()
    if not hex_value(expected, 64) or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("external source-manifest pin")
    manifest = json.loads(raw)
    if (
        type(manifest) is not dict
        or manifest.get("schema") != "hepta.native-tissue-source.v1"
        or not hex_value(manifest.get("publication"), 40)
        or type(manifest.get("source_root")) is not str
        or not Path(manifest["source_root"]).is_absolute()
        or type(manifest.get("files")) is not list
    ):
        raise ValueError("source manifest schema")
    source = Path(manifest["source_root"]).resolve()
    if not source.is_dir() or any(source.rglob("__pycache__")):
        raise ValueError("source must be a bytecode-free frozen directory")
    seen = set()
    found = False
    for item in manifest["files"]:
        if (
            type(item) is not dict
            or set(item) != {"path", "bytes", "sha256"}
            or type(item["path"]) is not str
            or not item["path"]
            or type(item["bytes"]) is not int
            or item["bytes"] < 0
            or not hex_value(item["sha256"], 64)
        ):
            raise ValueError("source manifest file schema")
        relative = Path(item["path"])
        if (
            relative.is_absolute()
            or relative.as_posix() != item["path"]
            or ".." in relative.parts
            or item["path"] in seen
        ):
            raise ValueError("source manifest unique relative paths")
        seen.add(item["path"])
        file = (source / item["path"]).resolve()
        if source not in file.parents or not file.is_file():
            raise ValueError("source path outside closure")
        value = file.read_bytes()
        if (
            len(value) != item["bytes"]
            or hashlib.sha256(value).hexdigest() != item["sha256"]
        ):
            raise ValueError("frozen source differs: " + item["path"])
        found |= file == Path(__file__).resolve()
    if not found:
        raise ValueError("runner missing from source closure")
    prefix = "research/seven_cell_audit_20261220_continuation/"
    required = {
        prefix + "native_tissue/" + name
        for name in (
            "run_tissue.py",
            "tissue_execute.py",
            "tissue_model.py",
            "tissue_io.py",
            "protocol.json",
            "CONTRACT_ZH.md",
        )
    }
    required.update(
        prefix + "hia_temporal/" + name
        for name in (
            "build.py",
            "generate_source.py",
            "native_runtime.py",
            "reference.py",
            "CONTRACT.md",
        )
    )
    required.update(
        {
            prefix + "native_parameter_owner/loop_process.py",
            "research/seven_cell_audit_20261219/hia_diagonal_state/generate_source.py",
        }
    )
    if not required <= seen:
        raise ValueError("incomplete source dependency closure")
    if any(source.rglob("*.pyc")) or any(source.rglob("*.pyo")):
        raise ValueError("project bytecode is not part of this source capsule")
    return manifest, source


def verify_loaded_modules(source, manifest):
    prefix = source / "research/seven_cell_audit_20261220_continuation"
    modules = {
        name: prefix / "native_tissue" / (name + ".py")
        for name in ("tissue_execute", "tissue_io", "tissue_model")
    }
    modules.update(
        {
            name: prefix / "hia_temporal" / (name + ".py")
            for name in ("native_runtime", "reference", "build", "generate_source")
        }
    )
    modules["loop_process"] = prefix / "native_parameter_owner/loop_process.py"
    pinned_paths = {(source / item["path"]).resolve() for item in manifest["files"]}
    for name, expected in modules.items():
        module = sys.modules.get(name)
        actual = Path(getattr(module, "__file__", "")).resolve()
        if actual != expected.resolve() or actual not in pinned_paths:
            raise ValueError("loaded module outside frozen source: " + name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("warm", "cold"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--source-pin", required=True)
    parser.add_argument("--native-build", type=Path)
    parser.add_argument("--build-result-pin")
    parser.add_argument("--snapshot-pin")
    parser.add_argument("--warm-process-pin")
    args = parser.parse_args()
    manifest, source = verify_before_import(args.source_manifest, args.source_pin)
    prefix = source / "research/seven_cell_audit_20261220_continuation"
    if args.root.resolve() == source or source in args.root.resolve().parents:
        raise ValueError("output must be outside frozen source")
    if args.stage == "warm" and (not args.native_build or not args.build_result_pin):
        parser.error("warm requires externally pinned native build")
    if args.stage == "cold" and (not args.snapshot_pin or not args.warm_process_pin):
        parser.error("cold requires external snapshot and warm-process pins")
    sys.path[:0] = [
        str(prefix / "native_tissue"),
        str(prefix / "hia_temporal"),
        str(prefix / "native_parameter_owner"),
    ]
    from loop_process import read_process_identity
    from tissue_execute import stage
    from tissue_io import sha, write

    verify_loaded_modules(source, manifest)
    protocol = json.loads((prefix / "native_tissue/protocol.json").read_bytes())
    identity = read_process_identity()
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    costs = dict(native_calls=0, native_ns=0, cell_updates=0, output_coordinates=0)
    report = dict(
        schema="hepta.native-tissue-process.v1",
        status="FAIL",
        stage=args.stage,
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        process_identity=identity,
        source_pin=args.source_pin,
        publication=manifest["publication"],
        argv=sys.argv,
        costs=costs,
    )
    try:
        report["result"] = stage(args, protocol, manifest, costs)
        verify_before_import(args.source_manifest, args.source_pin)
        verify_loaded_modules(source, manifest)
        if identity != read_process_identity():
            raise ValueError("kernel process identity changed")
        if (
            sha(args.root / "build" / "libtemporal_be_q24.so")
            != protocol["library_sha256"]
        ):
            raise ValueError("native library changed during execution")
        report.update(
            status="PASS", frozen_source_unchanged=True, library_unchanged=True
        )
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report["timing"] = dict(
            wall_ns=time.perf_counter_ns() - wall,
            process_cpu_ns=time.process_time_ns() - cpu,
            ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        )
        if args.root.is_dir():
            write(args.root / (args.stage.upper() + "_PROCESS.json"), report)
        print(
            json.dumps(
                {"stage": args.stage, "status": report["status"], "costs": costs}
            )
        )


if __name__ == "__main__":
    main()
