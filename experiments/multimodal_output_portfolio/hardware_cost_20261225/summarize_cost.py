"""Describe the complete fixed timing records; no inference or codec execution."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics


def distribution(values):
    values = sorted(values)
    if not values:
        raise ValueError("A declared measurement group is empty")
    # Fixed nearest-rank quantiles; no trimming, outlier deletion or best-of runs.
    return {"count": len(values), "mean_ns": statistics.fmean(values), "median_ns": statistics.median(values),
            "minimum_ns": values[0], "maximum_ns": values[-1],
            **{f"p{q}_ns": values[math.ceil(q*len(values)/100)-1] for q in (90, 95, 99)}}


def summarize(root):
    seal = json.loads((root / "MEASUREMENT_SEAL.json").read_bytes())
    if not seal["complete"] or seal["phase"] != "measure":
        raise ValueError("Complete fixed protocol required; partial prefixes are not complete studies")
    for name, digest in seal["files"].items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
            raise ValueError("A retained measurement identity differs")
    groups, totals = {}, {"all_rows": 0, "warmup_rows": 0, "measured_rows": 0}
    physical = {"native": {}, "python": {}}
    for name in seal["files"]:
        if not name.endswith("rows.jsonl"):
            continue
        directory = name.split("/")[0]
        seen = set()
        with (root / name).open() as stream:
            for line in stream:
                row = json.loads(line)
                index = row["case_id"] if directory == "native" else row["row"]
                key = (row["sweep"], index)
                if key in seen or not 0 <= row["sweep"] < 22 or row["warmup"] != (row["sweep"] < 2):
                    raise ValueError("Duplicate or invalid sweep row")
                seen.add(key)
                totals["all_rows"] += 1
                totals["warmup_rows" if row["warmup"] else "measured_rows"] += 1
                family = "native" if directory == "native" else "python"
                for field, value in row["counts"].items():
                    physical[family][field] = physical[family].get(field, 0) + value
                label = f"native_model{row['model']}_mode{row['mode']}" if directory == "native" else directory
                group = groups.setdefault(label, {"warmup": {}, "measured": {}})
                values = group["warmup" if row["warmup"] else "measured"]
                metrics = ("call_ns", "drop_ns", "call_and_drop_ns", "verification_ns", "iteration_ns") if family == "native" else (
                    "model_ns", "encode_ns", "decode_ns", "token_format_ns", "drop_ns", "component_sum_ns",
                    "pipeline_including_codec_verification_ns", "verification_ns", "iteration_ns")
                for metric in metrics:
                    values.setdefault(metric, []).append(row[metric])
        expected_cases = 2560 if directory == "native" else 256
        if seen != {(sweep, row) for sweep in range(22) for row in range(expected_cases)}:
            raise ValueError("A complete fixed panel is missing")
    if totals != {"all_rows": 123904, "warmup_rows": 11264, "measured_rows": 112640}:
        raise ValueError("Union cardinality differs")
    for group in groups.values():
        for phase in group:
            group[phase] = {name: distribution(values) for name, values in group[phase].items()}
    return {"schema": "hepta.cost.descriptive-summary.v2", "complete": True, "totals": totals,
            "physical_counts_including_warmups": physical, "groups": groups,
            "measured_components": ["native complete public API and result destruction",
                                    "Python complete batch-one model call", "PNG encode", "PNG decode", "token format"],
            "not_separately_measured": ["native encoder", "native full400 initialization", "native carry16",
                                        "native actor", "native paired head"],
            "interpretation": {"cross_language_architecture_speedup_claim": False,
                               "population_latency_guarantee": False, "hidden_target_or_quality_evaluation": False,
                               "same_parameter_count_or_training_flops_claim": False,
                               "unit_price_changed": False, "HIA_model_acceleration_claim": False},
            "measurement_seal_sha256": hashlib.sha256((root / "MEASUREMENT_SEAL.json").read_bytes()).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--measurement", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = summarize(args.measurement)
    with args.output.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
