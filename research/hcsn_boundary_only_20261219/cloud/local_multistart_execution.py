"""Prepare, or explicitly execute once, a committed local v2 qualification.

Preparation is the default and never imports scientific modules. Execution
restores exact committed bytes into a separate directory, runs the frozen
regressions, and retains both starts, all failures, logs, and total costs.
"""

import argparse
import ast
import datetime
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tarfile
import time
import traceback


PREFIX = "research/hcsn_boundary_only_20261219/"
ENTRY = PREFIX + "run_joint_multistart.py"
SOURCE_FREEZE = PREFIX + "SOURCE_FREEZE.json"
SEEDS = [2301, 2302, 2303]
STARTS = [[-0.5, 1.2, 0.2, 0.25, -0.05], [0.5, 1.2, 0.2, 0.25, -0.05]]


def digest(content):
    return hashlib.sha256(content).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def relative_name(name):
    path = PurePosixPath(name)
    if path.is_absolute() or any(part in ("", ".", "..") for part in name.split("/")):
        raise ValueError("Invalid frozen source path")
    return path


def protocol_literal(content):
    for node in ast.parse(content.decode()).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "PROTOCOL" for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError("No literal v2 PROTOCOL declaration")


def retain_cost_checks(results):
    """Verify retention and arithmetic; this never invokes the scientific model."""
    checks = []
    for seed in SEEDS:
        attempts = []
        for index in range(2):
            record = json.loads((results / f"seed_{seed}_start_{index}.json").read_text())
            array = results / f"seed_{seed}_start_{index}.npz"
            expected = record["array_artifact"]
            if array.stat().st_size != expected["bytes"] or digest(array.read_bytes()) != expected["sha256"]:
                raise ValueError("Retained trial arrays differ from scientific record")
            if record["start_index"] != index or record["initial_vector"] != STARTS[index]:
                raise ValueError("Retained trial identity differs from frozen protocol")
            attempts.append(record)
        selection = json.loads((results / f"seed_{seed}_selection.json").read_text())
        total = sum(item["complete_seconds"] for item in attempts)
        if abs(total - selection["total_attempt_seconds"]) > 1e-8 * max(1., abs(total)):
            raise ValueError("Selection cost omitted or changed an attempt")
        candidates = [(index, item["final_train_loss"]) for index, item in enumerate(attempts)
                      if "final_train_loss" in item and isinstance(item["final_train_loss"], (int, float))
                      and float("-inf") < item["final_train_loss"] < float("inf")]
        selected = min(candidates, key=lambda item: item[1])[0] if candidates else None
        if selection["selection_field"] != "final_train_loss" or selection["selected_start"] != selected:
            raise ValueError("Saved selection is not the minimum training loss")
        checks.append({"seed": seed, "both_original_attempts_retained": True,
                       "selection_by_saved_training_loss_verified": True,
                       "complete_attempt_seconds": total, "selected_start": selected})
    return checks


