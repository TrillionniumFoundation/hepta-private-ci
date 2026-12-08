"""Bind the preassigned TEST cells to the actual complete fresh SELECTION.

This only declares exact cases and commands. It creates no execution claim and
does not launch a model, a request, a child process, or an optimizer update.
"""

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import sys


ROOT = Path(
    "/home/qian-qi/HeptaRuntimeTasks/ndu-output-portfolio-456586c72ec9/sampled-media-cv-training-v1"
)
PYTHON = "/home/qian-qi/HeptaRuntimeTasks/ndu-portfolio-closure-20261207-65a7539481f0/observer-native-v3-venv/bin/python"
SOURCE = "d78d883473beba7f40c20aaf62cef3aadf545094df0f68c4d4344a3a9cac4f09"
REGISTRY = "1e7e4a0dfaf341d1af66158d55c75f27d997b98ef2985e5b2a64dd4d45edffc8"
QUALIFICATION = "32ddcbfdeb6d391d27eb2c7d383b86740eb08dbc3d254e02dce61bb9f089543f"
SELECTION_ASSIGNMENT = (
    "fbf5ae066486f84da14c8cf0c3ee0e6b83dc8f776c030b30e7443329a941d059"
)
MODULE = "experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_media_cv_training_entry_v5"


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection-sha256", required=True)
    args = parser.parse_args()
    original = pinned(ROOT / "FROZEN_EVALUATION_ASSIGNMENT.json", SELECTION_ASSIGNMENT)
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
    selection_path = ROOT / "SELECTION-analysis/SELECTION.json"
    selection = pinned(selection_path, args.selection_sha256)
    analysis_path = ROOT / "SELECTION-analysis/RESULTS.json"
    analysis = json.loads(analysis_path.read_bytes())
    if (
        analysis.get("complete_population") is not True
        or analysis.get("actual_rows") != 34496
        or analysis.get("qualification") is not False
        or analysis.get("role") != "SELECTION"
        or analysis.get("result_sha256") != args.selection_sha256
        or analysis.get("observed_failure_rows_dropped") != 0
        or analysis.get("registry_sha256") != REGISTRY
        or analysis.get("source", {}).get("manifest_sha256") != SOURCE
    ):
        raise ValueError("Actual complete SELECTION collector receipt is required")
    if sha(ROOT / "SELECTION-analysis/COLLECTED_ROWS.json") != analysis["rows_sha256"]:
        raise ValueError("Complete selected rows differ from the collector")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(source_root))
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_media_cv_training_analysis_v5 import (
        validate_selection,
    )
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_media_cv_training_plan_v5 import (
        evaluation_cases,
    )

    choices = validate_selection(
        selection, registry["models"], SOURCE, REGISTRY, qualification=False
    )
    cases = evaluation_cases("TEST", selection=choices, qualification=False)
    if len(cases) != 56320 or len(original["TEST"]) != 32:
        raise ValueError("Full TEST population is required")
    assignment = copy.deepcopy(original)
    for index, row in enumerate(assignment["TEST"]):
        if (row["index"], row["start"], row["stop"], row["requests"]) != (
            index,
            index * 1760,
            (index + 1) * 1760,
            1760,
        ):
            raise ValueError("Original TEST partition changed")
        assigned = cases[row["start"] : row["stop"]]
        domain = [
            {
                key: case[key]
                for key in ("model_id", "source_id", "draw", "budget", "policy")
            }
            for case in assigned
        ]
        if (
            identity(sorted(domain, key=identity))
            != row["unordered_cell_domain_sha256"]
        ):
            raise ValueError("The selection altered predeclared TEST cells")
        if (
            {case["source_id"] for case in assigned} != {row["source_id"]}
            or sorted({case["draw"] for case in assigned}) != row["draw_ids"]
            or sorted({case["budget"] for case in assigned}) != row["budget_ids"]
        ):
            raise ValueError("TEST source, draw or budget assignment changed")
        row.update(
            case_population_sha256=identity(assigned),
            disabled_until_selection_frozen=False,
            selection_sha256=args.selection_sha256,
            cwd=str(source_root),
            argv=[
                PYTHON,
                "-B",
                "-m",
                MODULE,
                "evaluate",
                "--source-manifest",
                str(source_root / "SOURCE_MANIFEST.json"),
                "--source-sha256",
                SOURCE,
                "--registry",
                str(registry_path),
                "--registry-sha256",
                REGISTRY,
                "--qualification",
                str(ROOT / "qualification-cpu-v1/scientific_result/QUALIFIED.json"),
                "--qualification-sha256",
                QUALIFICATION,
                "--role",
                "TEST",
                "--start",
                str(row["start"]),
                "--stop",
                str(row["stop"]),
                "--output",
                row["science_output"],
                "--selection",
                str(selection_path),
                "--selection-sha256",
                args.selection_sha256,
            ],
        )
    assignment.update(
        prior_selection_assignment_sha256=SELECTION_ASSIGNMENT,
        selection_sha256=args.selection_sha256,
        selection_complete_analysis_sha256=sha(analysis_path),
        TEST_population_sha256=identity(cases),
        TEST_declaration_script_sha256=sha(Path(__file__)),
        TEST_frozen_from_actual_complete_selection=True,
        scientific_requests_launched_by_this_declaration=0,
    )
    if assignment["SELECTION"] != original["SELECTION"]:
        raise ValueError("Prior SELECTION dispatch identities must not change")
    output = ROOT / "FROZEN_TEST_EVALUATION_ASSIGNMENT.json"
    with output.open("x") as stream:
        json.dump(assignment, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    print(
        json.dumps(
            {
                "assignment": str(output),
                "sha256": sha(output),
                "selection_sha256": args.selection_sha256,
                "requests": len(cases),
                "shards": 32,
                "claim_created": False,
                "scientific_requests": 0,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
