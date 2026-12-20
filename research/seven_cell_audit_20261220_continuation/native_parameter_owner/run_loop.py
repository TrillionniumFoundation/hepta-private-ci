"""Run exactly one externally pinned native parameter owner stage."""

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

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def bootstrap(path, expected):
    """No project module executes until its actual bytes match the external pin."""
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("bootstrap external source manifest pin differs")
    manifest = json.loads(raw)
    seen, content = set(), {}
    for row in manifest["files"]:
        relative = row["path"]
        file = (REPO / relative).resolve()
        if relative in seen or not file.is_relative_to(REPO):
            raise ValueError("bootstrap source path is duplicated or outside capsule")
        seen.add(relative)
        payload = file.read_bytes()
        if (
            len(payload) != row["bytes"]
            or hashlib.sha256(payload).hexdigest() != row["sha256"]
        ):
            raise ValueError("bootstrap source bytes differ: " + relative)
        content[relative] = payload
    helper = HERE / "loop_artifacts.py"
    helper_bytes = content.get(str(helper.relative_to(REPO)))
    if helper_bytes is None or "loop_artifacts" in sys.modules:
        raise ValueError("exact fresh loop_artifacts module is required")
    module = ModuleType("loop_artifacts")
    module.__file__ = str(helper)
    # Only the exact helper bytes already checked above are evaluated.
    exec(compile(helper_bytes, str(helper), "exec"), module.__dict__)  # noqa: S102
    sys.modules["loop_artifacts"] = module
    return module


def costs(root, stage, artifacts):
    """Include each started case's finalizer, even if its stage did not finish."""
    suffix = {
        "prepare": "PREPARE_COST.json",
        "evaluate": "evaluation/COST.json",
        "admit": "admission/COST.json",
        "cold": "cold/COST.json",
    }[stage]
    per_case = {}
    for case in artifacts.read(HERE / "loop_protocol.json")["cases"]:
        path = root / case / suffix
        if path.exists():
            per_case[case] = artifacts.read(path)
    return {
        "case_finalizers": per_case,
        "actual_forward_native_calls": sum(
            row.get("forward_native_calls", row.get("actual_native_calls", 0))
            for row in per_case.values()
        ),
        "actual_forward_native_ns": sum(
            row.get("forward_native_ns", row.get("actual_native_ns", 0))
            for row in per_case.values()
        ),
        "actual_estimator_native_calls": sum(
            row.get("estimator_native_calls", 0) for row in per_case.values()
        ),
        "actual_estimator_native_ns": sum(
            row.get("estimator_native_ns", 0) for row in per_case.values()
        ),
        "generated_state_targets": sum(
            row.get(
                "generated_training_state_targets",
                row.get("generated_state_targets", 0),
            )
            for row in per_case.values()
        ),
        "scope": "includes a started failing case when its finalizer was retained; abrupt process loss still requires raw retained records",
    }


