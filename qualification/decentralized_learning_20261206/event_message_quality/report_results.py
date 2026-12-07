"""Read-only post-evaluation reporting of the already declared gates.

No model selection, data generation, fitting or network forward occurs here.
"""
import argparse
import hashlib
import json
import statistics
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evaluation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw = args.evaluation.read_bytes()
    evaluation = json.loads(raw)
    rows = evaluation["rows"]
    assert evaluation["complete"] and len(rows) == 144
    assert evaluation["fresh_used_for_selection"] is False
    assert evaluation["counts"] == {
        "forward32": 144, "episode_forwards": 147456, "head_fits": 0
    }
    summary = []
    for family in ("frozen", "program16_11"):
        for precision in ("fp32", "q24_message"):
            group = {
                "family": family, "precision": precision,
                "limited_gate": True, "dense_gate": True,
                "absolute_gate": True, "distributions": [],
            }
            for distribution in ("wide", "late"):
                selected = [r for r in rows if r["family"] == family
                            and r["precision"] == precision
                            and r["distribution"] == distribution]
                arms = {a: {r["seed"]: r for r in selected if r["arm"] == a}
                        for a in ("dense", "periodic", "choice")}
                assert all(len(v) == 6 for v in arms.values())
                assert set(arms["dense"]) == set(arms["periodic"]) == set(arms["choice"])
                record = {"distribution": distribution}
                for metric in ("mse", "a_mse", "b_mse"):
                    record["mean_" + metric] = {
                        a: statistics.mean(r[metric] for r in v.values())
                        for a, v in arms.items()
                    }
                record.update(b_retention_failures=[], dense_failures=[],
                              absolute_failures=[])
                for seed, choice in arms["choice"].items():
                    periodic, dense = arms["periodic"][seed], arms["dense"][seed]
                    delta = choice["b_mse"] - periodic["b_mse"]
                    if choice["b_mse"] > periodic["b_mse"] + .005:
                        record["b_retention_failures"].append({"seed": seed, "delta": delta})
                    for metric in ("a_mse", "b_mse"):
                        if choice[metric] > dense[metric] + .005:
                            record["dense_failures"].append({
                                "seed": seed, "branch": metric,
                                "delta": choice[metric] - dense[metric]})
                        if choice[metric] > .05:
                            record["absolute_failures"].append({
                                "seed": seed, "branch": metric, "mse": choice[metric]})
                record["payload_max"] = max(r["logical_payload_max"]
                                             for r in arms["choice"].values())
                record["limited_gate"] = (
                    record["mean_mse"]["choice"] < record["mean_mse"]["periodic"]
                    and not record["b_retention_failures"] and record["payload_max"] <= 144)
                group["limited_gate"] &= record["limited_gate"]
                group["dense_gate"] &= not record["dense_failures"]
                group["absolute_gate"] &= not record["absolute_failures"]
                group["distributions"].append(record)
            summary.append(group)
    output = {
        "schema": "hepta.event-message-quality.predeclared-gates-report.v1",
        "evaluation_sha256": hashlib.sha256(raw).hexdigest(),
        "source_commit": "4283be78bd4fc7171e48eb23d8f9ad8111f70388",
        "fit_commit": evaluation["fit_commit"],
        "fit_manifest_sha256": evaluation["fit_manifest_sha256"],
        "rows": len(rows), "counts": evaluation["counts"],
        "statistical_significance_claim": False,
        "fresh_used_for_selection": False, "gates": summary,
    }
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(output, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"output": str(args.output), "groups": len(summary),
                      "limited_passes": sum(g["limited_gate"] for g in summary),
                      "dense_passes": sum(g["dense_gate"] for g in summary),
                      "absolute_passes": sum(g["absolute_gate"] for g in summary)}))


if __name__ == "__main__":
    main()
