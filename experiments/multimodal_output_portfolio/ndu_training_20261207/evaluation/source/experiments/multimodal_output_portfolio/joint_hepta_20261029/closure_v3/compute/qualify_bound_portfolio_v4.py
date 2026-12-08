"""Unit qualification, original TRAIN fitting, real cold deployment and archive."""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import zipfile


PACKAGE = "experiments/multimodal_output_portfolio/joint_hepta_20261029"
MODULE = PACKAGE.replace("/", ".")
PARENT_NATIVE_SHA = "e92ccde15b62c854fbe68506cabd3a4165c743925e3ed831a580fe713d462451"
CHECKPOINT_SHA = "8c9886d38db879fe86a6904e1c19ba19f5ed604d5db89231ef9adf4d5277c9e0"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cpu():
    return sum(row.ru_utime + row.ru_stime for row in
               (resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)))


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False); stream.write("\n")


def child(command, cwd, output, name, timeout):
    started, started_cpu = time.perf_counter(), cpu()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
               OPENBLAS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    with (output / (name + ".stdout")).open("x") as stdout, (output / (name + ".stderr")).open("x") as stderr:
        result = subprocess.run(command, cwd=cwd, env=env, stdout=stdout, stderr=stderr, timeout=timeout)
    write(output / (name + ".EXECUTION.json"), {"command": command, "exit_code": result.returncode,
        "cpu_seconds": cpu() - started_cpu, "wall_seconds": time.perf_counter() - started,
        "formal_DEV_accessed": False})
    if result.returncode != 0:
        raise RuntimeError("Qualification stage failed; complete source/output retained: " + name)


