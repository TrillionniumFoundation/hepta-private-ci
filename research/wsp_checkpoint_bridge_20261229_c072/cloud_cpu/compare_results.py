"""Compare preserved local public fixtures to collected Colab results."""
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CLOUD = HERE / "colab/evidence"
ABS_TOL = 1e-6
REL_TOL = 1e-4


def load(path):
    return json.loads(path.read_text())


def compare(left, right, path, result, numeric_tolerance):
    if isinstance(left, dict) and isinstance(right, dict):
        if set(left) != set(right):
            result["differences"].append({"path": path, "kind": "keys"})
            return
        for key in left:
            if key == "wall_seconds":
                continue
            compare(left[key], right[key], path + "/" + key, result, numeric_tolerance)
    elif isinstance(left, list) and isinstance(right, list):
        if len(left) != len(right):
            result["differences"].append({"path": path, "kind": "length"})
            return
        for index, (a, b) in enumerate(zip(left, right)):
            compare(a, b, path + "/" + str(index), result, numeric_tolerance)
    elif type(left) is float and type(right) is float:
        result["float_leaves"] += 1
        finite = math.isfinite(left) and math.isfinite(right)
        error = abs(left-right) if finite else None
        if finite and error > result["maximum_absolute_error"]:
            result["maximum_absolute_error"] = error
            result["maximum_error_path"] = path
        limit = ABS_TOL + REL_TOL * abs(left) if numeric_tolerance else 0.0
        if not finite or error > limit:
            result["differences"].append({"path": path, "local": left, "cloud": right, "limit": limit})
    else:
        result["exact_leaves"] += 1
        if type(left) is not type(right) or left != right:
            result["differences"].append({"path": path, "local": left, "cloud": right})


def main():
    pairs = [
        ("admission", "prospective_qualification.json", ("cases",), False),
        ("primitives", "wsp_literature/primitive_reproduction_results.json", ("linear_cases", "steering_cases"), True),
        ("looped", "loopedwsp_reproduction/results.json", ("cases",), False),
    ]
    results = []
    for name, rel, keys, tolerance in pairs:
        old_path, new_path = ROOT/rel, CLOUD/rel
        old, new = load(old_path), load(new_path)
        result = {"name": name, "local_sha256": hashlib.sha256(old_path.read_bytes()).hexdigest(),
                  "cloud_sha256": hashlib.sha256(new_path.read_bytes()).hexdigest(),
                  "cases_compared": sum(len(old[key]) for key in keys), "float_leaves": 0,
                  "exact_leaves": 0, "maximum_absolute_error": 0.0, "differences": []}
        for key in keys:
            compare(old[key], new[key], key, result, tolerance)
        result["matched"] = not result["differences"]
        results.append(result)
    build = load(HERE/"build_receipt.json")
    report = load(HERE/"colab/wsp_cloud_cpu_report.json")
    manifest_matches = build["files"] == load(CLOUD/"SOURCE_MANIFEST.json")
    output = {"schema": "hepta.wsp.cross-environment-fixture-comparison.v1",
              "source_archive_sha256": build["archive_sha256"], "manifest_matches_build": manifest_matches,
              "report_archive_matches_build": report["source_archive_sha256"] == build["archive_sha256"],
              "primitives_absolute_tolerance": ABS_TOL, "primitives_relative_tolerance": REL_TOL,
              "tolerance_declared_in_pre_execution_plan_receipt": True,
              "excluded_fields": ["case.wall_seconds", "top-level environment, timing and wrapper identity metadata"],
              "same_fixtures_not_new_independent_dataset": True, "market_or_checkpoint_data": False,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "comparisons": results, "all_compared_fields_match": manifest_matches and all(r["matched"] for r in results)}
    (HERE/"NUMERICAL_COMPARISON.public.json").write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
