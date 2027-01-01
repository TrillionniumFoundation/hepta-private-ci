"""Verify public base170 statistics against retained JSON; never read a model."""
import argparse
import csv
import hashlib
import json
from pathlib import Path


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    study = args.study_root
    raw = (study / "results/RESULT.json").read_bytes()
    result = json.loads(raw)
    public_raw = (study / "PUBLIC_RESULT.json").read_bytes()
    public = json.loads(public_raw)
    terminal = json.loads((study / "TERMINAL.json").read_bytes())
    tensors = {row["name"]: row for row in result["tensors"]}
    for key in ("GPU_calls", "gradient_calls", "header", "model_calls", "new_model_copy_bytes",
                "numeric_health", "parameter_writes", "protocol", "quality_improvement_claim",
                "semantic_defect_diagnosis", "source", "stable_descriptor_and_path", "status",
                "totals", "whole_input"):
        assert public[key] == result[key], key
    assert set(result["environment"]) - set(public["actual_environment"]) == {"executable"}
    assert public["actual_environment"] == {k: v for k, v in result["environment"].items() if k != "executable"}
    assert public["result"] == pin(raw) and public["terminal"] == terminal
    assert public["temperature"] == tensors["temperature"]
    assert public["F16_subnormal_nonzero"] == sum(t.get("subnormal_nonzero", 0) for t in tensors.values()) == 339106
    half = [t for t in tensors.values() if t["dtype"] == "F16"]
    assert public["F16_min"] == min(t["statistics"]["min"]["display_float"] for t in half)
    assert public["F16_max"] == max(t["statistics"]["max"]["display_float"] for t in half)
    for item in public["selected_tensor_statistics"]:
        for key, value in item.items():
            assert tensors[item["name"]][key] == value, (item["name"], key)
    csv_raw = (study / "TENSOR_STATISTICS.csv").read_bytes()
    with (study / "TENSOR_STATISTICS.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == len(tensors) == 170 and len({row["name"] for row in rows}) == 170
    for row in rows:
        tensor = tensors[row["name"]]
        assert row["shape"] == "x".join(map(str, tensor["shape"]))
        for key in ("dtype", "elements", "finite", "NaN", "positive_infinity", "negative_infinity",
                    "zero", "positive_zero", "negative_zero", "sha256"):
            assert row[key] == str(tensor[key]), (tensor["name"], key)
        assert row["subnormal_nonzero"] == str(tensor.get("subnormal_nonzero", 0))
        for key in ("min", "max"):
            assert float(row[key]) == tensor["statistics"][key]["display_float"]
        for key in ("mean", "mean_square"):
            for term in ("numerator", "denominator"):
                assert row[key + "_" + term] == tensor["statistics"][key][term]
        for key in ("RMS", "standard_deviation", "maximum_absolute_over_RMS"):
            assert float(row[key]) == tensor["statistics"][key]
    privacy = {}
    for name in ("SOURCE.py", "PROTOCOL.json", "FREEZE.json", "PUBLIC_RESULT.json", "RESULTS.zh.md",
                 "TENSOR_STATISTICS.csv", "H_REMOTE_REQUEST.json"):
        data = (study / name).read_bytes()
        lines = [i + 1 for i, line in enumerate(data.decode().splitlines())
                 if any(prefix in line for prefix in ("/workspace/", "/home/", "/tmp/"))]
        privacy[name] = {"identity": pin(data), "host_path_lines": lines}
    review = {
        "schema": "hepta.base170.independent-public-derivation-review.v1",
        "status": "saved_numeric_derivation_verified", "audit_source": pin(Path(__file__).read_bytes()),
        "raw_result": pin(raw), "public_result": pin(public_raw), "csv": pin(csv_raw),
        "csv_tensor_rows_checked": 170, "selected_tensor_statistics_checked": 3,
        "temperature_bytes_match_saved_result": True,
        "totals_min_max_subnormal_and_environment_match_saved_result": True,
        "public_environment_omitted_fields": ["executable"],
        "reviewer_first_attempt": "A whole-environment equality assertion rejected the deliberate private executable-path omission. The corrected review verifies every public field and exactly that omitted key. Original evidence was not changed.",
        "checkpoint_reads_by_reviewer": 0, "model_calls_by_reviewer": 0,
        "privacy_scan": privacy,
        "scope": "Exact saved-result derivation review. Report training-code mapping claims are separate source evidence; no new checkpoint scan or forward.",
    }
    with args.output.open("x") as stream:
        json.dump(review, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"status": review["status"], "rows": 170,
                      "host_path_files": {k: v["host_path_lines"] for k, v in privacy.items() if v["host_path_lines"]},
                      "review": pin(args.output.read_bytes())}))


if __name__ == "__main__":
    main()
