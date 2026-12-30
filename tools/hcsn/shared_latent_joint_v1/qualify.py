"""Fixed exact identities and complete saved records; no fitting or oracle labels."""
from jet import F, Jet
from law import scalar_quality_moments, expectation_by_score
from ndu import ndu_from_moments, ndu_gradient_by_score, symbolic_record


def encode(value):
    if isinstance(value, Jet):
        return value.record()
    if isinstance(value, F):
        return str(value)
    if isinstance(value, (list, tuple)):
        return [encode(a) for a in value]
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    return value


def evaluate(data):
    atoms = tuple(data["law"].atom(y) for y in data["outcomes"])
    zero = Jet.const(0, data["law"].n)
    mean = sum((a["q"] * u for a, u in zip(atoms, data["payoffs"])), zero)
    second = sum((a["q"] * u**2 for a, u in zip(atoms, data["payoffs"])), zero)
    variance = second - mean**2
    moments = scalar_quality_moments(data["law"], data["qualities"])
    ndu = ndu_from_moments(mean, variance, data["cost"])
    return {"data": data, "atoms": atoms, "mean": mean, "second": second,
            "variance": variance, "moments": moments, "ndu": ndu}


def qualify_case(evaluation, checks, atom_sink, case_sink):
    d = evaluation["data"]
    law, atoms = d["law"], evaluation["atoms"]
    M, n = law.M, law.n
    z, one = Jet.const(0, n), Jet.const(1, n)
    prefix = d["id"]
    for k, row in enumerate(law.factor_rows()):
        checks.jet(prefix + ":factor:" + str(k), sum(row, z), one)
    for k, atom in enumerate(atoms):
        tag = prefix + ":a" + str(k)
        q, s, t = atom["q"], atom["s"], atom["t"]
        direct_s, direct_t = q.log_differentials()
        for i in range(n):
            checks.eq(tag + ":s:" + str(i), s[i], direct_s[i])
            for j in range(n):
                checks.eq(tag + ":t:" + str(i) + "," + str(j),
                          t[i][j], direct_t[i][j])
        checks.jet(tag + ":posterior_sum", sum(atom["posterior"], z), one)
        for h, posterior in enumerate(atom["posterior"]):
            u, T = atom["component_s"][h], atom["component_t"][h]
            for i in range(n):
                checks.eq(tag + ":h" + str(h) + ":pg:" + str(i),
                          posterior.g[i], posterior.v * (u[i] - s[i]))
                for j in range(n):
                    expected = posterior.v * (
                        T[i][j] - t[i][j] + (u[i] - s[i]) * (u[j] - s[j]))
                    checks.eq(tag + ":h" + str(h) + ":ph:" + str(i) + "," + str(j),
                              posterior.h[i][j], expected)
        atom_sink.write(encode({"case_id": prefix, **atom, "payoff": d["payoffs"][k],
                                "portfolio": d["portfolio"][k]}))
    checks.jet(prefix + ":joint_sum", sum((a["q"] for a in atoms), z), one)
    checks.eq(prefix + ":score_identity:value", sum(a["q"].v for a in atoms), F(1))
    for i in range(n):
        checks.eq(prefix + ":score_identity:g:" + str(i),
                  sum(a["q"].v * a["s"][i] for a in atoms), F(0))
        for j in range(n):
            checks.eq(prefix + ":score_identity:h:" + str(i) + "," + str(j),
                      sum(a["q"].v * a["density_second"][i][j] for a in atoms), F(0))
    checks.jet(prefix + ":mean_score", evaluation["mean"],
               expectation_by_score(atoms, d["payoffs"]))
    checks.jet(prefix + ":second_score", evaluation["second"],
               expectation_by_score(atoms, tuple(u**2 for u in d["payoffs"])))
    means = tuple(sum((a["q"] * d["qualities"][m][a["y"][m]] for a in atoms), z)
                  for m in range(M))
    covariance = tuple(tuple(
        sum((a["q"] * (d["qualities"][m][a["y"][m]] - means[m])
             * (d["qualities"][k][a["y"][k]] - means[k]) for a in atoms), z)
        for k in range(M)) for m in range(M))
    moments = evaluation["moments"]
    for m in range(M):
        checks.jet(prefix + ":quality_mean:" + str(m), means[m], moments["mean"][m])
        for k in range(M):
            checks.jet(prefix + ":cov:" + str(m) + "," + str(k),
                       covariance[m][k], moments["covariance"][m][k])
    portfolio_mean = sum((a["q"] * u for a, u in zip(atoms, d["portfolio"])), z)
    portfolio_variance = (sum((a["q"] * u**2
                              for a, u in zip(atoms, d["portfolio"])), z)
                          - portfolio_mean**2)
    quadratic = sum((d["weights"][m] * moments["covariance"][m][k] * d["weights"][k]
                     for m in range(M) for k in range(M)), z)
    checks.jet(prefix + ":portfolio_variance", portfolio_variance, quadratic)
    for h, row in enumerate(moments["conditional_variances"]):
        for m, value in enumerate(row):
            checks.eq(prefix + ":conditional_var_nonnegative:" + str(h) + "," + str(m),
                      value.v >= 0, True)
    for m, value in enumerate(moments["diagonal"]):
        checks.eq(prefix + ":D_nonnegative:" + str(m), value.v >= 0, True)
    probes = ((F(1),) * M, tuple(F(1 if m == 0 else -1 if m == 1 else 0)
                                 for m in range(M)))
    for k, probe in enumerate(probes):
        value = sum(probe[m] * moments["covariance"][m][j].v * probe[j]
                    for m in range(M) for j in range(M))
        checks.eq(prefix + ":fixed_psd_probe:" + str(k), value >= 0, True)
    for k, payoff in enumerate(d["payoffs"]):
        checks.eq(prefix + ":payoff_domain:" + str(k), -1 <= payoff.v <= 0, True)
    checks.eq(prefix + ":cost_nonnegative", d["cost"].v >= 0, True)
    checks.jet(prefix + ":portfolio_simplex", sum(d["weights"], z), one)
    for m, value in enumerate(d["weights"]):
        checks.eq(prefix + ":weight_nonnegative:" + str(m), value.v >= 0, True)
    symbolic_gradient = ndu_gradient_by_score(atoms, d["payoffs"],
                                              evaluation["mean"], d["cost"],
                                              evaluation["ndu"]["positive_radical_squared"])
    for i in range(n):
        for k in range(2):
            checks.eq(prefix + ":ndu_gradient:" + str(i) + "," + str(k),
                      evaluation["ndu"]["g"][i][k], symbolic_gradient[i][k])
    case_sink.write(encode({
        "case_id": prefix, "law_gate": law.w, "law_conditional": law.p,
        "context": d["context"], "head_scalars": d["raw"],
        "qualities": d["qualities"], "portfolio_weights": d["weights"],
        "cost": d["cost"], "mean": evaluation["mean"],
        "second_moment": evaluation["second"], "variance": evaluation["variance"],
        "factorized_moments": moments, "portfolio_variance": portfolio_variance,
        "ndu": evaluation["ndu"],
        "PSD_scope": "Exact factorized identity plus theorem; two probes alone are not a PSD proof.",
        "between_rank_bound": min(M, law.K - 1),
        "full_covariance_rank_claim": None}))


