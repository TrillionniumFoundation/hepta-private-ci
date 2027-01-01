"""Verify saved aggregate identities/axes/counts only; never recompute science."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "confirmation_execution_v1/recovered/statistics/STATISTICS.json"
SHA = "d4ddfd591955179b1bb8002f9d88464ae9cdd1aba1e970ebe2855e04d5b231b6"
METRICS = {"calls", "completion", "continuation", "cvar95", "fees",
           "first_hit_vs_parent", "mean", "root_brier"}


def main():
    raw = SOURCE.read_bytes()
    assert len(raw) == 655708 and hashlib.sha256(raw).hexdigest() == SHA
    data = json.loads(raw)
    assert data["schema"] == "hepta.b49-fresh512-five-arm-statistics.v1"
    assert data["complete"] is True
    arms = ["parent", "exact_active", "rejected_qp", "gradient_original", "gradient_guard"]
    laws = ["learned", "independent"]
    assert data["arms"] == arms and data["laws"] == laws
    axis = data["world_axis"]
    assert len(axis) == 512 and [r["ordinal"] for r in axis] == list(range(512))
    assert len({r["case_id"] for r in axis}) == 512
    assert all(r["case_id"] == f"fresh512_{i:03}" for i, r in enumerate(axis))
    assert all(r["split"] == ("iid" if i < 256 else "ood") for i, r in enumerate(axis))
    assert sum(r["states"] for r in axis) == 237103
    groups = {"all": set(range(512)), "iid": set(range(256)), "ood": set(range(256, 512))}
    assert data["counts"] == dict(contrasts=42, iid=256, mixtures=30, new_graph_solves=0,
        new_model_calls=0, new_root_PMFs=0, ood=256, primary_contrasts=18, random_draws=0,
        root_brier_scalars=5120, secondary_contrasts=24, worlds=512)
    contrasts = data["contrasts"]
    expected_pairs = [("exact_active", b, "primary") for b in
                      ("parent", "gradient_original", "gradient_guard")]
    expected_pairs += [(a, "parent", "secondary") for a in
                       ("rejected_qp", "gradient_original", "gradient_guard")]
    expected_pairs += [("exact_active", "rejected_qp", "secondary")]
    expected = {(g, law, a, b, f) for g in groups for law in laws for a, b, f in expected_pairs}
    index = {tuple(r[k] for k in ("group", "law", "candidate", "baseline", "family")): r
             for r in contrasts}
    assert len(contrasts) == len(index) == 42 and set(index) == expected
    scalar_count = 0
    for key, row in index.items():
        members = groups[key[0]]
        assert set(row["scalar"]) == METRICS
        for name, s in row["scalar"].items():
            scalar_count += 1
            negative, positive = s["negative_ordinals"], s["positive_ordinals"]
            assert s["n"] == len(members)
            assert negative == sorted(set(negative)) and positive == sorted(set(positive))
            assert set(negative) <= members and set(positive) <= members
            assert not (set(negative) & set(positive))
            assert len(negative) == s["negative_count"] and len(positive) == s["positive_count"]
            assert len(negative) + len(positive) + s["equal_count"] == len(members)
            for label in ("minimum", "maximum"):
                extreme = s[label]
                assert extreme["ordinal"] in members and 1 <= extreme["ties"] <= len(members)
                assert len(extreme["delta_directed_interval"]) == 2
            assert s["approximate_descriptive"]["simultaneous_or_exact_coverage_claimed"] is False
            assert s["approximate_descriptive"]["finite_population_correction_used"] is False
        assert [v["kappa"] for v in row["pooled_distribution"]["fixed_risk_utility_grid"]] == ["0", "1/4", "1", "4"]
        assert row["pooled_distribution"]["production_NDU_claimed"] is False
    assert scalar_count == 336
    for law in laws:
        for a, b, family in expected_pairs:
            rows = {g: index[(g, law, a, b, family)] for g in groups}
            for metric in METRICS:
                for sign in ("negative", "positive"):
                    assert rows["all"]["scalar"][metric][sign + "_ordinals"] == sorted(
                        rows["iid"]["scalar"][metric][sign + "_ordinals"] +
                        rows["ood"]["scalar"][metric][sign + "_ordinals"])
                assert rows["all"]["scalar"][metric]["equal_count"] == (
                    rows["iid"]["scalar"][metric]["equal_count"] +
                    rows["ood"]["scalar"][metric]["equal_count"])
    mixture_keys = {(r["group"], r["law"], r["arm"]) for r in data["mixtures"]}
    assert len(data["mixtures"]) == len(mixture_keys) == 30
    assert mixture_keys == {(g, law, arm) for g in groups for law in laws for arm in arms}
    for row in data["mixtures"]:
        members = groups[row["group"]]
        assert row["worlds"] == row["mixture"]["worlds"] == len(members)
        assert row["complete_state_count"] == sum(axis[i]["states"] for i in members)
        assert row["mean_of_world_cvar_is_not_pooled_cvar"] is True
        assert row["mixture"]["directed_bounds_for_original_rational_distribution"] is True
        assert set(row["saved_scalar_mean_intervals"]) == METRICS
    assert data["interpretation"]["total_reported_paired_scalar_intervals"] == 336
    assert data["interpretation"]["arm_selection_or_additional_training"] is False
    result = dict(schema="hepta.fresh512.saved-aggregate-review.v1", complete=True,
        source=dict(path=str(SOURCE), bytes=len(raw), sha256=SHA),
        sealed_axis_rows=512, complete_states=237103, mixtures=30, contrasts=42,
        primary_contrasts=18, secondary_contrasts=24, scalar_summary_records=scalar_count,
        group_sign_ordinals_complete_and_consistent=True, exact_axis_and_bad_case_mapping=True,
        target_imports=0, target_payload_reads=0, model_calls=0, PMF_or_DP_calls=0,
        recomputed_means_variances_or_CVaR=0,
        scope="Stored identity, ordinal sets, membership, counts and explicit scope flags only; numerical outcomes are read as saved.")
    destination = ROOT / "public_delivery/SAVED_STATISTICS_AXIS_REVIEW.json"
    destination.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
