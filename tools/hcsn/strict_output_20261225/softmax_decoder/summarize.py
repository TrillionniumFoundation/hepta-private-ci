"""Summarize every fixed decoder head; no model selection or calibration."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path


def quality(rows, method, panel):
    entries = [row["before"][panel] if method == "before" else
               row["heads"][method]["panels"][panel] for row in rows]
    count = sum(item["n"] for item in entries)
    return dict(exposures=count, hits=sum(item["hits"] for item in entries),
                mean_nll=sum(item["n"] * item["mean_nll"] for item in entries) / count,
                mean_brier=sum(item["n"] * item["mean_brier"] for item in entries) / count,
                maximum_mass_error=max(item["mass_error"] for item in entries),
                minimum_probability=min(item["minimum"] for item in entries),
                probability_argmax_mismatches=sum(item["probability_argmax_mismatch"]
                                                  for item in entries))


def comparisons(rows, panel):
    output = {}
    for metric in ("hits", "mean_nll", "mean_brier"):
        delta = [row["heads"]["strict_output"]["panels"][panel][metric] -
                 row["heads"]["target_only"]["panels"][panel][metric] for row in rows]
        sign = 1 if metric == "hits" else -1
        output[metric] = dict(strict_better=sum(sign * value > 0 for value in delta),
                              same=sum(value == 0 for value in delta),
                              strict_worse=sum(sign * value < 0 for value in delta),
                              minimum_delta=min(delta), maximum_delta=max(delta))
    return output


def summarize(result):
    rows = result["records"]
    if len(rows) != 324 or len({(row["group"], row["protected"], row["level"])
                               for row in rows}) != 324:
        raise ValueError("the full preregistered set of 324 unique pairs is required")
    heads = [head for row in rows for head in row["heads"].values()]
    protected = [head for row in rows if row["protected"] for head in row["heads"].values()]
    panels = []
    for protect in (False, True):
        for level in dict.fromkeys(row["level"] for row in rows):
            selected = [row for row in rows if row["protected"] == protect and row["level"] == level]
            if len(selected) != 27:
                raise ValueError("each fixed condition must contain all 27 groups")
            panels.append(dict(protected=protect, level=level,
                               methods={method: {panel: quality(selected, method, panel)
                                                 for panel in ("query", "older")}
                                        for method in ("before", "target_only", "strict_output")}))
    return dict(schema="hcsn.softmax.summary.v1", head_pairs=len(rows), heads=len(heads),
                failed_reconstructions=sum(head["status"] != "passed" for head in heads),
                all_primary_hits_match=all(all(head["matches_primary"].values()) for head in heads),
                maximum_support_mass_error=max(head["support_probability"]["mass_error"] for head in heads),
                support_probability_argmax_mismatches=sum(head["support_probability"]["probability_argmax_mismatch"]
                                                         for head in heads),
                minimum_support_probability=min(head["support_probability"]["minimum"] for head in heads),
                protected_maximum_logit_drift=max(head["anchor_logit_drift"] for head in protected),
                protected_maximum_probability_drift=max(head["anchor_probability_drift"] for head in protected),
                protected_maximum_floating_excess_over_real_bound=max(head["floating_excess_over_real_bound"]
                                                                      for head in protected),
                maximum_raw_support_interval_violation=max(head["raw_support_interval_violation"] for head in heads),
                maximum_decoded_support_interval_violation=max(head["decoded_support_interval_violation"] for head in heads),
                decoded_support_interval_violations_over_1e_10=sum(head["decoded_support_interval_violation"] > 1e-10
                                                                   for head in heads),
                all={method: {panel: quality(rows, method, panel) for panel in ("query", "older")}
                     for method in ("before", "target_only", "strict_output")},
                paired={panel: comparisons(rows, panel) for panel in ("query", "older")},
                panels=panels, cost_coverage=result["cost_coverage"], continuation_cost=result["cost"],
                continuation_wall_seconds=result["wall_seconds"], temperature=result["temperature"],
                scope=result["scope"], duplicate_exposures=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--result", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    source = Path(args.result)
    raw = source.read_bytes()
    if source.suffix == ".gz":
        raw = gzip.decompress(raw)
    result = summarize(json.loads(raw))
    result["result_sha256"] = hashlib.sha256(raw).hexdigest()
    Path(args.output).write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: value for key, value in result.items()
                      if key not in ("panels", "scope")}, indent=2))


if __name__ == "__main__":
    main()