def input_objectives(evaluations, menu, checks):
    first, second = (evaluations[i] for i in menu["input_objective"]["case_ids"])
    weights = tuple(F(a) for a in menu["input_objective"]["weights"])
    checks.eq("input:weights_sum", sum(weights), F(1))
    checks.eq("input:same_theta",
              tuple(a.v for a in first["data"]["context"]["theta"]),
              tuple(a.v for a in second["data"]["context"]["theta"]))
    z = Jet.const(0, first["mean"].n)
    selected = (first, second)
    mean = sum((w * e["mean"] for w, e in zip(weights, selected)), z)
    moment = sum((w * e["second"] for w, e in zip(weights, selected)), z)
    variance = moment - mean**2
    cost = sum((w * e["data"]["cost"] for w, e in zip(weights, selected)), z)
    return encode({
        "primary_contract": "fixed_input_mean_of_conditional_NDU",
        "conditional_terms": [{"input_weight": w, "case_id": e["data"]["id"],
                               "symbolic_ndu": e["ndu"]}
                              for w, e in zip(weights, selected)],
        "diagnostic_contract": "single_NDU_over_mixed_input_output_law",
        "mixed_mean": mean, "mixed_second_moment": moment,
        "mixed_variance": variance, "mixed_cost": cost,
        "mixed_ndu": ndu_from_moments(mean, variance, cost),
        "contracts_interchangeable": False,
        "no_numeric_radical_evaluation": True})
