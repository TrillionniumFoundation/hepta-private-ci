"""Create a fresh qualified source tree and retain every actual test episode."""

import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import unittest
import zipfile


PACKAGE = "experiments.multimodal_output_portfolio.joint_hepta_20261029"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cpu():
    row = resource.getrusage(resource.RUSAGE_SELF)
    return row.ru_utime + row.ru_stime


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def run(args):
    started, started_cpu = time.perf_counter(), cpu()
    if sha(args.archive) != args.archive_sha256:
        raise ValueError("Source archive differs from the independent pin")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    source = output / "source"
    source.mkdir()
    with zipfile.ZipFile(args.archive) as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        if len(set(names)) != len(names) or sum(entry.file_size for entry in entries) > 4 * 1024 ** 2:
            raise ValueError("Duplicate or oversized source archive")
        for entry in entries:
            relative = Path(entry.filename)
            if relative.is_absolute() or ".." in relative.parts or "\\" in entry.filename or entry.is_dir() or (entry.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError("A source archive member is not a contained regular file")
            target = source / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(archive.read(entry))
    manifest = source / "FINAL_SOURCE_MANIFEST.json"
    if sha(manifest) != args.source_sha256:
        raise ValueError("Extracted final source identity changed")
    sys.path.insert(0, str(source))
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import verify_source
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.budget_v3 import FEES, ServiceBudget
    import torch
    import numpy
    import PIL

    torch.set_num_threads(1)
    verification = verify_source(manifest, args.source_sha256)
    versions = {"python": sys.version, "platform": platform.platform(), "torch": str(torch.__version__),
                "numpy": numpy.__version__, "Pillow": PIL.__version__, "torch_threads": torch.get_num_threads()}
    test_names = [PACKAGE + "." + name for name in ("test_portfolio_ridge_v4", "test_online_portfolio_policy_v4",
        "test_fit_online_portfolio_v4", "test_online_portfolio_study_v4", "test_sampled_portfolio_runtime_v4",
        "test_online_portfolio_binding_v4", "test_online_portfolio_analysis_v4")]
    write(output / "PLAN.json", {"source_manifest_sha256": args.source_sha256, "source_archive_sha256": args.archive_sha256,
        "driver_sha256": sha(__file__), "test_modules": test_names, "planned_tests": 24,
        "planned_actual_test_episodes": 95, "qualification_only": True, "formal_DEV_accessed": False,
        "performance_benchmark_claimed": False, "versions": versions, "nice": os.getpriority(os.PRIO_PROCESS, 0)})
    os.environ["HEPTA_QUALIFICATION_OUTPUT_ROOT"] = str(output / "test_episodes")
    with (output / "STDOUT.txt").open("x") as stdout, (output / "STDERR.txt").open("x") as stderr:
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            result = unittest.TextTestRunner(stream=stderr, verbosity=2).run(unittest.defaultTestLoader.loadTestsFromNames(test_names))
    test_result = {"ran": result.testsRun, "failures": len(result.failures), "errors": len(result.errors),
                   "skipped": len(result.skipped), "success": result.wasSuccessful()}
    write(output / "TEST_RESULT.json", test_result)
    if test_result != {"ran": 24, "failures": 0, "errors": 0, "skipped": 0, "success": True}:
        raise RuntimeError("Qualification tests failed; all source, output and failure evidence is retained")
    counts = {"actual_trajectories": 0, "actual_media_files": 0, "declared_fault_episodes": 0}
    media = {"image": "image.png", "audio": "audio.wav", "video": "video.gif", "text": "text.txt"}
    for path in sorted((output / "test_episodes").rglob("TRAJECTORY.json")):
        row = json.loads(path.read_text())
        audit = json.loads((path.parent / "AUDIT_CLOSE.json").read_text())
        if audit["trajectory_sha256"] != sha(path):
            raise ValueError("Actual trajectory and closing audit disagree")
        budget = ServiceBudget(row["budget"]["initial_service_credits"])
        for event in row["events"]:
            if event["before"] != budget.receipt():
                raise ValueError("Broken actual service-ledger prefix")
            budget = budget.charge(event["action"])
            if event["after"] != budget.receipt() or event["service_credits"] != FEES[event["action"]]:
                raise ValueError("Broken actual service-ledger transition")
        if budget.phase != "delivered" or budget.receipt() != row["budget"]:
            raise ValueError("Incomplete actual final settlement")
        if row["failure"] is None and set(row["artifact_sha256"]) != set(media):
            raise ValueError("A successful test request omitted a required modality")
        for name, pin in row["artifact_sha256"].items():
            if sha(path.parent / "outputs" / media[name]) != pin:
                raise ValueError("An actual delivered file changed")
            counts["actual_media_files"] += 1
        for trace in row["core_trace_files"]:
            if sha(path.parent / trace["path"]) != trace["sha256"]:
                raise ValueError("An actual sampled transition trace changed")
        counts["actual_trajectories"] += 1
        counts["declared_fault_episodes"] += int(row["declared_fault_triggered"])
    if counts != {"actual_trajectories": 95, "actual_media_files": 372, "declared_fault_episodes": 3}:
        raise ValueError("Qualified actual output/failure population differs from the fixed tests")
    verify_source(manifest, args.source_sha256)
    inventory = {str(path.relative_to(output)): sha(path) for path in sorted(output.rglob("*"))
                 if path.is_file() and "__pycache__" not in path.parts}
    write(output / "ALL_FILES.json", {"files": inventory})
    receipt = {"schema": "hepta.online-portfolio.actual-qualification.v4", "source_manifest_sha256": args.source_sha256,
        "source_archive_sha256": args.archive_sha256, "source": verification, "versions": versions,
        "test_result": test_result, **counts, "all_files_sha256": sha(output / "ALL_FILES.json"),
        "cpu_seconds": cpu() - started_cpu, "wall_seconds": time.perf_counter() - started,
        "formal_DEV_accessed": False, "performance_benchmark_claimed": False, "all_original_bytes_retained": True}
    write(output / "RUN.json", receipt)
    print(json.dumps(receipt, sort_keys=True), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        run(args)
    except BaseException as exc:
        if args.output.exists():
            write(args.output / "ABORTED.json", {"error": str(exc), "type": type(exc).__name__,
                "source_manifest_sha256": args.source_sha256, "all_partial_files_retained": True})
        raise
