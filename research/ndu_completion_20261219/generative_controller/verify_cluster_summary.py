"""Synthetic cluster aggregation checks; no model calls or scoring labels."""
import copy
from fractions import Fraction as F
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from cluster_summary import summarize
from freeze_decisions import HERE, sha, write
from score_decisions import ce


def main():
    plan = json.loads((HERE / "CLUSTER_REPORTING_PLAN.json").read_text())
    schema = "hepta.ndu.actual-online-policy-scores.v1"
    primary = plan["primary_by_score_schema"][schema]
    scores = {"schema": schema, "participants": plan["participants"], "policies": {}}
    for name, reduction, tokens, calls in ((primary, F(0), 16, 2),
            ("always_initial/known_projected", F(1, 8), 8, 1), ("always_refine/known_projected", F(1, 16), 16, 2)):
        groups, qualities = {}, []
        for index, participant in enumerate(plan["participants"]):
            q = F(5 + index, 8) - reduction
            qualities.extend([q] * 8)
            groups[participant] = {"packets": 8, "exact_captions": 8 if q == 1 else 0,
                "mean_quality": {"legacy_byte_edit_quality": str(q), "unicode_character_edit_quality": str(q),
                                 "known_character_accuracy": "1", "missing_character_accuracy": str(2*q-1)},
                "actual_call_cost_total": {"call_count": 8*calls, "output_token_count": 8*tokens,
                                          "generation_call_wall_seconds": 0.8*calls},
                "control_compute_wall_seconds": 0.08, "policy_wall_seconds_including_evidence_writes": 0.8*calls + 0.18,
                "empirical_net_ce_rho_1": {str(rate): ce([q]*8, [tokens]*8, rate) for rate in (F(0), F(1, 256), F(1, 64))}}
        groups["all_sealed_test"] = {"packets": 32,
            "empirical_net_ce_rho_1": {str(rate): ce(qualities, [tokens]*32, rate) for rate in (F(0), F(1, 256), F(1, 64))}}
        scores["policies"][name] = {"groups": groups}
    result = summarize(scores, plan)
    base = result["policies"][primary]
    assert base["equal_participant_mean_quality"]["legacy_byte_edit_quality"] == "13/16"
    assert base["equal_participant_exact_caption_rate"] == "1/4"
    assert base["mean_participant_cost_total"]["call_count"] == "16"
    assert base["mean_of_participant_per_caption_cost"]["call_count"] == "2"
    assert float(base["arithmetic_mean_participant_ce"]["0"]) > float(base["pooled_global_ce_retained_separately"]["0"])
    paired = result["fixed_primary_paired_comparisons"]["always_initial/known_projected"]
    assert paired["equal_participant_mean_quality_difference"]["legacy_byte_edit_quality"] == "1/8"
    assert paired["equal_participant_mean_cost_total_difference"]["call_count"] == "8"
    assert F(paired["equal_participant_mean_ce_difference"]["1/256"]) == F(3, 32)
    checks = ["equal cluster quality/exact/cost means with separate participant and caption units",
              "mean participant CE explicitly differs from pooled global CE",
              "all participant paired signs and fixed-rate differences retain primary orientation"]
    for name, change in (("missing policy", lambda v: v["policies"].pop("always_initial/known_projected")),
                         ("unequal cluster", lambda v: v["policies"][primary]["groups"]["P17"].update(packets=7)),
                         ("changed participants", lambda v: v["participants"].__setitem__(0, "P99"))):
        altered = copy.deepcopy(scores); change(altered)
        try:
            summarize(altered, plan)
        except ValueError:
            checks.append("reject " + name)
        else:
            raise AssertionError("accepted " + name)
    with tempfile.TemporaryDirectory(prefix="hepta-cluster-summary-synthetic-") as directory:
        root = Path(directory)
        write(root / "scores.json", scores)
        process = subprocess.run([sys.executable, str(HERE / "cluster_summary.py"), "--scores", str(root / "scores.json"),
                                  "--out", str(root / "summary.json")], capture_output=True, text=True)
        assert process.returncode == 0, process.stderr
        serialized = json.loads((root / "summary.json").read_text())
        assert serialized["policies"] == result["policies"] and serialized["target_file_read_by_summary"] is False
        checks.append("separate CLI serializes identical summaries with no target-file argument")
    report = {"schema": "hepta.ndu.cluster-summary-synthetic-verification.v1", "passed": True, "check_count": len(checks),
              "checks": checks, "actual_model_calls": 0, "real_scoring_targets_read": False,
              "source_sha256": {name: sha((HERE/name).read_bytes()) for name in
                                ("CLUSTER_REPORTING_PLAN.json", "cluster_summary.py", "verify_cluster_summary.py")}}
    write(HERE / "CLUSTER_SUMMARY_VERIFICATION.json", report)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
