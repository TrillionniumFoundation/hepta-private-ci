"""Fixed synthetic cost-bridge menu; no empirical population claim."""
import copy
from conditional_cost import SCHEMA, digest


def q(n, d=1):
    return {"n": str(n), "d": str(d)}


def context():
    out = {"condition_id": "synthetic-common-condition-v1",
           "action_id": "fixed-linear-payoff-action-v1", "unit_id": "synthetic-utility-v1",
           "generator_family": "synthetic-finite-quality-v1"}
    for key in ("generator_sha256", "operator_revision_sha256", "policy_generation_sha256",
                "state_snapshot_sha256", "budget_contract_sha256", "remote_cost_source_sha256",
                "evaluator_sha256", "clock_sha256",
                "payoff_sha256", "cost_coverage_sha256"):
        out[key] = digest({"synthetic_identity": key, "version": 1})
    return out


def base():
    ctx = context()
    old = {"unit_id": ctx["unit_id"], "condition_id": ctx["condition_id"],
           "payoff_semantics": "linear_exposure_of_fixed_payoffs",
           "calibration_scope": "synthetic finite fixture, no real calibration"}
    margins = []
    for name in ("quality_0", "quality_1"):
        margins.append({"name": name, "unit_id": ctx["unit_id"],
                        "condition_id": ctx["condition_id"],
                        "atoms": [{"value": q(-2), "mass": q(1, 2)},
                                  {"value": q(0), "mass": q(1, 2)}]})
    return {
        "schema": SCHEMA, "mode": "joint", "context": ctx,
        "provenance": {"kind": "empirical_joint",
                       "source_sha256": digest({"synthetic_source": "two-event-v1"}),
                       "population_evidence_sha256": None},
        "quality_law": {"contract": old, "bound": q(2), "marginals": margins},
        "weights": [q(1, 2), q(1, 2)],
        "cost_marginal": {"name": "paid_cost", "unit_id": ctx["unit_id"],
                          "condition_id": ctx["condition_id"],
                          "atoms": [{"value": q(0), "mass": q(1, 2)},
                                    {"value": q(2), "mass": q(1, 2)}]},
        "joint_rows": [],
        "cost_scope": {"kind": "synthetic_total",
                       "included_components": ["synthetic-total-cost"],
                       "unmeasured_components": [],
                       "evidence_sha256": ctx["cost_coverage_sha256"]},
        "profile": {"delta": q(1), "rho": q(1), "lambda": q(0), "beta": q(1, 4)},
    }


def joint(spec, costs):
    ch, sh = digest(spec["context"]), spec["provenance"]["source_sha256"]
    spec["joint_rows"] = [
        {"event_id": "event:" + str(i), "mass": q(1, 2),
         "quality": [q(-2 if i == 0 else 0)] * 2, "paid_cost": q(c),
         "context_sha256": ch, "source_sha256": sh}
        for i, c in enumerate(costs)]
    return spec


def positives():
    a = joint(base(), (0, 2))
    b = joint(base(), (2, 0))
    c = joint(base(), (1, 1))
    c["provenance"]["kind"] = "specified_joint"
    c["cost_marginal"]["atoms"] = [{"value": q(1), "mass": q(1)}]
    d = base()
    d["mode"] = "marginal_worst"
    d["provenance"]["kind"] = "supplied_conditional_marginals"
    d["joint_rows"] = None
    e = copy.deepcopy(d)
    e["quality_law"]["bound"] = q(3)
    e["weights"] = [q(1, 4)] * 4
    rows = ((1, 1, 1, 13), (4, 1, 1, 10), (7, 1, 1, 7), (10, 1, 1, 4))
    e["quality_law"]["marginals"] = [
        {"name": "quality_" + str(i), "unit_id": e["context"]["unit_id"],
         "condition_id": e["context"]["condition_id"],
         "atoms": [{"value": q(v), "mass": q(p, 16)}
                   for v, p in zip((-3, -2, -1, 0), masses)]}
        for i, masses in enumerate(rows)]
    e["cost_marginal"]["atoms"] = [
        {"value": q(v), "mass": q(p, 16)}
        for v, p in ((3, 13), (2, 1), (1, 1), (0, 1))]
    e["profile"]["beta"] = q(1, 8)
    return (("J_POSITIVE_COV", a), ("J_NEGATIVE_COV", b),
            ("J_CONSTANT_COST", c), ("M_UNKNOWN_COUPLING", d),
            ("M_SIXTEEN_SEGMENTS", e))


