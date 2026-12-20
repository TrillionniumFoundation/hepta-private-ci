"""Pinned fresh-process stages; verification precedes non-stdlib execution."""

import argparse
import datetime
import hashlib
import json
import platform
import resource
import sys
import time
import traceback
from pathlib import Path
from types import ModuleType

OWN_FILES = (
    "run.py",
    "freeze.py",
    "study_io.py",
    "data.py",
    "correction.py",
    "native_bridge.py",
    "fit.py",
    "stages.py",
    "reporting.py",
    "evaluate.py",
    "verify_fixture.py",
    "protocol.json",
    "METHOD_CONTRACT_ZH.md",
    "README.md",
)
DEPS = (
    "deps/component_types.py",
    "deps/native_temporal_runtime.py",
    "deps/native_wide_ls.py",
)
ORDER = (
    ("study_io", "study_io.py"),
    ("data", "data.py"),
    ("correction", "correction.py"),
    ("vendor.component_types", DEPS[0]),
    ("vendor.native_temporal_runtime", DEPS[1]),
    ("vendor.native_wide_ls", DEPS[2]),
    ("native_bridge", "native_bridge.py"),
    ("fit", "fit.py"),
    ("stages", "stages.py"),
    ("reporting", "reporting.py"),
    ("evaluate", "evaluate.py"),
)


def bootstrap(args):
    if (
        sys.flags.optimize
        or platform.system() != "Linux"
        or platform.machine() != "x86_64"
    ):
        raise ValueError(
            "qualified Linux x86_64 profile; optimized assertions forbidden"
        )
    manifest_path = args.manifest.resolve()
    raw = manifest_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.source_pin:
        raise ValueError("external source manifest pin")
    manifest = json.loads(raw)
    source = manifest_path.parent / "source"
    if Path(__file__).resolve() != source / "run.py":
        raise ValueError("execute run.py from the closed source capsule")
    required = set(OWN_FILES) | set(DEPS)
    if manifest["schema"] != "hepta.known-noise.source-capsule.v1":
        raise ValueError("source manifest schema")
    if set(manifest["files"]) != required:
        raise ValueError("exact source manifest closure")
    if {
        str(p.relative_to(source)) for p in source.rglob("*") if p.is_file()
    } != required:
        raise ValueError("source capsule has missing or unlisted bytes")
    verified = {}
    for name in sorted(required):
        path = source / name
        data = path.read_bytes()
        row = manifest["files"][name]
        if (
            len(data) != row["bytes"]
            or hashlib.sha256(data).hexdigest() != row["sha256"]
        ):
            raise ValueError("source bytes differ: " + name)
        verified[name] = data
    protocol = json.loads(verified["protocol.json"])
    for name in DEPS:
        if (
            manifest["files"][name]["sha256"]
            != protocol["dependencies"][name]["sha256"]
        ):
            raise ValueError("qualified dependency identity")
    prefix = "_hepta_known_noise_v1"
    if any(name == prefix or name.startswith(prefix + ".") for name in sys.modules):
        raise ValueError("fresh private package required")
    for name in (prefix, prefix + ".vendor"):
        module = ModuleType(name)
        module.__path__ = []
        sys.modules[name] = module
    sys.modules[prefix].vendor = sys.modules[prefix + ".vendor"]
    modules = {}
    order = ORDER + (
        (("verify_fixture", "verify_fixture.py"),) if args.stage == "fixture" else ()
    )
    for suffix, name in order:
        full = prefix + "." + suffix
        module = ModuleType(full)
        module.__file__ = str(source / name)
        module.__package__ = full.rsplit(".", 1)[0]
        sys.modules[full] = module
        setattr(sys.modules[module.__package__], full.rsplit(".", 1)[1], module)
        exec(compile(verified[name], module.__file__, "exec"), module.__dict__)  # noqa: S102
        modules[suffix] = module
    return source, protocol, modules, verified, raw