def main():
    started = {
        "utc": datetime.datetime.now(datetime.UTC).isoformat(),
        "wall": time.perf_counter(),
        "cpu": time.process_time(),
    }
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("prepare", "evaluate", "admit", "cold"))
    for name in ("root", "source-manifest"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--source-pin", required=True)
    for name in ("index-pin", "evaluation-pin", "admission-pin", "estimator-build-pin"):
        parser.add_argument("--" + name)
    for name in ("forward-library", "estimator-build"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    if sys.flags.optimize or root == REPO or root.is_relative_to(REPO):
        parser.error(
            "unoptimized Python and an output directory outside source are required"
        )
    if args.stage == "prepare":
        if any(
            value is None
            for value in (
                args.forward_library,
                args.estimator_build,
                args.estimator_build_pin,
            )
        ) or any(
            value is not None
            for value in (args.index_pin, args.evaluation_pin, args.admission_pin)
        ):
            parser.error(
                "prepare needs the fixed two libraries/build pin and no later-stage pins"
            )
        root.mkdir(parents=True, exist_ok=False)
    else:
        if (
            not root.is_dir()
            or args.index_pin is None
            or any(
                value is not None
                for value in (
                    args.forward_library,
                    args.estimator_build,
                    args.estimator_build_pin,
                )
            )
        ):
            parser.error(
                "later stages need an existing prepared output and its external INDEX pin"
            )
        if (args.stage in ("admit", "cold")) != (args.evaluation_pin is not None) or (
            args.stage == "cold"
        ) != (args.admission_pin is not None):
            parser.error("provide only the preceding stage pins required by this stage")
    sys.dont_write_bytecode = True
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[name] = "1"
    sys.path.insert(0, str(REPO / "scripts"))
    record = {
        "stage": args.stage,
        "argv": sys.argv,
        "process_id": os.getpid(),
        "parent_process_id": os.getppid(),
        "python": sys.version,
        "source_manifest": str(args.source_manifest.resolve()),
        "source_pin": args.source_pin,
        "index_pin": args.index_pin,
        "evaluation_pin": args.evaluation_pin,
        "admission_pin": args.admission_pin,
        "started_utc": started["utc"],
        "status": "STARTED",
    }
    save(root / (args.stage.upper() + "_ATTEMPT.json"), record)
    artifacts, process_reader = None, None
    try:
        for directory in (
            HERE,
            REPO / "scripts/hepta_cells",
            REPO / "scripts/hepta_pred1",
        ):
            if any(directory.rglob("__pycache__")):
                raise ValueError("a new source capsule must contain no import cache")
        artifacts = bootstrap(args.source_manifest, args.source_pin)
        manifest = artifacts.verify_source(args.source_manifest, args.source_pin)
        record["publication"] = manifest.get(
            "publication", manifest.get("publication_commit")
        )
        from loop_process import read_process_identity

        process_reader = read_process_identity
        record["process_identity"] = process_reader()
        if record["process_identity"]["pid"] != record["process_id"]:
            raise ValueError("stage process changed after bootstrap")
        save(
            root / (args.stage.upper() + "_PROCESS_IDENTITY.json"),
            {
                "stage": args.stage,
                "source_pin": args.source_pin,
                "process_identity": record["process_identity"],
                "status": "SOURCE_VERIFIED_BEFORE_STAGE",
            },
        )
        if args.stage == "prepare":
            from loop_prepare import prepare

            prepare(
                root,
                args.forward_library.resolve(),
                args.estimator_build.resolve(),
                args.estimator_build_pin,
            )
        elif args.stage == "evaluate":
            from loop_evaluate import evaluate

            evaluate(root, args.index_pin)
        elif args.stage == "admit":
            from loop_admit import admit

            admit(root, args.index_pin, args.evaluation_pin)
        else:
            from loop_cold import cold

            cold(root, args.index_pin, args.evaluation_pin, args.admission_pin)
        record["status"] = "PASS"
    except BaseException:  # noqa: BLE001
        # Preserve the full interrupted/failed stage, then exit nonzero below.
        record.update(status="FAIL", error=traceback.format_exc())
    finally:
        try:
            if artifacts is None:
                raise ValueError("bootstrap did not authenticate any project helper")
            artifacts.verify_source(args.source_manifest, args.source_pin)
            for filename, pin in (
                ("INDEX.json", args.index_pin),
                ("EVALUATION.json", args.evaluation_pin),
                ("ADMISSION.json", args.admission_pin),
            ):
                if pin is not None:
                    artifacts.pinned(root / filename, pin)
            if args.stage == "prepare":
                protocol = artifacts.read(HERE / "loop_protocol.json")
                if (
                    artifacts.sha(args.forward_library)
                    != protocol["forward"]["library_sha256"]
                ):
                    raise ValueError("original forward library changed")
                artifacts.pinned(
                    args.estimator_build / "BUILD_RESULT.json", args.estimator_build_pin
                )
            record["source_and_external_inputs_unchanged"] = True
        except BaseException:  # noqa: BLE001
            # A postcheck failure must be retained even after another failure.
            record.update(
                status="FAIL",
                postcheck_error=traceback.format_exc(),
                source_and_external_inputs_unchanged=False,
            )
        try:
            if process_reader is None:
                raise ValueError(
                    "no source-verified process identity reader was loaded"
                )
            record["final_process_identity"] = process_reader()
            if record["final_process_identity"] != record.get("process_identity"):
                raise ValueError("stage process identity changed")
            record["process_identity_unchanged"] = True
        except BaseException:  # noqa: BLE001
            record.update(
                status="FAIL",
                process_identity_postcheck_error=traceback.format_exc(),
                process_identity_unchanged=False,
            )
        record["timing"] = {
            "started_utc": started["utc"],
            "ended_utc": datetime.datetime.now(datetime.UTC).isoformat(),
            "wall_seconds": time.perf_counter() - started["wall"],
            "process_cpu_seconds": time.process_time() - started["cpu"],
        }
        try:
            record["costs"] = (
                costs(root, args.stage, artifacts)
                if artifacts is not None
                else {
                    "scope": "bootstrap failed before project execution",
                    "actual_native_calls": 0,
                    "generated_state_targets": 0,
                }
            )
        except BaseException:  # noqa: BLE001
            # Retain an accounting failure alongside any primary stage failure.
            record.update(status="FAIL", cost_accounting_error=traceback.format_exc())
        save(root / (args.stage.upper() + "_PROCESS.json"), record)
        print(
            {
                "stage": args.stage,
                "status": record["status"],
                "wall_seconds": record["timing"]["wall_seconds"],
            }
        )
    if record["status"] != "PASS":
        raise RuntimeError(
            "stage failed; immutable attempt/result evidence was retained"
        )


if __name__ == "__main__":
    main()
