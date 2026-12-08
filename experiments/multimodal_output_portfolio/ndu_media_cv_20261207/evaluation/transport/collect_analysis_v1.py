"""Collect one complete frozen role using the sealed scientific analyzer.

No model execution, optimizer step, replacement request, or new seed is allowed.
This wrapper binds the dispatch envelopes to the exact role before calling the
unchanged d78 collector, which verifies actual media, core traces and ledgers.
Independent tar-member readback remains a separate retained-evidence check.
"""

import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback


ROOT = Path(
    "/home/qian-qi/HeptaRuntimeTasks/ndu-output-portfolio-456586c72ec9/sampled-media-cv-training-v1"
)
SOURCE = "d78d883473beba7f40c20aaf62cef3aadf545094df0f68c4d4344a3a9cac4f09"
REGISTRY = "1e7e4a0dfaf341d1af66158d55c75f27d997b98ef2985e5b2a64dd4d45edffc8"
QUALIFICATION = "32ddcbfdeb6d391d27eb2c7d383b86740eb08dbc3d254e02dce61bb9f089543f"
PROTOCOL = "5aa0b2973f22db715c646c8c86bd1017fa6c8ff6f9d8fc4e34a12d32bb8914e4"
SELECTION_ASSIGNMENT = (
    "fbf5ae066486f84da14c8cf0c3ee0e6b83dc8f776c030b30e7443329a941d059"
)


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            digest.update(block)
    return digest.hexdigest()