def run(args):
    started, started_cpu = time.perf_counter(), cpu()
    if sha(args.archive) != args.archive_sha256 or sha(args.checkpoints) != CHECKPOINT_SHA:
        raise ValueError("The frozen source and exact original four ancestor inputs are required")
    if sha(args.parent_study / "NATIVE_RUN.json") != PARENT_NATIVE_SHA:
        raise ValueError("The original complete parent experiment must be pinned before this study")
    with zipfile.ZipFile(args.archive) as archive:
        manifest_bytes = archive.read("FINAL_SOURCE_MANIFEST.json")
    if hashlib.sha256(manifest_bytes).hexdigest() != args.source_sha256:
        raise ValueError("The source archive manifest identity differs")
    source_files = json.loads(manifest_bytes)["files"]
    if (sha(args.qualifier) != source_files[PACKAGE + "/closure_v3/compute/run_online_portfolio_qualification_v4.py"]
            or sha(__file__) != source_files[PACKAGE + "/closure_v3/compute/qualify_bound_portfolio_v4.py"]):
        raise ValueError("Qualification entry scripts must be part of the same frozen source")
    output = args.output.resolve(); output.mkdir(parents=True, exist_ok=False)
    write(output / "PLAN.json", {"source_manifest_sha256": args.source_sha256, "source_archive_sha256": args.archive_sha256,
        "parent_completion_sha256": PARENT_NATIVE_SHA, "checkpoint_manifest_sha256": CHECKPOINT_SHA,
        "ordered_stages": ["24_unit_tests_with_95_actual_requests", "TRAIN_only_Q41_fit_and_exact_Q5_import",
                           "160_cold_bound_actual_qualification_requests", "independent_all_bytes_readback_and_archive"],
        "formal_DEV_accessed": False, "host": "rog", "device": "cpu", "torch_threads": 1,
        "nice": os.getpriority(os.PRIO_PROCESS, 0), "python": sys.version, "platform": platform.platform(),
        "performance_benchmark_claimed": False})
    try:
        child([sys.executable, str(args.qualifier), "--archive", str(args.archive), "--archive-sha256", args.archive_sha256,
            "--source-sha256", args.source_sha256, "--output", str(output / "unit")], output, output, "UNIT", 300)
        source = output / "unit/source"; source_manifest = source / "FINAL_SOURCE_MANIFEST.json"
        unit = json.loads((output / "unit/RUN.json").read_text())
        if unit["source_manifest_sha256"] != args.source_sha256 or unit["test_result"] != {
                "ran": 24, "failures": 0, "errors": 0, "skipped": 0, "success": True}:
            raise ValueError("The same complete source must pass every actual unit qualification")
        parent_frozen = args.parent_study / "frozen/FROZEN_BEFORE_CAL.json"
        child([sys.executable, "-m", MODULE + ".fit_online_portfolio_v4", "--checkpoint-manifest", str(args.checkpoints),
            "--parent-frozen", str(parent_frozen), "--parent-native", str(args.parent_study / "NATIVE_RUN.json"),
            "--parent-native-sha256", PARENT_NATIVE_SHA, "--train-blocks", str(args.parent_study / "BLOCKS_TRAIN.json"),
            "--source-manifest", str(source_manifest), "--source-sha256", args.source_sha256,
            "--output", str(output / "fit")], source, output, "FIT", 900)
        frozen_path = output / "fit/FROZEN_BEFORE_DEV.json"; frozen_sha = sha(frozen_path)
        print(json.dumps({"stage": "TRAIN_ONLY_POLICIES_FROZEN", "sha256": frozen_sha}), flush=True)
        child([sys.executable, "-m", MODULE + ".evaluate_online_portfolio_v4", "--checkpoint-manifest", str(args.checkpoints),
            "--frozen", str(frozen_path), "--frozen-sha256", frozen_sha, "--parent-frozen", str(parent_frozen),
            "--source-manifest", str(source_manifest), "--source-sha256", args.source_sha256,
            "--output", str(output / "bound"), "--index", "0", "--integration"], source, output, "BOUND", 300)
        sys.path.insert(0, str(source))
        from experiments.multimodal_output_portfolio.joint_hepta_20261029.online_portfolio_binding_v4 import read_bound_frozen
        from experiments.multimodal_output_portfolio.joint_hepta_20261029.online_portfolio_coordinator_v4 import inspect_online_block
        from experiments.multimodal_output_portfolio.joint_hepta_20261029.online_portfolio_study_v4 import OnlinePlanV4
        from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import verify_source
        from experiments.multimodal_output_portfolio.joint_hepta_20261029.runtime import TARIFF

        verify_source(source_manifest, args.source_sha256)
        frozen, _ = read_bound_frozen(frozen_path, frozen_sha, source_sha256=args.source_sha256, parent_frozen_path=parent_frozen)
        bound_seal_sha = sha(output / "bound/FINAL_SEAL.json")
        _, verification = inspect_online_block(output / "bound", bound_seal_sha, OnlinePlanV4(True), index=0,
            source_sha256=args.source_sha256, frozen=frozen, frozen_sha256=frozen_sha)
        if verification["verification"] != {"actual_requests": 160, "verified_media_files": 640,
                "failed_requests_retained": 0, "actual_query_count": 96}:
            raise ValueError("The actual bound qualification did not exercise all five policies and four original ancestors")
        write(output / "BOUND_VERIFIED.json", verification)
        sealer_path = source / PACKAGE / "closure_v3/compute/seal_sampled_headroom_tree_v3.py"
        spec = importlib.util.spec_from_file_location("online_complete_tree_sealer", sealer_path)
        sealer = importlib.util.module_from_spec(spec); spec.loader.exec_module(sealer)
        archive_path = output.with_name(output.name + ".tar.gz")
        archive_receipt = sealer.seal(output, archive_path)
        if archive_receipt["actual_trajectories"] != 255 or archive_receipt["actual_media_files"] != 1012:
            raise ValueError("The complete qualified archive omitted actual unit or bound outputs")
        elapsed_cpu, elapsed_wall = cpu() - started_cpu, time.perf_counter() - started
        service = sum(json.loads(path.read_text())["service_cost"] for path in (output / "unit/test_episodes").rglob("TRAJECTORY.json"))
        service += json.loads((output / "bound/FINAL_SEAL.json").read_text())["service_cost"]
        receipt = {"schema": "hepta.online-portfolio.bound-qualification.v4", "source_manifest_sha256": args.source_sha256,
            "source": str(source), "source_archive_sha256": args.archive_sha256, "FROZEN_BEFORE_DEV_sha256": frozen_sha,
            "frozen": str(frozen_path), "original_checkpoint_manifest_sha256": CHECKPOINT_SHA,
            "parent_completion_sha256": PARENT_NATIVE_SHA, "unit_tests": unit["test_result"],
            "unit_RUN_sha256": sha(output / "unit/RUN.json"), "unit_actual_requests": 95,
            "actual_bound_requests": 160, "actual_bound_media_files": 640, "bound_failed_requests": 0,
            "bound_final_seal_sha256": bound_seal_sha, "complete_archive_readback_verified": True,
            "archive": archive_receipt, "versions": unit["versions"], "formal_DEV_accessed": False,
            "performance_benchmark_claimed": False, "whole_process_cpu_seconds": elapsed_cpu,
            "whole_process_wall_seconds": elapsed_wall, "service_cost": service,
            "whole_process_cost": service + TARIFF["cpu_second"] * elapsed_cpu + TARIFF["wall_second"] * elapsed_wall,
            "nested_receipts_are_not_disjoint": True, "scope": "qualifier_entry_through_complete_archive_readback; excludes_this_final_receipt"}
        receipt_path = output.with_name(output.name + ".QUALIFIED.json")
        write(receipt_path, receipt)
        print(json.dumps({"qualified_receipt": str(receipt_path), "sha256": sha(receipt_path),
                          "actual_requests": 255, "formal_DEV_accessed": False}), flush=True)
    except BaseException as exc:
        write(output.with_name(output.name + ".ABORTED.json"), {"type": type(exc).__name__, "error": str(exc),
            "all_partial_files_retained": True, "formal_DEV_accessed": False, "source_manifest_sha256": args.source_sha256})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "qualifier", "checkpoints", "parent-study", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--archive-sha256", required=True); parser.add_argument("--source-sha256", required=True)
    run(parser.parse_args())