EXPECTED = {
    "J_POSITIVE_COV": {"rows": 2, "gross_mean": q(-1), "cost_mean": q(1),
        "net_mean": q(-2), "gross_variance": q(1), "cost_variance": q(1),
        "gross_cost_covariance": q(1), "net_variance": q(0), "risk_radicand": q(1)},
    "J_NEGATIVE_COV": {"rows": 2, "gross_mean": q(-1), "cost_mean": q(1),
        "net_mean": q(-2), "gross_variance": q(1), "cost_variance": q(1),
        "gross_cost_covariance": q(-1), "net_variance": q(4), "risk_radicand": q(5)},
    "J_CONSTANT_COST": {"rows": 2, "gross_mean": q(-1), "cost_mean": q(1),
        "net_mean": q(-2), "gross_variance": q(1), "cost_variance": q(0),
        "gross_cost_covariance": q(0), "net_variance": q(1), "risk_radicand": q(2)},
    "M_UNKNOWN_COUPLING": {"rows": 2, "gross_mean": q(-1), "cost_mean": q(1),
        "net_mean": q(-2), "gross_variance": q(1), "cost_variance": q(1),
        "gross_cost_covariance": q(-1), "net_variance": q(4), "risk_radicand": q(5)},
    "M_SIXTEEN_SEGMENTS": {"rows": 16, "gross_mean": q(-39, 32), "cost_mean": q(21, 8),
        "net_mean": q(-123, 32), "gross_variance": q(1079, 1024), "cost_variance": q(47, 64),
        "gross_cost_covariance": q(-117, 256), "net_variance": q(2767, 1024),
        "risk_radicand": q(3791, 1024)},
}


NEGATIVES = (
    ("N_MISSING_RANDOM_COST", "random_cost_law_missing"),
    ("N_WRONG_UNIT", "common_condition_and_unit"),
    ("N_ROW_CONTEXT", "same_event_context_and_source"),
    ("N_FAKE_JOINT_PROVENANCE", "provenance_mode"),
    ("N_NEGATIVE_EXPOSURE", "negative_exposure"),
    ("N_POST_RISK_SECOND_FEE", "cost_bridge_spec_fields"),
    ("N_NEGATIVE_BETA", "fixed_profile_domain"),
    ("N_BAD_MARGINAL_MASS", "exact_probability_sum_one"),
    ("N_COST_PROJECTION", "quality_cost_joint_projection"),
    ("N_ROW_SOURCE", "same_event_context_and_source"),
)


def negative_spec(ident):
    spec = joint(base(), (0, 2))
    if ident == "N_MISSING_RANDOM_COST":
        spec["cost_marginal"] = None
    elif ident == "N_WRONG_UNIT":
        spec["context"]["unit_id"] = "different-unit"
    elif ident == "N_ROW_CONTEXT":
        spec["joint_rows"][0]["context_sha256"] = "0" * 64
    elif ident == "N_FAKE_JOINT_PROVENANCE":
        spec["mode"] = "marginal_worst"
        spec["joint_rows"] = None
    elif ident == "N_NEGATIVE_EXPOSURE":
        spec["weights"] = [q(-1, 4), q(5, 4)]
    elif ident == "N_POST_RISK_SECOND_FEE":
        spec["post_risk_cost"] = q(1)
    elif ident == "N_NEGATIVE_BETA":
        spec["profile"]["beta"] = q(-1, 4)
    elif ident == "N_BAD_MARGINAL_MASS":
        spec["quality_law"]["marginals"][0]["atoms"][0]["mass"] = q(1, 3)
    elif ident == "N_COST_PROJECTION":
        spec["joint_rows"][0]["paid_cost"] = q(1)
    elif ident == "N_ROW_SOURCE":
        spec["joint_rows"][0]["source_sha256"] = "0" * 64
    else:
        raise ValueError("unknown frozen negative id")
    return spec