def recheck(source, manifest_path, verified, manifest_raw):
    if manifest_path.read_bytes() != manifest_raw:
        raise ValueError("manifest changed during stage")
    for name, raw in verified.items():
        if (source / name).read_bytes() != raw:
            raise ValueError("source changed during stage: " + name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("init", "fit", "seal", "evaluate", "fixture"))
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--source-pin", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--seed-index", type=int)
    parser.add_argument("--fit-pin")
    parser.add_argument("--ols-build", type=Path)
    parser.add_argument("--ols-manifest", type=Path)
    parser.add_argument("--forward-build", type=Path)
    parser.add_argument("--generate-training", action="store_true")
    parser.add_argument("--authorized-evaluation", action="store_true")
    parser.add_argument("--authorized-fixture", action="store_true")
    args = parser.parse_args()
    usage = resource.getrusage(resource.RUSAGE_SELF)
    started = {
        "utc": datetime.datetime.now(datetime.UTC).isoformat(),
        "wall": time.perf_counter_ns(),
        "cpu": time.process_time_ns(),
        "user": usage.ru_utime,
        "system": usage.ru_stime,
    }
    source, protocol, modules, verified, manifest_raw = bootstrap(args)
    io = modules["study_io"]
    root = args.output.resolve()
    io.require(root != source and source not in root.parents, "output outside source")
    if args.stage in ("init", "fixture"):
        root.mkdir(parents=True, exist_ok=False)
    else:
        io.require(root.is_dir(), "initialized output required")
    if args.stage == "fit":
        io.require(
            args.seed_index in protocol["seed_indices"] and args.generate_training,
            "explicit fixed-seed training release required",
        )
    if args.stage == "evaluate":
        io.require(
            args.fit_pin is not None and args.authorized_evaluation,
            "root external fit pin and explicit evaluation release required",
        )
    if args.stage == "fixture":
        io.require(args.authorized_fixture, "explicit published fixture authorization")
    if args.stage == "init":
        io.require(
            all(
                x is not None
                for x in (args.ols_build, args.ols_manifest, args.forward_build)
            ),
            "pinned native build inputs",
        )
    name = "fit-seed-" + str(args.seed_index) if args.stage == "fit" else args.stage
    run_dir = root / "runs" / name
    run_dir.mkdir(parents=True, exist_ok=False)
    cost, result, error = {}, None, None
    integrity_passed = False
    io.write(
        run_dir / "INPUT.json",
        {
            "argv": sys.argv,
            "stage": args.stage,
            "seed_index": args.seed_index,
            "source_pin": args.source_pin,
            "external_fit_pin": args.fit_pin,
            "versions": io.versions(),
            "source_load": "all bytes verified then compile/exec; no pycache",
            "manifest": str(args.manifest),
            "source": str(source),
        },
    )
    try:
        if args.stage == "init":
            result = modules["stages"].initialize(
                root, source, args.manifest, args.source_pin, protocol, args, cost
            )
        elif args.stage == "fixture":
            result = modules["verify_fixture"].verify(root, protocol, cost, bootstrap)
        else:
            modules["stages"].load_init(root, protocol, args.source_pin)
            if args.stage == "fit":
                result = modules["fit"].fit_seed(
                    root, protocol, args.seed_index, args.source_pin, cost
                )
            elif args.stage == "seal":
                result = modules["stages"].seal_fit(
                    root, protocol, args.source_pin, cost
                )
            else:
                result = modules["evaluate"].evaluate(
                    root, protocol, args.source_pin, args.fit_pin, cost
                )
    except BaseException:  # noqa: BLE001 -- persist partial work before exiting nonzero.
        error = traceback.format_exc()
    finally:
        try:
            recheck(source, args.manifest.resolve(), verified, manifest_raw)
            if (root / "INIT.json").exists():
                modules["stages"].load_init(root, protocol, args.source_pin)
            integrity_passed = True
        except BaseException:  # noqa: BLE001 -- keep the original and final-integrity errors.
            error = (error or "") + "\nFINAL_INTEGRITY_ERROR\n" + traceback.format_exc()
        record = {
            "schema": "hepta.known-noise.stage-run.v1",
            "status": "FAIL" if error else "PASS",
            "stage": args.stage,
            "source_pin": args.source_pin,
            "seed_index": args.seed_index,
            "argv": sys.argv,
            "runtime": io.elapsed(started),
            "versions": io.versions(),
            "cost": cost,
            "result": result,
            "error": error,
            "source_recheck_passed": integrity_passed,
        }
        io.write(run_dir / "RUN.json", record)
        if args.stage == "evaluate" or error:
            name = "ARTIFACT_MANIFEST.json" if not error else "FAILURE_MANIFEST.json"
            io.write(
                root / name,
                {
                    "files": io.list_files(root),
                    "source_pin": args.source_pin,
                    "stage_status": record["status"],
                },
            )
        print(
            json.dumps(
                {
                    "status": record["status"],
                    "result": result,
                    "run": io.file_row(root, run_dir / "RUN.json"),
                    "cost": cost,
                },
                sort_keys=True,
            )
        )
    if error:
        raise RuntimeError(error)


if __name__ == "__main__":
    main()