def run(args):
    if re.fullmatch(r"[0-9a-f]{40}", args.source_commit) is None:
        raise ValueError("A complete immutable Git commit is required")
    if not 1 <= args.timeout_seconds <= 600:
        raise ValueError("Scientific timeout must be between 1 and 600 seconds")
    modules = args.test_module or ["test_boundary_only", "test_direct_identification"]
    if any(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) is None for name in modules):
        raise ValueError("Invalid regression module name")
    repository, output = args.repo.resolve(), args.output.resolve()
    for target in (output, output.with_name(output.name + ".tar.gz"),
                   output.with_name(output.name + ".archive_identity.json")):
        if target.exists():
            raise FileExistsError("An execution or preparation target already exists: " + str(target))
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    source = output / "source"
    receipt_path = output / "execution_receipt.json"
    receipt = {
        "schema": "hcsn.boundary-only.local-multistart-execution.v2",
        "provider": "local_cpu_fallback", "accelerator": "cpu",
        "source_commit": args.source_commit, "status": "preparing",
        "started_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "execution_requested": args.execute, "scientific_execution_started": False,
        "automatic_retries": 0, "qualification_seeds": SEEDS,
        "scientific_wall_limit_seconds": args.timeout_seconds,
        "parallel_scientific_processes": 1,
        "cloud_allocation_attempts": 0,
        "fallback_basis": "Prior official Colab request confirmed released and never dispatched; root separately authorized this small local follow-up.",
        "phase_seconds": {}, "failure": None,
    }
    write_json(receipt_path, receipt)
    controller = Path(__file__).read_bytes()
    (output / "local_multistart_execution.py").write_bytes(controller)
    receipt["controller_sha256"] = digest(controller)
    restored = {}
    exit_code = 2

    def committed(name):
        relative_name(name)
        return subprocess.run(["git", "show", args.source_commit + ":" + name], cwd=repository,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout

    def restore(name, content):
        destination = source.joinpath(*relative_name(name).parts)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
        restored[name] = {"bytes": len(content), "sha256": digest(content)}

    try:
        tick = time.perf_counter()
        if committed(PREFIX + "cloud/local_multistart_execution.py") != controller:
            raise ValueError("Execution controller differs from the declared source commit")
        freeze_bytes = committed(SOURCE_FREEZE)
        freeze = json.loads(freeze_bytes)
        restore(SOURCE_FREEZE, freeze_bytes)
        for item in freeze["files"]:
            content = committed(item["path"])
            if len(content) != item["bytes"] or digest(content) != item["sha256"]:
                raise ValueError("Original dependency changed: " + item["path"])
            restore(item["path"], content)
        entry_bytes = committed(ENTRY)
        restore(ENTRY, entry_bytes)
        protocol = protocol_literal(entry_bytes)
        if (protocol["qualification_seeds"] != SEEDS or protocol["initial_vectors"] != STARTS
                or protocol["maximum_iterations_per_start"] != 80
                or protocol["minimum_train_loss_reduction"] != 1000.
                or protocol["minimum_heldout_loss_reduction"] != 1000.):
            raise ValueError("Committed protocol differs from the declared v2 execution plan")
        for module in modules:
            name = PREFIX + module + ".py"
            if name not in restored:
                restore(name, committed(name))
        write_json(output / "protocol_snapshot.json", protocol)
        write_json(output / "source_manifest.json", {
            "source_commit": args.source_commit, "files": restored,
            "protocol_extracted_by_ast_without_import": True,
            "source_isolation": "Exact committed bytes; child's git show reads original object database without changing its worktree.",
        })
        receipt["phase_seconds"]["source_preparation"] = time.perf_counter() - tick
        if not args.execute:
            receipt["status"] = "prepared_not_executed"
            exit_code = 0
        else:
            env = dict(os.environ)
            for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
                env[variable] = "1"
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            env["GIT_DIR"] = subprocess.check_output(
                ["git", "rev-parse", "--absolute-git-dir"], cwd=repository, text=True).strip()
            env["GIT_WORK_TREE"] = str(source)
            receipt["threads"] = {key: env[key] for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}
            tick = time.perf_counter()
            with (output / "regression.stdout.log").open("wb") as stdout, (output / "regression.stderr.log").open("wb") as stderr:
                regression = subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", *modules],
                                            cwd=source / PREFIX, env=env, stdout=stdout, stderr=stderr, timeout=60)
            receipt["phase_seconds"]["frozen_regressions"] = time.perf_counter() - tick
            receipt["regression_modules"], receipt["regression_exit_code"] = modules, regression.returncode
            if regression.returncode != 0:
                raise ValueError("Frozen regression gate failed; qualification was not started")
            receipt["status"], receipt["scientific_execution_started"] = "running", True
            write_json(receipt_path, receipt)
            tick = time.perf_counter()
            try:
                with (output / "qualification.stdout.log").open("wb") as stdout, (output / "qualification.stderr.log").open("wb") as stderr:
                    science = subprocess.run([sys.executable, "-B", str(source / ENTRY), "--qualification",
                                              "--source-commit", args.source_commit, "--output", str(output / "results")],
                                             cwd=source, env=env, stdout=stdout, stderr=stderr,
                                             timeout=args.timeout_seconds)
            finally:
                receipt["phase_seconds"]["qualification_process"] = time.perf_counter() - tick
            receipt["scientific_exit_code"] = science.returncode
            summary = json.loads((output / "results/summary.json").read_text())
            receipt["qualification_summary"] = summary
            if summary["seeds"] != SEEDS or summary["provider"] != "local_cpu_fallback":
                raise ValueError("Scientific summary changed execution identity")
            if json.loads((output / "results/protocol.json").read_text()) != protocol:
                raise ValueError("Executed protocol differs from committed declaration")
            tick = time.perf_counter()
            receipt["all_attempt_retention_checks"] = retain_cost_checks(output / "results")
            receipt["phase_seconds"]["artifact_and_cost_checks"] = time.perf_counter() - tick
            passed = science.returncode == 0 and summary["all_passed"] is True
            receipt["status"] = "complete" if passed else "scientific_gate_failed"
            exit_code = 0 if passed else 1
    except Exception as error:
        receipt["status"] = "execution_failed"
        receipt["failure"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    finally:
        receipt["source_identity_after"] = bool(restored) and all(
            (source / name).is_file() and digest((source / name).read_bytes()) == item["sha256"]
            for name, item in restored.items())
        if not receipt["source_identity_after"]:
            receipt["status"], exit_code = "source_identity_failed", 2
        receipt["completed_at_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        receipt["elapsed_before_packaging_seconds"] = time.perf_counter() - started
        receipt["exit_code"] = exit_code
        write_json(receipt_path, receipt)
        paths = sorted(p for p in output.rglob("*") if p.is_file())
        if any(p.is_symlink() for p in output.rglob("*")):
            raise ValueError("Unexpected symlink in task-owned results")
        files = [{"path": p.relative_to(output).as_posix(), "bytes": p.stat().st_size,
                  "sha256": digest(p.read_bytes())} for p in paths]
        write_json(output / "artifact_manifest.json", {"source_commit": args.source_commit, "files": files})
        paths.append(output / "artifact_manifest.json")
        archive_path = output.with_name(output.name + ".tar.gz")
        tick = time.perf_counter()
        with archive_path.open("xb") as raw:
            with gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0) as compressed:
                with tarfile.open(fileobj=compressed, mode="w") as archive:
                    for path in paths:
                        info = archive.gettarinfo(str(path), arcname=path.relative_to(output).as_posix())
                        info.mtime, info.uid, info.gid, info.uname, info.gname, info.mode = 0, 0, 0, "", "", 0o600
                        with path.open("rb") as content:
                            archive.addfile(info, content)
        bundle_receipt = {"provider": "local_cpu_fallback", "source_commit": args.source_commit,
                          "status": receipt["status"], "all_original_attempts_preserved": bool(receipt.get("all_attempt_retention_checks")),
                          "archive": {"file": archive_path.name, "bytes": archive_path.stat().st_size,
                                      "sha256": digest(archive_path.read_bytes())},
                          "packaging_seconds": time.perf_counter() - tick,
                          "complete_controller_seconds": time.perf_counter() - started,
                          "scientific_exit_code": receipt.get("scientific_exit_code"), "controller_exit_code": exit_code}
        write_json(output.with_name(output.name + ".archive_identity.json"), bundle_receipt)
        print(json.dumps(bundle_receipt))
    return exit_code


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--execute", action="store_true", help="Run the qualification once after preparation; otherwise restore only")
    parser.add_argument("--test-module", action="append", help="Frozen unittest module; repeat for multiple modules")
    parser.add_argument("--timeout-seconds", type=int, default=600)
    raise SystemExit(run(parser.parse_args()))
