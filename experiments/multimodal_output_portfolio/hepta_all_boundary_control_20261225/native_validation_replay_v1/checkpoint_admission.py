"""Admit old model bytes without decompressing their embedded full digits input."""
import importlib
import io
import json
from pathlib import Path
import zipfile
from replay_inputs import identity, pins
from replay_dependencies import HELPERS


def admitted_model(support, export, current, previous, panel, study):
    export_manifest = json.loads((export/"EXPORT_MANIFEST.json").read_bytes())
    expected = {
        current.resolve(): (2, export_manifest["current_original_zip_sha256"], export_manifest["current_public_receipt_sha256"]),
        previous.resolve(): (1, export_manifest["previous_original_zip_sha256"], export_manifest["previous_public_receipt_sha256"])}
    if len(expected) != 2:
        raise ValueError("Two distinct original segment archives required")
    admission_records = []

    def selected_original(directory, segment):
        directory = Path(directory).resolve()
        if directory not in expected or expected[directory][0] != segment:
            raise ValueError("Unexpected trained archive admission")
        _, archive_sha, receipt_sha = expected[directory]
        frozen = pins()["models"][panel]["training_segments"][str(segment)]
        receipt_raw = (directory/"PUBLIC_RUN_RECEIPT.json").read_bytes()
        receipt = json.loads(receipt_raw)
        if identity(receipt_raw)["sha256"] != receipt_sha or receipt_sha != frozen["public_receipt_sha256"]:
            raise ValueError("Original segment receipt changed")
        raw = (directory/receipt["archive_filename"]).read_bytes()
        if (identity(raw) != {"bytes": receipt["archive_bytes"], "sha256": archive_sha}
                or identity(raw) != frozen["outer_archive"]
                or receipt["archive_sha256"] != archive_sha
                or receipt["science_source_commit"] != support.SCIENCE_COMMIT
                or not receipt["execution"]["passed"] or not receipt["cloud_execution_stopped"]
                or receipt["confirmation_evaluated"]):
            raise ValueError("Original whole archive identity or execution scope differs")
        # Whole outer ZIP bytes are hashed opaquely. Only these three members
        # are decompressed; embedded dataset members are not opened or parsed.
        opened = []
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            def member(name):
                opened.append(name)
                return archive.read(name)
            manifest_raw = member("MANIFEST.json")
            if identity(manifest_raw) != frozen["manifest"]:
                raise ValueError("Frozen original archive manifest identity differs")
            manifest = json.loads(manifest_raw)
            records = {r["path"]: {k: r[k] for k in ("bytes", "sha256")} for r in manifest["files"]}
            names = archive.namelist()
            if (len(records) != len(manifest["files"]) or len(names) != len(set(names))
                    or set(names) != set(records) | {"MANIFEST.json"}):
                raise ValueError("Original complete archive extent differs")
            summary_raw = member("results/training/run_summary.json")
            checkpoint = member("results/training/checkpoint.npz")
            if (identity(summary_raw) != records["results/training/run_summary.json"]
                    or identity(checkpoint) != records["results/training/checkpoint.npz"]):
                raise ValueError("Selected checkpoint or summary differs from original manifest")
        summary = json.loads(summary_raw)
        checkpoint_sha = identity(checkpoint)["sha256"]
        if (identity(summary_raw)["sha256"] != receipt["run_summary_sha256"]
                or checkpoint_sha != receipt["checkpoint_sha256"]
                or summary["checkpoint_sha256"] != checkpoint_sha
                or summary["segment"] != segment or summary["stop_step"] != 120*segment
                or summary["start_step"] != 120*(segment-1) or summary["status"] != "completed"
                or summary["validation_forward_examples"] != 0
                or summary["confirmation_forward_examples"] != 0 or summary["confirmation_metrics_computed"]):
            raise ValueError("Original training-only summary or checkpoint differs")
        path = directory/"extracted/results/training/checkpoint.npz"
        if path.read_bytes() != checkpoint:
            raise ValueError("Extracted model is not the selected original checkpoint")
        admission_records.append({"segment": segment, "outer_archive": identity(raw),
            "public_receipt": identity(receipt_raw), "archive_manifest": identity(manifest_raw),
            "opened_members": opened, "checkpoint": identity(checkpoint), "summary": identity(summary_raw),
            "dataset_member_decompressed": False, "all_member_hashes_recomputed": False})
        return path, receipt, summary, receipt_sha

    exporter = importlib.import_module("export_all_boundary_control")
    if identity(Path(exporter.__file__).read_bytes())["sha256"] != HELPERS["export_all_boundary_control.py"]:
        raise ValueError("Unexpected original checkpoint admission module")
    original = exporter.admitted_original
    exporter.admitted_original = selected_original
    try:
        result = support.admitted_model(export, current, previous, panel, study)
    finally:
        exporter.admitted_original = original
    if [r["segment"] for r in admission_records] != [2, 1]:
        raise ValueError("Expected exactly the final and predecessor checkpoint admissions")
    return result, admission_records
