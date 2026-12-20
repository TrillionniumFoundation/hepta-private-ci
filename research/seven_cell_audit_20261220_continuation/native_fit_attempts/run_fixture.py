"""One source-gated warm/cold phase per real process; no automatic retries."""

import argparse
import datetime
import hashlib
import json
import os
import sys
import time
import traceback
from pathlib import Path
from types import ModuleType


def write_initial(path, record):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(record, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def bootstrap(manifest_path, pin):
    repo = Path(__file__).resolve().parents[3]
    raw = manifest_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError("external source manifest pin differs")
    manifest = json.loads(raw)
    seen, helper = set(), None
    helper_path = str(
        Path(__file__).with_name("fixture_artifacts.py").relative_to(repo)
    )
    for row in manifest["files"]:
        path = (repo / row["path"]).resolve()
        if row["path"] in seen or repo not in path.parents:
            raise ValueError("invalid source closure entry")
        seen.add(row["path"])
        encoded = path.read_bytes()
        if (
            len(encoded) != row["bytes"]
            or hashlib.sha256(encoded).hexdigest() != row["sha256"]
        ):
            raise ValueError("source differs before helper import: " + row["path"])
        if row["path"] == helper_path:
            helper = encoded
    if helper is None or list(repo.rglob("*.pyc")) or sys.flags.optimize:
        raise ValueError(
            "verified helper, unoptimized source and no frozen pycache are required"
        )
    sys.dont_write_bytecode = True
    module = ModuleType("fixture_artifacts")
    module.__file__ = str(repo / helper_path)
    sys.modules["fixture_artifacts"] = module
    exec(compile(helper, module.__file__, "exec"), module.__dict__)  # noqa: S102 -- complete manifest checked before helper execution
    module.verify_source(manifest_path, pin)
    return repo, module


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("warm", "cold"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--source-pin", required=True)
    parser.add_argument("--forward-library", type=Path)
    parser.add_argument("--estimator-build", type=Path)
    parser.add_argument("--warm-pin")
    args = parser.parse_args()
    if args.stage == "warm" and (
        args.forward_library is None
        or args.estimator_build is None
        or args.warm_pin is not None
    ):
        parser.error("warm requires both actual libraries and no warm pin")
    if args.stage == "cold" and (
        args.warm_pin is None
        or args.forward_library is not None
        or args.estimator_build is not None
    ):
        parser.error("cold requires its external warm pin and retained libraries")
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    utc_start = datetime.datetime.now(datetime.UTC).isoformat()
    root = args.output.resolve()
    repo = Path(__file__).resolve().parents[3]
    if root == repo or repo in root.parents:
        raise ValueError("evidence must be outside frozen source")
    if args.stage == "warm":
        root.mkdir(parents=True, exist_ok=False)
    if not root.is_dir():
        raise ValueError("retained warm directory is unavailable")
    threads = {
        name: "1"
        for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")
    }
    os.environ.update(threads)
    record = {
        "schema": "hepta.native-fit-fixture.process.v1",
        "stage": args.stage,
        "status": "STARTED",
        "utc_start": utc_start,
        "argv": sys.argv,
        "source_pin": args.source_pin,
        "warm_pin": args.warm_pin,
        "threads": threads,
    }
    write_initial(root / (args.stage.upper() + "_ATTEMPT.json"), record)
    artifacts = protocol = dependencies = process_identity = None
    error = None
    try:
        repo, artifacts = bootstrap(args.manifest.resolve(), args.source_pin)
        protocol = artifacts.read(Path(__file__).with_name("protocol.json"))
        if args.stage == "warm":
            artifacts.write(root / "PROTOCOL.json", protocol)
            artifacts.write(
                root / "SOURCE_MANIFEST.json", artifacts.read(args.manifest)
            )
        else:
            if artifacts.read(root / "PROTOCOL.json") != protocol or artifacts.read(
                root / "SOURCE_MANIFEST.json"
            ) != artifacts.read(args.manifest):
                raise ValueError(
                    "cold profile/source differs from original warm fixture"
                )
            index = artifacts.pinned(root / "WARM_INDEX.json", args.warm_pin)
            artifacts.check_files(root, index["files"])
        dependencies = artifacts.open_dependencies(
            root,
            protocol,
            args.forward_library.resolve() if args.forward_library else None,
            args.estimator_build.resolve() if args.estimator_build else None,
        )
        process_identity = dependencies[2].read_process_identity()
        record["process_identity_before"] = process_identity
        sys.path[:0] = [str(repo / "scripts"), str(Path(__file__).resolve().parent)]
        if args.stage == "warm":
            from fixture_warm import warm

            stage = warm
        else:
            from fixture_cold import cold

            stage = cold
        artifacts.verify_source(args.manifest, args.source_pin)
        arguments = (root, protocol, dependencies, process_identity)
        record["result"] = (
            stage(*arguments)
            if args.stage == "warm"
            else stage(*arguments, args.warm_pin)
        )
        record["status"] = "PASS"
    except BaseException as exception:  # noqa: BLE001 -- preserve failure evidence, then re-raise below
        error = exception
        record.update(
            status="FAIL",
            error=f"{type(exception).__name__}: {exception}",
            traceback=traceback.format_exc(),
        )
    finally:
        try:
            if artifacts is not None:
                artifacts.verify_source(args.manifest, args.source_pin)
                if protocol is not None:
                    for name, key in (
                        ("forward.so", "forward_library_sha256"),
                        ("estimator.so", "estimator_library_sha256"),
                        ("BUILD_RESULT.json", "estimator_build_sha256"),
                    ):
                        if artifacts.sha(root / "libraries" / name) != protocol[key]:
                            raise ValueError("library/build changed during stage")
                if args.stage == "cold":
                    index = artifacts.pinned(root / "WARM_INDEX.json", args.warm_pin)
                    artifacts.check_files(root, index["files"])
                record["source_and_inputs_unchanged"] = True
            if dependencies is not None:
                record["process_identity_after"] = dependencies[
                    2
                ].read_process_identity()
                if record["process_identity_after"] != process_identity:
                    raise ValueError("real process identity changed")
        except BaseException as exception:  # noqa: BLE001 -- record finalization failure and re-raise below
            record.update(
                status="FAIL",
                finalization_error=f"{type(exception).__name__}: {exception}",
            )
            error = error or exception
        record.update(
            utc_end=datetime.datetime.now(datetime.UTC).isoformat(),
            wall_ns=time.monotonic_ns() - started,
            cpu_ns=time.process_time_ns() - cpu,
        )
        write_initial(root / (args.stage.upper() + "_PROCESS.json"), record)
    if error is not None:
        raise error


if __name__ == "__main__":
    main()
