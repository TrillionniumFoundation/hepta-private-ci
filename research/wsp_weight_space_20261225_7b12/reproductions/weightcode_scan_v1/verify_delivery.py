"""Verify a saved delivery without importing model code or running a model.

Usage: python verify_delivery.py /path/to/WeightCode_SCAN_Result_20261225_7b12.zip
The nested source bundle is also checked against the pre-execution freeze.
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path


def verify(path: Path) -> dict:
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("duplicate archive names")
        manifest = json.loads(archive.read("DELIVERY_MANIFEST.json"))
        expected = {e["path"] for e in manifest["files"]}
        if set(names) != expected | {"DELIVERY_MANIFEST.json"}:
            raise ValueError("archive membership mismatch")
        for entry in manifest["files"]:
            data = archive.read(entry["path"])
            if len(data) != entry["size"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
                raise ValueError("delivery hash mismatch: " + entry["path"])
        source_data = archive.read("source/WeightCode_SCAN_Source_20261225_7b12.zip")
        freeze = json.loads(archive.read("analysis/SOURCE_FREEZE.json"))
        with zipfile.ZipFile(io.BytesIO(source_data)) as sources:
            source_names = sources.namelist()
            if len(source_names) != len(set(source_names)):
                raise ValueError("duplicate source archive names")
            for entry in freeze["files"]:
                data = sources.read(entry["relative_path"])
                if len(data) != entry["size"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
                    raise ValueError("frozen source mismatch: " + entry["relative_path"])
        run = json.loads(archive.read("execution/RUN_RESULT.json"))
        result = json.loads(archive.read("execution/RESULT.json"))
        if run["returncode"] != 0 or run["timed_out"] or not result["completed"]:
            raise ValueError("saved execution did not complete")
        if result["replay"]["child_sha256"] != "6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0":
            raise ValueError("saved author model identity mismatch")
        return {
            "delivery_files_verified": len(expected),
            "frozen_sources_verified": len(freeze["files"]),
            "saved_run_completed": True,
            "model_forward_calls_in_this_verification": 0,
            "gradient_updates_in_this_verification": 0,
            "scope": "byte integrity and saved completion metadata; does not repeat inference",
        }


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1])), indent=2))
