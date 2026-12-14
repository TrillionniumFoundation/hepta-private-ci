"""Retrospective utility sensitivity of retained EVOLVE-1 observations.

This is exact arithmetic on published observations, not another experiment or
a replacement for the registered primary comparison and qualification gates.
"""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path


def exact(value):
    return {"fraction": str(value), "decimal": float(value)}


def contrast(gains, losses):
    gain = sum(gains, Fraction()) / len(gains)
    loss = sum(losses, Fraction()) / len(losses)
    return {
        "gain_difference": exact(gain),
        "retention_loss_difference": exact(loss),
        "utility_definition": "gain - lambda * retention_loss",
        "utility_difference": "gain_difference - lambda * retention_loss_difference",
        "zero_crossing_lambda": exact(gain / loss) if loss else None,
        "utility_increases_with_lambda": loss < 0,
        "lambda_two_difference": exact(gain - 2 * loss),
        "improvement_in_both_objectives": gain > 0 and loss < 0,
    }


def analyze(source):
    document = json.loads(source)
    if document.get("schema") != "hepta.historical-evolve1-audit-summary.v1":
        raise ValueError("expected the retained historical EVOLVE summary")
    groups = {"S0": ([], []), "S1": ([], [])}
    lineages = []
    for block in document["blocks"]:
        if len(block["gain"]) != 4 or len(block["retention_loss"]) != 4:
            raise ValueError("four frozen arms required")
        row = {"lineage": block["lineage"]}
        for stage, index in (("S0", 0), ("S1", 2)):
            gain = Fraction(str(block["gain"][index + 1])) - Fraction(str(block["gain"][index]))
            loss = (Fraction(str(block["retention_loss"][index + 1]))
                    - Fraction(str(block["retention_loss"][index])))
            groups[stage][0].append(gain)
            groups[stage][1].append(loss)
            row[stage] = contrast([gain], [loss])
        lineages.append(row)
    if not lineages:
        raise ValueError("at least one retained block required")
    if len({r["lineage"] for r in lineages}) != len(lineages):
        raise ValueError("duplicate declared lineage")
    aggregates = {name: contrast(*values) for name, values in groups.items()}
    aggregates["equal_target_mean"] = contrast(
        groups["S0"][0] + groups["S1"][0], groups["S0"][1] + groups["S1"][1])
    return {
        "schema": "hepta.evolve1-retrospective-utility-sensitivity.v1",
        "source_summary_sha256": hashlib.sha256(source).hexdigest(),
        "underlying_source": document["source"],
        "declared_lineages": len(lineages),
        "stages_are_not_independent_sample_units": True,
        "lineages": lineages, "aggregates": aggregates,
        "interpretation": "Less adaptation gain and less forgetting are a tradeoff, not Pareto dominance.",
        "lambda_two_origin": "Historical improver discovery penalized positive old-task loss by two; this retrospective scalarization is not the registered final primary endpoint.",
        "registered_final_effect_gate": {"minimum_gain": 0.05, "maximum_retention_loss": 0.15},
        "registered_primary_contrast": "I1 minus I0 at S0; report S1 and interaction separately",
        "full_cost_known": False, "confidence_intervals_computed": False,
        "fresh_confirmation": False, "qualification_status_changed": False,
        "general_rsi_demonstrated": False, "production_adoption": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    result = analyze(arguments.source.read_bytes())
    with arguments.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps(result["aggregates"], sort_keys=True))
