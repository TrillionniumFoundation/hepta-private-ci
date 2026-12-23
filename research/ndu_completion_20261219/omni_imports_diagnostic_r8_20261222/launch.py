"""SOURCE ONLY: private wheels then one owned imports-only diagnostic process."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import sys
import time
import traceback
import zipfile

HERE = Path(__file__).resolve().parent


def preimport(source, freeze_sha):
    raw = (source / "SOURCE_FREEZE.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != freeze_sha:
        raise ValueError("preimport_freeze_identity")
    fixed = json.loads(raw)
    if {p.name for p in source.iterdir()} != set(fixed["sources"]) | {"SOURCE_FREEZE.json"}:
        raise ValueError("preimport_closed_source_directory")
    for name, item in fixed["sources"].items():
        p = source / name
        if p.is_symlink() or not p.is_file() or p.stat().st_size > 134217728:
            raise ValueError("preimport_ordinary_source")
        data = p.read_bytes()
        if {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()} != item:
            raise ValueError("preimport_source_bytes")
    sys.path.insert(0, str(source))


def publication_gate(source, receipt_path, expected_sha, publication):
    from full_common import SOURCES, identity, read_json, require
    receipt_identity = identity(receipt_path, 1 << 20)
    require(receipt_identity["sha256"] == expected_sha, "actual_publication_receipt_identity")
    receipt = read_json(receipt_path)
    require(receipt["schema"] == "hepta.omni.fulltext.publication.v1" and
            receipt["repository"] == "TrillionniumFoundation/hepta-private-ci" and
            receipt["source_publication"] == publication and len(publication) == 40 and
            all(c in "0123456789abcdef" for c in publication), "actual_fixed_publication")
    require(receipt["actual_ls_remote"] == {"exit_code": 0, "observed_commit": publication},
            "actual_remote_ref_terminal")
    require(set(receipt["files"]) == set(SOURCES) | {"SOURCE_FREEZE.json"}, "complete_git_readback_set")
    for name, row in receipt["files"].items():
        raw = (source / name).read_bytes()
        observed = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                    "git_blob_sha": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}
        require(all(row[k] == v for k, v in observed.items()) and row["content_equal"] is True and
                row["git_blob_equal"] is True, "fixed_git_source_content_" + name)
    return {"identity": receipt_identity, "source_publication": publication, "files_verified": len(SOURCES) + 1}


def closed_stage(directory):
    from full_common import identity, inventory, read_json, require
    table = read_json(directory / "MANIFEST.json")
    actual = inventory(directory)
    actual.pop("MANIFEST.json")
    require(table["schema"] == "hepta.omni.fulltext.evidence.v1" and
            table["files"] == actual, "complete_worker_manifest")
    return identity(directory / "MANIFEST.json")


def main():
    p = argparse.ArgumentParser()
    for flag in ("inputs", "work", "archive", "summary", "publication-receipt", "parent-cache"):
        p.add_argument("--" + flag, type=Path, required=True)
    for flag in ("freeze-sha256", "publication", "receipt-sha256"):
        p.add_argument("--" + flag, required=True)
    p.add_argument("--provider-started-monotonic", type=float, required=True)
    args = p.parse_args()
    preimport(HERE, args.freeze_sha256)
    from full_common import FILE_LIMIT, LOG_LIMIT, SOURCES, environment, identity, inventory, read_json, require, verify, write_json, seal
    from worker import Journal
    for name in ("inputs", "work", "archive", "summary", "publication_receipt", "parent_cache"):
        setattr(args, name, getattr(args, name).resolve())
    require(sys.pycache_prefix is not None and Path(sys.pycache_prefix).resolve() == args.parent_cache and
            args.parent_cache.is_dir() and not args.parent_cache.is_symlink() and
            not list(args.parent_cache.rglob("*")), "new_empty_parent_pycache")
    require(len({args.work, args.archive, args.summary}) == 3, "distinct_create_only_output_paths")
    for target in (args.work, args.archive, args.summary):
        require(not target.exists() and not target.is_relative_to(HERE) and
                not target.is_relative_to(args.inputs), "owned_new_output_scope")
    require(not args.archive.is_relative_to(args.work) and not args.summary.is_relative_to(args.work),
            "artifacts_outside_work_tree")
    os.umask(0o077)
    started = args.provider_started_monotonic
    require(0 < started <= time.monotonic() and time.monotonic() - started < 180,
            "same_host_bootstrap_clock_includes_public_assets")
    args.work.mkdir(parents=True, exist_ok=False)
    evidence = args.work / "evidence"
    evidence.mkdir()
    journal = Journal(evidence / "outer_events.jsonl")
    def emit(item):
        try:
            journal(item)
        except BaseException:
            pass  # Journal permanently latches; never interrupt Owner cleanup callbacks.
    result = {"schema": "hepta.omni.imports-diagnostic.owned-run.v1", "passed": False,
              "source_publication": args.publication, "source_freeze_sha256": args.freeze_sha256,
              "install_attempts": 0, "science_attempts": 0, "automatic_retries": 0,
              "old_unknown_provider_job_resubmitted": False,
              "repair_revision": "R8_imports_only_rejection_diagnostics",
              "pristine_environment_claimed": False}
    target = args.work / "target"
    before_target = None
    archive_evidence = None
    cancellation = {"sigterm_observed": False}
    def cancelled(signum, frame):
        cancellation.update(sigterm_observed=True, observed_monotonic=time.monotonic())
        journal.errors.append({"type": "OfficialCancellation", "signal": signum})
        signal.signal(signal.SIGTERM, signal.SIG_IGN)  # Repeated TERM must not interrupt owned cleanup.
        raise KeyboardInterrupt("official_SIGTERM_cancelled_this_job")
    signal.signal(signal.SIGTERM, cancelled)
    try:
        result["publication_receipt"] = publication_gate(HERE, args.publication_receipt,
            args.receipt_sha256, args.publication)
        result["identity_before"] = verify(HERE, args.inputs, args.freeze_sha256)
        result["environment_before"] = environment()
        require(shutil.disk_usage(args.work).free >= 512 << 20, "initial_owned_disk_capacity")
        for directory, paths in (("source", [HERE / n for n in (*SOURCES, "SOURCE_FREEZE.json")]),
                                 ("inputs", [args.inputs / n for n in result["identity_before"]["inputs"]])):
            destination = evidence / directory
            destination.mkdir()
            base = HERE if directory == "source" else args.inputs
            for path in paths:
                copied = destination / path.relative_to(base)
                copied.parent.mkdir(parents=True, exist_ok=True)
                with copied.open("xb") as out:
                    out.write(path.read_bytes())
                require(identity(copied) == identity(path), "snapshot_exact_original_bytes")
        with (evidence / "PUBLICATION_RECEIPT.json").open("xb") as out:
            out.write(args.publication_receipt.read_bytes())
        sys.path.insert(0, str(args.inputs / "bootstrap"))
        from owned_run import load_owner, run_owned
        from run_once import fetch_wheels, archive_evidence
        Owner, info_dict = load_owner(args.inputs / "runtime/ownership.py")
        wheels = read_json(HERE / "WHEELS.json")
        paths = fetch_wheels(wheels, args.work / "wheelhouse", started + 180, emit)
        uncompressed = 0
        for path in paths:
            with zipfile.ZipFile(path) as handle:
                uncompressed += sum(item.file_size for item in handle.infolist())
        require(shutil.disk_usage(args.work).free >= uncompressed + (64 << 20), "measured_install_disk_budget")
        for name in ("tmp", "cache", "pycache_install", "pycache_worker"):
            (args.work / name).mkdir()
        overrides = {"TMPDIR": str(args.work / "tmp"), "HF_HOME": str(args.work / "cache"),
                     "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1",
                     "HF_HUB_DISABLE_TELEMETRY": "1", "PYTHONDONTWRITEBYTECODE": "1",
                     "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2"}
        os.environ.update(overrides)
        result["process_local_environment_overrides"] = overrides
        pip = [sys.executable, "-I", "-B", "-X", "pycache_prefix=" + str(args.work / "pycache_install"),
               "-m", "pip", "--isolated", "--disable-pip-version-check", "install", "--no-index", "--no-deps",
               "--no-compile", "--no-cache-dir", "--retries", "0", "--target", str(target),
               "--report", str(evidence / "pip_report.json"), *map(str, paths)]
        result["install_attempts"] = 1
        result["install"] = run_owned(Owner, info_dict, pip, evidence / "install", 180,
                                      started + 360, emit, journal.errors)
        require(result["install"]["passed"] and result["install"]["descendants"]["observed"] == [],
                "actual_owned_install_not_clean")
        require(not list((args.work / "pycache_install").rglob("*")) and
                (evidence / "pip_report.json").is_file(), "install_cache_and_report")
        before_target = inventory(target)
        write_json(evidence / "TARGET_FILES_BEFORE.json", before_target)
        command = [sys.executable, "-I", "-B", "-X", "pycache_prefix=" + str(args.work / "pycache_worker"),
                   str(HERE / "worker.py"), "--inputs", str(args.inputs), "--target", str(target),
                   "--output", str(evidence / "science"), "--freeze-sha256", args.freeze_sha256,
                   "--publication", args.publication, "--publication-receipt", str(args.publication_receipt),
                   "--receipt-sha256", args.receipt_sha256, "--started-monotonic", repr(started)]
        require(time.monotonic() < started + 480 and not journal.errors, "science_before_deadline_and_no_io_failure")
        result["science_attempts"] = 1
        result["science"] = run_owned(Owner, info_dict, command, evidence / "science_process", 1200,
                                      started + 1210, emit, journal.errors)
        require(result["science"]["passed"] and result["science"]["descendants"]["observed"] == [],
                "actual_owned_science_not_clean")
        result["science_manifest"] = closed_stage(evidence / "science")
        worker = read_json(evidence / "science/RESULT.json")
        require(worker["schema"] == "hepta.omni.imports-diagnostic.worker.v1" and worker["passed"] is True and
                worker["source_publication"] == args.publication and
                worker["identity_before"] == worker["identity_after"] == result["identity_before"] and
                worker["diagnostic_goal"] == "imports_closure_only" and
                worker["diagnostic_completed"] is True and
                worker["diagnostic"] == {"scope": "imports_closure_only", "completed_phase": "provenance_imported",
                    "actual_requests": 0, "actual_backbone_forwards": 0, "checkpoint_reader_calls": 0,
                    "checkpoint_body_bytes": 0, "model_construction_calls": 0,
                    "skipped_stages": ["native_abi", "meta", "load", "ready", "generate"]} and
                not any(name in worker for name in ("native_abi", "meta", "load_commit", "text")) and
                worker["pre_ready_calls"] == {"frontend_calls": 0, "neural_calls_before_ready": 0} and
                worker["weight_files_written"] == worker["optimizer_updates"] == 0 and
                worker["journal"]["text_records"] == worker["journal"]["pending_reserved_bytes"] == 0 and
                worker["official_torch_wire"]["complete_verified"] is True and
                worker["official_torch_wire"]["bytes"] == 554620639 and
                worker["official_torch_overlay"]["all_overlay_members_verified"] is True and
                worker["loaded_closure"]["all_known_files_unchanged"] is True and
                worker["runtime_policy"]["phase"] == "provenance_imported",
                "complete_imports_only_diagnostic_required")
        result["actual_diagnostic"] = worker["diagnostic"]
        require(not list((args.work / "pycache_worker").rglob("*")), "worker_fresh_pycache_empty")
        stream_bytes = sum(v["bytes"] for key in ("install", "science") for v in result[key]["streams"].values())
        require(stream_bytes <= LOG_LIMIT, "all_owned_stdout_stderr_budget")
        result["owned_stream_bytes"] = stream_bytes
        result["passed"] = True
    except BaseException as exc:
        result.update(passed=False, failure_type=type(exc).__name__, failure=str(exc), traceback=traceback.format_exc())
    finally:
        try:
            result["identity_after"] = verify(HERE, args.inputs, args.freeze_sha256)
            require(result.get("identity_before") == result["identity_after"], "source_and_inputs_unchanged")
            if target.exists():
                after_target = inventory(target)
                write_json(evidence / "TARGET_FILES_AFTER.json", after_target)
                if before_target is not None:
                    require(before_target == after_target, "private_target_changed_during_science")
            result["environment_after"] = environment(capacity=False)
            require(not list(args.parent_cache.rglob("*")), "parent_pycache_stayed_empty")
            require(time.monotonic() < started + 1300, "pre_archive_absolute_deadline")
        except BaseException:
            result["passed"] = False
            result["final_identity_error"] = traceback.format_exc()
        emit({"event": "outer_finished", "passed_before_log_close": result["passed"]})
        journal.close()
        result["event_io_errors"] = journal.errors
        result["event_overflow"] = journal.overflow
        result["cancellation"] = cancellation
        result["passed"] = result["passed"] and not journal.errors and not cancellation["sigterm_observed"]
        result["elapsed_before_archive_seconds"] = time.monotonic() - started
        result["actual_outer_OS_exit_requires_provider_terminal"] = True
        result["runtime_assignment_release_requires_separate_official_receipt"] = True
        write_json(evidence / "RESULT.json", result)
        manifest = seal(evidence)
    if archive_evidence is None:
        raise RuntimeError("failed_before_archive_helper_import; complete existing raw evidence remains")
    archive = archive_evidence(evidence, args.archive)
    require(time.monotonic() < started + 1350 and archive["bytes"] <= FILE_LIMIT, "final_archive_deadline_and_size")
    summary = {"schema": "hepta.omni.imports-diagnostic.external-summary.v1", "passed": result["passed"],
               "source_publication": args.publication, "source_freeze_sha256": args.freeze_sha256,
               "evidence_manifest": manifest, "archive": archive,
               "elapsed_including_archive_seconds": time.monotonic() - started,
               "planned_outer_exit": 0 if result["passed"] else 1, "actual_outer_exit_is_external": True,
               "diagnostic_goal": "imports_closure_only",
               "actual_requests": result.get("actual_diagnostic", {}).get("actual_requests"),
               "actual_backbone_forwards": result.get("actual_diagnostic", {}).get("actual_backbone_forwards")}
    write_json(args.summary, summary)
    print(json.dumps(summary, separators=(",", ":"), sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
