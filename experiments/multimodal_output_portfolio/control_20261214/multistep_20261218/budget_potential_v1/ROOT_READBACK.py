"""Full readback of existing finite-reference originals; no scientific re-execution."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
import gzip
import hashlib
import json
from pathlib import Path


def identity(raw):
    return {"bytes": len(raw), "git_blob": hashlib.sha1(("blob " + str(len(raw)) + "\0").encode() + raw).hexdigest(),
            "sha256": hashlib.sha256(raw).hexdigest()}


parser = argparse.ArgumentParser()
parser.add_argument("--evidence-root", type=Path, required=True)
parser.add_argument("--report", type=Path, required=True)
args = parser.parse_args()
base = args.evidence_root
raw_manifest = (base / "results_v1/PUBLICATION_MANIFEST.json").read_bytes()
assert identity(raw_manifest)["git_blob"] == "a8901ea704f238f4f29420341dc2cedca4825f28"
manifest = json.loads(raw_manifest)
files = {}
for item in manifest["artifacts"]:
    got = identity((base / item["path"]).read_bytes())
    assert got == {k: item[k] for k in got}, item["path"]
    files[item["path"]] = got
assert len(files) == 16
receipt = manifest["complete_case_archive"]
packed = b"".join((base / x["path"]).read_bytes() for x in receipt["parts_in_order"])
assert identity(packed) == {"bytes": receipt["full_gzip_bytes"], "sha256": receipt["full_gzip_sha256"],
                           "git_blob": receipt["full_gzip_git_blob_identity_only"]}
raw = gzip.decompress(packed)
assert identity(raw) == {"bytes": receipt["original_bytes"], "sha256": receipt["original_sha256"],
                        "git_blob": receipt["original_git_blob_identity_only"]}
assert raw == (base / "results_v1/CASES.jsonl").read_bytes()
rows = [json.loads(line) for line in raw.splitlines()]
result = json.loads((base / "results_v1/RESULT.json").read_bytes())
end = json.loads((base / "execution_v1/END.json").read_bytes())
assert len(rows) == 2892 and len({(x["kind"], x["id"]) for x in rows}) == 2892
assert dict(Counter(x["kind"] for x in rows)) == result["kinds"]
assert all(x["passed"] and not x["failed_checks"] for x in rows)
numerical, boolean, paths = 0, 0, 0
maxima = {}
for row in rows:
    numerical += len(row["comparisons"])
    boolean += len(row["predicates"])
    assert all(value is True for value in row["predicates"].values())
    for key, value in row["comparisons"].items():
        assert value["passed"] and Decimal(value["absolute_error"]) <= Decimal("2e-12")
        maxima[key] = max(maxima.get(key, Decimal(0)), Decimal(value["absolute_error"]))
    paths += len(row["observed"].get("paths", []))
assert (numerical, boolean, paths) == (16090, 5535, 8160)
assert {key: float(value) for key, value in maxima.items()} == result["maximum_absolute_errors"]
assert result["source_before"] == result["source_after"] and result["complete"] and not result["failures"]
assert end["complete"] and end["child_exit_code"] == 0 and end["source_unchanged"] and not end["timed_out"]
assert end["result_sha256"] == files["results_v1/RESULT.json"]["sha256"]
optimal = [x["observed"] for x in rows if x["kind"] == "optimal_policy"]
assert all(x["reference_policy"] == x["original_choice"] == x["shifted_choice"] for x in optimal)
assert all(Decimal(x["original_true_ce_regret"]) == Decimal(x["shifted_true_ce_regret"]) == 0 for x in optimal)
weights = [x["observed"] for x in rows if x["kind"] == "nonexpansion"]
report = {"schema": "root-budget-potential-full-readback-v1", "complete": True,
          "created_utc": datetime.now(timezone.utc).isoformat(), "files": files,
          "full_gzip": identity(packed), "full_original_cases": identity(raw),
          "records": len(rows), "numerical_comparisons": numerical, "boolean_predicates": boolean,
          "full_paths": paths, "kinds": result["kinds"], "maximum_absolute_errors": result["maximum_absolute_errors"],
          "root_choice_counts": dict(Counter(x["reference_policy"][0] for x in optimal)),
          "profiles_original_weight_above_one": sum(x["max_original_weight"] > 1 for x in weights),
          "maximum_original_weight": max(x["max_original_weight"] for x in weights),
          "maximum_shifted_weight": max(x["max_shifted_weight"] for x in weights),
          "new_scientific_runs": 0, "new_model_calls": 0, "new_fit_calls": 0,
          "scope": "Whole archive byte identities and all recorded condition and policy receipts; no repeat of the finite reference solver."}
with args.report.open("x") as stream:
    json.dump(report, stream, indent=2)
    stream.write("\n")
print(json.dumps({k: v for k, v in report.items() if k not in ("files", "maximum_absolute_errors")}))