def identity(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def pinned(path, expected):
    if sha(path) != expected:
        raise ValueError("Changed byte identity: " + str(path))
    return json.loads(Path(path).read_bytes())


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", required=True, choices=("SELECTION", "TEST"))
    parser.add_argument("--assignment-sha256", required=True)
    parser.add_argument("--selection-sha256")
    args = parser.parse_args()
    role = args.role
    expected_count, shard_count, width = (
        (34496, 16, 2156) if role == "SELECTION" else (56320, 32, 1760)
    )
    inputs = ROOT / (role + "-analysis-inputs-v1")
    inputs.mkdir(exist_ok=False)
    output = ROOT / (role + "-analysis")
    receipt = {
        "schema": "hepta.complete-media-cv-operational-analysis.v1",
        "role": role,
        "status": "failed_with_retained_inputs",
        "source_sha256": SOURCE,
        "registry_sha256": REGISTRY,
        "qualification_sha256": QUALIFICATION,
        "assignment_sha256": args.assignment_sha256,
        "selection_sha256": args.selection_sha256,
        "new_scientific_requests": 0,
        "new_optimizer_updates": 0,
        "script_sha256": sha(Path(__file__)),
        "independent_tar_member_readback_performed_here": False,
    }
    started = time.perf_counter()
    phase = "pinned_source_and_assignment"
    try:
        if output.exists():
            raise ValueError("Existing analysis is never overwritten")
        assignment_path = ROOT / (
            "FROZEN_EVALUATION_ASSIGNMENT.json"
            if role == "SELECTION"
            else "FROZEN_TEST_EVALUATION_ASSIGNMENT.json"
        )
        assignment = pinned(assignment_path, args.assignment_sha256)
        if role == "SELECTION":
            if (
                args.assignment_sha256 != SELECTION_ASSIGNMENT
                or args.selection_sha256 is not None
                or assignment.get("selection_sha256") is not None
            ):
                raise ValueError(
                    "SELECTION must retain its original pre-outcome assignment"
                )
        elif (
            assignment.get("prior_selection_assignment_sha256") != SELECTION_ASSIGNMENT
            or assignment.get("selection_sha256") != args.selection_sha256
            or args.selection_sha256 is None
        ):
            raise ValueError(
                "TEST must bind the original assignment and complete fresh selection"
            )
        for key, value in {
            "source_sha256": SOURCE,
            "registry_sha256": REGISTRY,
            "qualification_sha256": QUALIFICATION,
            "protocol_sha256": PROTOCOL,
            "expected_models": 44,
            "SELECTION_requests": 34496,
            "TEST_requests": 56320,
            "total_evaluation_requests": 90816,
        }.items():
            if assignment.get(key) != value:
                raise ValueError("Wrong complete-role assignment: " + key)
        source_root = ROOT / "source"
        manifest = pinned(source_root / "SOURCE_MANIFEST.json", SOURCE)
        paths = {
            p.relative_to(source_root).as_posix()
            for p in source_root.rglob("*")
            if p.is_file()
        }
        if paths != set(manifest["files"]) | {"SOURCE_MANIFEST.json"}:
            raise ValueError("Scientific source inventory differs")
        for name, expected in manifest["files"].items():
            if sha(source_root / name) != expected:
                raise ValueError("Scientific source changed: " + name)
        registry_path = ROOT / "models44-v1/MODEL_REGISTRY.json"
        registry = pinned(registry_path, REGISTRY)
        qualification = pinned(
            ROOT / "qualification-cpu-v1/scientific_result/QUALIFIED.json",
            QUALIFICATION,
        )
        if (
            qualification["status"] != "qualified"
            or qualification["runtime"] != assignment["runtime"]
            or registry["runtime"] != assignment["runtime"]
        ):
            raise ValueError("Execution runtime or qualification differs")
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(source_root))
        import torch
        from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_media_cv_training_analysis_v5 import (
            validate_selection,
        )
        from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_media_cv_training_entry_v5 import (
            analyze,
        )
        from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_media_cv_training_plan_v5 import (
            evaluation_cases,
        )

        torch.set_num_threads(1)
        choices = None
        selection_path = None
        if role == "TEST":
            selection_path = ROOT / "SELECTION-analysis/SELECTION.json"
            selection = pinned(selection_path, args.selection_sha256)
            choices = validate_selection(
                selection, registry["models"], SOURCE, REGISTRY, qualification=False
            )
        cases = evaluation_cases(role, selection=choices)
        if (
            len(cases) != expected_count
            or identity(cases) != assignment[role + "_population_sha256"]
        ):
            raise ValueError("Whole case population changed")
        rows = assignment[role]
        if len(rows) != shard_count:
            raise ValueError("Missing assigned shard")
        descriptors, envelopes = [], []
        phase = "all_original_dispatch_envelopes"
        for index, row in enumerate(rows):
            folder = ROOT / role / f"shard-{index:02}"
            if (row["index"], row["start"], row["stop"], row["requests"]) != (
                index,
                index * width,
                (index + 1) * width,
                width,
            ):
                raise ValueError("Assigned ranges changed")
            if (
                row["science_output"] != str(folder / "scientific_result")
                or row.get("selection_sha256") != args.selection_sha256
                or row["case_population_sha256"]
                != identity(cases[row["start"] : row["stop"]])
            ):
                raise ValueError("Shard output, selection or exact case slice changed")
            canonical = {
                "role": role,
                "index": index,
                "start": row["start"],
                "stop": row["stop"],
                "requests": width,
                "source_sha256": SOURCE,
                "protocol_sha256": PROTOCOL,
                "registry_sha256": REGISTRY,
                "qualification_sha256": QUALIFICATION,
                "assignment_sha256": args.assignment_sha256,
                "selection_sha256": args.selection_sha256,
                "case_population_sha256": row["case_population_sha256"],
                "runtime": assignment["runtime"],
            }
            envelope_path = folder / "ENVELOPE.json"
            envelope = json.loads(envelope_path.read_bytes())
            retention_path = ROOT / role / f"shard-{index:02}.RETENTION.json"
            retention = json.loads(retention_path.read_bytes())
            archive_path = ROOT / role / f"shard-{index:02}.tar.gz"
            if (
                envelope.get("canonical") != canonical
                or envelope.get("canonical_sha256") != identity(canonical)
                or envelope.get("scientific_success") is not True
                or envelope.get("science_launched") is not True
                or envelope.get("returncode") != 0
                or envelope.get("failure") is not None
            ):
                raise ValueError("Dispatch envelope is incomplete or differently bound")
            if (
                retention.get("canonical_sha256") != identity(canonical)
                or retention.get("scientific_success") is not True
                or retention.get("retention_success") is not True
                or retention.get("source_sha256") != SOURCE
                or retention.get("qualification_sha256") != QUALIFICATION
                or retention.get("archive") != str(archive_path)
                or retention.get("archive_bytes") != archive_path.stat().st_size
            ):
                raise ValueError("Full retained shard was not sealed")
            scientific_path = folder / "scientific_result/RESULTS.json"
            result_pin = sha(scientific_path)
            result = pinned(scientific_path, result_pin)
            if (
                result_pin != envelope["scientific_result_sha256"]
                or result_pin != retention["scientific_result_sha256"]
                or result != envelope["scientific_result"]
            ):
                raise ValueError("Dispatch receipt no longer binds the actual result")
            descriptors.append(
                {
                    "root": str(folder / "scientific_result"),
                    "results_sha256": result_pin,
                }
            )
            envelopes.append(
                {
                    "index": index,
                    "envelope_sha256": sha(envelope_path),
                    "retention_sha256": sha(retention_path),
                    "archive_sha256": retention["archive_sha256"],
                    "archive_bytes": retention["archive_bytes"],
                    "scientific_result_sha256": result_pin,
                }
            )
        collection = {
            "schema": "hepta.complete-media-cv-training-evaluation-collection.v5",
            "source_sha256": SOURCE,
            "registry_sha256": REGISTRY,
            "role": role,
            "qualification": False,
            "selection_sha256": args.selection_sha256,
            "shards": descriptors,
        }
        collection_path = inputs / (role + "_COLLECTION.json")
        write(collection_path, collection)
        receipt["collection_sha256"] = sha(collection_path)
        receipt["envelopes"] = envelopes
        write(
            inputs / "PLAN.json",
            {
                **receipt,
                "expected_actual_rows": expected_count,
                "analysis_output": str(output),
                "scientific_analysis_module_unchanged": True,
            },
        )
        phase = "sealed_full_collection_and_analysis"
        with (
            (inputs / "STDOUT.log").open("x") as stdout,
            (inputs / "STDERR.log").open("x") as stderr,
        ):
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                report = analyze(
                    collection_path,
                    receipt["collection_sha256"],
                    registry_path,
                    REGISTRY,
                    source_root / "SOURCE_MANIFEST.json",
                    SOURCE,
                    output,
                    role=role,
                    selection_path=selection_path,
                    selection_sha256=args.selection_sha256,
                    qualification=False,
                )
        if (
            report["actual_rows"] != expected_count
            or report["complete_population"] is not True
            or report["observed_failure_rows_dropped"] != 0
            or report["model_or_controller_executed_during_analysis"] is not False
        ):
            raise ValueError("Sealed analyzer did not validate the complete population")
        receipt.update(
            status="complete_population_analyzed",
            actual_rows=report["actual_rows"],
            result_file=report["result_file"],
            result_sha256=report["result_sha256"],
            analysis_receipt_sha256=sha(output / "RESULTS.json"),
            collected_rows_sha256=report["rows_sha256"],
            failures_filtered=0,
        )
    except BaseException as error:
        receipt["failure"] = {
            "phase": phase,
            "exception": type(error).__name__,
            "message": str(error),
            "traceback": traceback.format_exc(),
        }
    receipt["wall_seconds"] = time.perf_counter() - started
    write(inputs / "EXECUTION.json", receipt)
    print(json.dumps(receipt, allow_nan=False), flush=True)
    return 0 if receipt["status"] == "complete_population_analyzed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
