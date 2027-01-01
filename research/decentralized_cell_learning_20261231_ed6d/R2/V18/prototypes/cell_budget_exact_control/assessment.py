"""Cross-check already sealed primary and enumeration outputs; no numerical re-run."""
from fractions import Fraction

def assess(inputs, primary, reference):
    checks = []
    def check(ok, label):
        checks.append({"label": label, "passed": bool(ok)})
        if not ok:
            raise AssertionError(label)
    p = {r["id"]: r["values"] for r in primary["records"]}
    r = {x["id"]: x for x in reference["summaries"]}
    for item in inputs["fixtures"]:
        observed = r[item["id"]]
        check(observed["risk"] == Fraction(item["expected_risk"]), item["id"] + ": exact population risk")
        check(observed["mass"] == 1, item["id"] + ": complete history probability")
        if item["id"] != "06_stopped_bernoulli":
            check(observed["estimator_means"] == observed["coefficients"],
                  item["id"] + ": coefficient unbiasedness")
    for fixture, group, key in [
        ("01_joint_2x2", "01_heterogeneous_exact", "risk"),
        ("02_joint_3x6", "02_heterogeneous_floor", "risk"),
        ("03_joint_4x4x3", "03_homogeneous_remainder", "risk"),
        ("04_old", "04_useless_expansion", "old"),
        ("04_new", "04_useless_expansion", "new"),
        ("05_old", "05_useful_expansion", "old"),
        ("05_new", "05_useful_expansion", "new"),
        ("06_stopped_bernoulli", "06_adaptive_stop", "mse"),
        ("07_copy", "07_duplicate_observation", "copied"),
        ("07_independent", "07_duplicate_observation", "independent"),
        ("08_deterministic", "08_proxy_is_not_lower_bound", "risk"),
        ("09_attained_tail", "09_integer_envelope_equality", "risk"),
    ]:
        check(r[fixture]["risk"] == p[group][key], fixture + ": independent formula comparison")
    check(r["01_joint_2x2"]["elementary_covariance"] == [[1, 2], [2, 4]],
          "cross-Cell elementary covariance is nonzero")
    check(r["01_joint_2x2"]["estimator_covariance"] == [[Fraction(1, 2), 1], [1, 2]],
          "cross-Cell mean covariance retained")
    a = r["06_stopped_bernoulli"]
    check(a["estimator_means"] == [Fraction(11, 32)], "adaptive biased mean")
    check(a["estimator_covariance"] == [[Fraction(183, 1024)]], "adaptive actual variance")
    check(a["fixed_formula_substitution"] == Fraction(15, 128), "adaptive invalid substitution")
    check(a["risk"] == a["estimator_covariance"][0][0] + Fraction(3, 32) ** 2,
          "adaptive variance plus bias squared")
    check(a["risk"] != a["fixed_formula_substitution"], "adaptive identity intentionally fails")
    check(r["07_copy"]["risk"] == r["07_copy"]["elementary_covariance"][0][0],
          "copy preserves single observation variance")
    check(r["07_copy"]["fixed_formula_substitution"] == Fraction(1, 2),
          "copy invalid sample-size substitution")
    check(r["08_deterministic"]["elementary_covariance"] == [[0]],
          "deterministic true variance zero")
    check(r["08_deterministic"]["risk"] < p["08_proxy_is_not_lower_bound"]["proxy_lower"],
          "proxy lower bound not actual lower bound")
    check(r["05_old"]["tail_from_population"] == 1, "useful old tail")
    check(r["05_new"]["tail_from_population"] == 0, "useful new tail")
    check(r["04_new"]["risk"] - r["04_old"]["risk"] == Fraction(1, 4),
          "useless expansion worsens")
    check(r["05_old"]["risk"] - r["05_new"]["risk"] == Fraction(3, 4),
          "useful expansion improves")
    check(r["09_attained_tail"]["tail_from_population"] == Fraction(1, 4),
          "envelope equality requires actual matching tail")
    grids = {x["id"]: x for x in reference["quota_grids"]}
    for item in inputs["quota_oracles"]:
        result = grids[item["id"]]
        check(result["minimum"] == Fraction(item["expected_minimum"]), item["id"] + ": enumerated minimum")
        check(result["minimizers"] == item["expected_minimizers"], item["id"] + ": all minimizers")
        check(result["visited"] == item["expected_visited"], item["id"] + ": visited vectors")
        check(result["feasible"] == item["expected_feasible"], item["id"] + ": feasible vectors")
    for key, value in inputs["expected_semantic_counts"].items():
        actual = primary["stats"]["groups_completed"] if key == "primary_groups" else reference["counts"][key]
        check(actual == value, "fixed semantic count: " + key)
    return {"passed": True, "checks": checks, "assertions": len(checks),
            "interpretation": "Exact finite controls of the fixed orthonormal estimation problem. Counterexamples are expected failures of assumptions, not system faults. No theorem or production qualification is inferred from case count."}
