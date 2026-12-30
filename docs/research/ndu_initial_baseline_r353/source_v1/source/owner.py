"""One finite R353 run in the existing CPU600 child; no process creation."""
from pathlib import Path
import sys
import time

from protocol import (SCIENCE_SECONDS, FINAL_SECONDS, INPUT_BASENAME, R350_BASENAME,
                      SCHEMA, pin, canonical)
from evidence import Evidence
from archive import read_known, build_archive
from archive_validation import check_archive
from budget import WorkBlocks
from inputs import SavedInputs
from driver import run as scientific_run


def source_snapshot(root, rows, destination, evidence):
    for row in rows:
        evidence.check()
        data, meta = read_known(Path(root) / row["name"], 4 * 1024 * 1024 - 1,
                                evidence.record_error)
        actual = pin(data)
        if actual != {"bytes": row["bytes"], "sha256": row["sha256"]}:
            raise ValueError("frozen deployed original changed: " + row["name"])
        destination.append({"name": row["name"], **actual, "metadata": meta})


def run(work_root, bootstrap, started, artifact_path, first_error_callback=None):
    root = Path(work_root)
    evidence = Evidence(root / "output", started, first_error_callback=first_error_callback)
    progress = {}
    result = {"schema": SCHEMA, "complete": False, "scientific_menu_complete": False,
              "bootstrap": bootstrap, "source_before": [], "source_after": [],
              "source_unchanged": False, "private_source_after": None, "work": None,
              "saved_inputs": None, "prior_results": None, "progress": progress,
              "first_error": None, "late_errors": [],
              "execution_scope": "eight direct theta0 interval NNs and saved controls; old64 read only",
              "new_control_solver_root_search_training_sampling": 0,
              "deployed_binary64_inference": False, "adoption_performed": False, "adopt": False,
              "public_eval_already_observed": True, "physical_costs_calibrated": False,
              "full_runtime_transitive_file_closure": False}
    blocks, inputs, prior = None, None, None
    try:
        source_snapshot(root, bootstrap["managed_files"], result["source_before"], evidence)
        if time.monotonic() >= started + SCIENCE_SECONDS:
            raise TimeoutError("common science deadline exhausted by preparation")
        index, _ = read_known(root / "INPUT_ARCHIVE_INDEX.expected.json", 65536,
                               evidence.record_error)
        private_root = Path(bootstrap["private_input"]["path"]).parent
        inputs = SavedInputs(private_root / INPUT_BASENAME, index, evidence,
                             started + SCIENCE_SECONDS, started + FINAL_SECONDS)
        result["saved_inputs"] = inputs.report
        inputs.admit()
        evidence.write_bytes("INPUT_ARCHIVE_INDEX.original.json", index)
        prior_index, _ = read_known(root / "R350_RESULT_INDEX.expected.json", 65536,
                                    evidence.record_error)
        prior = SavedInputs(private_root / R350_BASENAME, prior_index, evidence,
                            started + SCIENCE_SECONDS, started + FINAL_SECONDS, kind="r350")
        result["prior_results"] = prior.report
        prior.admit()
        evidence.write_bytes("R350_RESULT_INDEX.original.json", prior_index)
        blocks = WorkBlocks(started + SCIENCE_SECONDS)
        outcome = scientific_run(inputs, prior, evidence, blocks, progress)
        result["scientific_menu_complete"] = outcome["scientific_menu_complete"]
    except BaseException as error:
        evidence.record_error(error, "experiment")
        if blocks is not None:
            blocks.fail(error, "owner")
    finally:
        if blocks is not None:
            try:
                result["work"] = blocks.report()
            except BaseException as error:
                evidence.record_error(error, "post-work-report")
        if inputs is not None:
            try:
                inputs.postcheck()
            except BaseException as error:
                evidence.record_error(error, "post-saved-inputs")
        if prior is not None:
            try:
                prior.postcheck()
            except BaseException as error:
                evidence.record_error(error, "post-prior-results")
        try:
            source_snapshot(root, bootstrap["managed_files"], result["source_after"], evidence)
            result["source_unchanged"] = result["source_before"] == result["source_after"]
            if not result["source_unchanged"]:
                raise ValueError("source before/after mismatch or incomplete prefix")
        except BaseException as error:
            evidence.record_error(error, "post-source")
        try:
            original = bootstrap["private_input"]
            data, identity = read_known(original["path"], 4 * 1024 * 1024 - 1,
                                        evidence.record_error)
            result["private_source_after"] = {**pin(data), "metadata": identity}
            if pin(data) != original["pin"] or identity != original["metadata"]:
                raise ValueError("private source input changed")
        except BaseException as error:
            evidence.record_error(error, "post-private-source")
    result["complete"] = bool(result["scientific_menu_complete"] and result["source_unchanged"]
                              and inputs is not None
                              and inputs.report.get("archive_unchanged") is True
                              and inputs.report.get("members_unchanged") is True
                              and prior is not None
                              and prior.report.get("archive_unchanged") is True
                              and prior.report.get("members_unchanged") is True
                              and evidence.first is None)
    result["first_error"], result["late_errors"] = evidence.first_record, list(evidence.late_errors)
    result["evidence_snapshot"] = evidence.snapshot()
    result["snapshot_scope"] = "before RESULT publication; archive roundtrip is in final stdout"
    result_pin, archive, roundtrip = None, None, None
    try:
        result_pin = evidence.write_json("RESULT.json", result)
    except BaseException as error:
        evidence.record_error(error, "result-publication")
    try:
        entries = list(bootstrap["managed_files"])
        entries.extend({"name": "output/" + row["name"], "bytes": row["bytes"],
                        "sha256": row["sha256"], "complete": row["complete"]}
                       for row in evidence.files.values())
        archive = build_archive(root, artifact_path, entries, started, evidence)
        roundtrip = check_archive(archive, started, evidence)
    except BaseException as error:
        evidence.record_error(error, "archive")
    complete = bool(result["complete"] and result_pin is not None and archive is not None
                    and roundtrip is not None and evidence.first is None)
    try:
        summary = {"schema": SCHEMA + ".summary", "complete": complete,
                   "scientific_menu_complete": result["scientific_menu_complete"],
                   "work": result["work"], "result": result_pin, "artifact": archive,
                   "archive_roundtrip": roundtrip, "actual_calls": progress.get("actual_calls"),
                   "aggregate": progress.get("aggregate"), "first_error": evidence.first_record,
                   "late_errors": evidence.late_errors,
                   "archive_failures_do_not_erase_completed_science": True,
                   "elapsed_seconds": time.monotonic() - started}
        sys.stdout.buffer.write(canonical(summary))
        sys.stdout.buffer.flush()
    except BaseException as error:
        evidence.record_error(error, "summary-publication")
        if evidence.first is not None:
            raise evidence.first.with_traceback(evidence.first.__traceback__)
        raise
    return 0 if complete else 1
