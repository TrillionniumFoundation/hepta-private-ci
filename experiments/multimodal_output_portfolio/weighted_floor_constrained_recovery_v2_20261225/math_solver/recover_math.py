"""Recover complete artifacts with original mathematics and a new explicit input identity."""
import argparse
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
EXPORT = HERE.parent / "exports/recovery_v2/MODEL_EXPORT.json"
DRIVER = HERE.parent.parent / "weighted_hcsn_integration_20261225/upstream/weighted_implicit_feedback_20261225/weighted_implicit_feedback.py"
OLD = {"ALL_ROOT_CANDIDATES.csv.gz": "52d4411a0a3c06773a84ede5ea2039127f661ed43d35519aba75dc16f82180c3",
       "SELECTED_POLICY.json": "f155367d623c907d24de7d3aab97ada81df1aac5523626a31f826bd535bf5be5"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def identity():
    manifest = json.loads((HERE / "RECOVERY_SOURCE_MANIFEST.json").read_bytes())
    for group in ("execution_files", "reference_files"):
        for name, row in manifest[group].items():
            if digest(HERE / name) != row["sha256"]:
                raise RuntimeError("mathematical recovery identity changed: " + name)
    return digest(HERE / "RECOVERY_SOURCE_MANIFEST.json")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    options = parser.parse_args()
    if options.output.exists():
        raise ValueError("a fresh recovery output directory is required")
    started = time.monotonic()
    result = {"passed": False, "execution_identity": "floor_math_artifact_recovery_v2_418b8fb2f8fc",
        "original_three_mathematics_sources_restored_byte_exactly": True,
        "original_protocol_and_theory_bytes_claimed_restored": False,
        "original_raw_results_survived": False, "new_export_is_original_lost_byte_stream": False,
        "original_first_qualification_sha256_receipt": "512c7fe307e05563ad518008081a43c4b3d9cbad94d48908389d916928a50ae4"}
    try:
        result["source_before"] = identity()
        spec = importlib.util.spec_from_file_location("original_recovery_weighted_driver", DRIVER)
        driver = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = driver
        spec.loader.exec_module(driver)
        sys.path.insert(0, str(HERE))
        qualifier = importlib.import_module("qualify_math")
        if Path(qualifier.__file__).resolve() != HERE / "qualify_math.py":
            raise RuntimeError("a different qualifier was imported")
        report = qualifier.run(json.loads(EXPORT.read_bytes()), driver, options.output)
        comparisons = {name: {"old_sha256_receipt": old, "recovery_sha256": digest(options.output / name),
            "byte_identical_to_original_receipt": digest(options.output / name) == old}
            for name, old in OLD.items() if (options.output / name).exists()}
        winner = report.get("complete_enumeration_winner", {})
        result.update(passed=report["passed"], input_export_sha256=digest(EXPORT),
            mathematical_qualification_sha256=digest(options.output / "MATH_QUALIFICATION.json"),
            complete_candidate_count=report.get("total_candidates_retained"),
            original_result_byte_comparisons=comparisons, selected_candidate_id=winner.get("candidate_id"),
            selected_rank=winner.get("rank"), source_after=identity())
    except Exception as error:
        result.update(exception=type(error).__name__, reason=str(error), traceback=traceback.format_exc())
    result["recovery_wall_seconds"] = time.monotonic()-started
    options.output.mkdir(parents=True, exist_ok=True)
    (options.output / "RECOVERY_RECEIPT.json").write_text(json.dumps(result, indent=2)+"\n")
    manifest = {p.name: {"bytes": p.stat().st_size, "sha256": digest(p)}
                for p in sorted(options.output.iterdir()) if p.is_file()}
    (options.output / "MATH_RESULT_MANIFEST.json").write_text(json.dumps(manifest, indent=2)+"\n")
    print(json.dumps(result, indent=2), flush=True)
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
