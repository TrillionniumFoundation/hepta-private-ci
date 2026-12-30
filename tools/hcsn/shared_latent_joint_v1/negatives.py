"""Pre-frozen negative controls. A detected mathematical error is not a solver failure."""
from jet import F, Jet
from law import Law, marginalization_contract
from fixtures import make_case, constants
from qualify import evaluate, encode
from ndu import ndu_from_moments, radical_pair_is_zero


def caught(call):
    try:
        call()
    except (TypeError, ValueError, ZeroDivisionError) as error:
        return {"rejected": True, "type": type(error).__name__, "message": str(error)}
    return {"rejected": False, "type": None, "message": None}


def run_negatives(evaluations, menu, checks, sink):
    by_prefix = {key.split("_")[0]: value for key, value in evaluations.items()}
    g = by_prefix["C04"]
    a = g["atoms"][0]
    d = by_prefix["C05"]
    da = d["atoms"][0]
    c = by_prefix["C02"]
    cm = c["moments"]
    independent = by_prefix["C01"]
    n = g["data"]["law"].n
    rows = []
    rows.append((a["s"][0] != 0,
                 {"true_score": a["s"], "omitted_gate_score": (F(0),) * n}))
    rows.append((a["t"][0][0] != a["mean_component_t"][0][0],
                 {"true_log_hessian": a["t"],
                  "omitted_posterior_covariance": a["mean_component_t"],
                  "positive_missing_term": a["posterior_score_covariance"][0][0]}))
    law = d["data"]["law"]
    missing_cross = F(0)
    for h in range(law.K):
        factors = (law.w[h],) + tuple(law.p[h][m][da["y"][m]]
                                      for m in range(law.M))
        missing_cross += da["components"][h].v * sum(
            f.h[0][1] / f.v for f in factors)
    rows.append((da["q"].h[0][1] != missing_cross,
                 {"true_q_second_01": da["q"].h[0][1],
                  "omitted_factor_cross": missing_cross}))
    true_variance = sum(F(1, 4) * cm["covariance"][i][j].v
                        for i in range(2) for j in range(2))
    diagonal_variance = sum(F(1, 4) * cm["covariance"][i][i].v for i in range(2))
    rows.append((true_variance != diagonal_variance,
                 {"true_portfolio_variance": true_variance,
                  "diagonal_only_variance": diagonal_variance}))
    marginal_zero = tuple(sum(atom["q"].v for atom in c["atoms"]
                              if atom["y"][m] == 0) for m in range(2))
    product_marginals = marginal_zero[0] * marginal_zero[1]
    rows.append((c["atoms"][0]["q"].v != product_marginals,
                 {"true_q00": c["atoms"][0]["q"].v,
                  "product_of_marginals_q00": product_marginals}))
    full = by_prefix["C06"]
    spec = next(s for s in menu["cases"] if s["id"] == full["data"]["id"])
    for cut in ("encoder", "policy", "cost"):
        mutant = evaluate(make_case(spec, cut=cut))
        primal_same = (mutant["mean"].v == full["mean"].v
                       and mutant["second"].v == full["second"].v
                       and mutant["data"]["cost"].v == full["data"]["cost"].v
                       and tuple(a["q"].v for a in mutant["atoms"])
                       == tuple(a["q"].v for a in full["atoms"]))
        difference = tuple((a[0] - b[0], a[1] - b[1])
                           for a, b in zip(full["ndu"]["g"], mutant["ndu"]["g"]))
        D = full["ndu"]["positive_radical_squared"]
        gradient_differs = any(not radical_pair_is_zero(pair, D) for pair in difference)
        rows.append((primal_same and gradient_differs,
                     {"cut": cut, "primal_same": primal_same,
                      "true_ndu_gradient": full["ndu"]["g"],
                      "cut_ndu_gradient": mutant["ndu"]["g"],
                      "true_minus_cut_gradient": difference,
                      "radical_squared": full["ndu"]["positive_radical_squared"]}))
    contract = caught(lambda: marginalization_contract(
        persistent_h=False, transition_depends_h=False, payoff_depends_h=True))
    gate_one = g["data"]["law"].w[1]
    rows.append((contract["rejected"] and gate_one.g[0] != 0,
                 {"contract": contract, "conditional_output_is_uninformative": True,
                  "q_Y": ("1/2", "1/2"), "true_expected_H": gate_one,
                  "wrong_frozen_conditional_payoff_gradient": (F(0),) * n,
                  "scope": "H may be integrated only if posterior-dependent continuation derivatives are retained."}))
    zero = caught(lambda: Law(constants((1, 0)), c["data"]["law"].p))
    rows.append((zero["rejected"], zero))
    old_p = c["data"]["law"].p
    invalid_p = ((constants((F(1, 3), F(1, 3))), old_p[0][1]), old_p[1])
    normalization = caught(lambda: Law(c["data"]["law"].w, invalid_p))
    rows.append((normalization["rejected"], normalization))
    dimensions = caught(lambda: Jet.const(1, 2) + Jet.const(1, 3))
    rows.append((dimensions["rejected"], dimensions))
    asymmetric = caught(lambda: Jet(F(0), (F(0), F(0)),
                                    ((F(0), F(1)), (F(0), F(0)))))
    rows.append((asymmetric["rejected"], asymmetric))
    mixed = ndu_from_moments(Jet.const(F(-1, 2), n),
                             Jet.const(F(1, 4), n), Jet.const(0, n))
    beta = F(1, 8)
    difference = (mixed["value"][0] + F(1, 2), mixed["value"][1])
    rows.append((mixed["positive_radical_squared"] == F(5, 4)
                 and difference == (beta, -beta),
                 {"conditional_NDU_mean": F(-1, 2), "mixed_NDU": mixed,
                  "mixed_minus_conditional": difference,
                  "strict_sign_proof": "beta>0 and sqrt(5/4)>1, so beta*(1-sqrt(5/4))<0"}))
    cov = independent["moments"]["covariance"]
    determinant = cov[0][0].v * cov[1][1].v - cov[0][1].v * cov[1][0].v
    between_zero = all(a.v == 0 for row in independent["moments"]["between"] for a in row)
    rows.append((determinant > 0 and between_zero,
                 {"K": 1, "between_rank": 0, "full_covariance_determinant": determinant,
                  "full_covariance_rank": 2}))
    raw_second_zero = all(v == 0 for raw in g["data"]["raw"]
                          for row in raw.h for v in row)
    law_second = g["data"]["law"].w[0].h[0][0]
    rows.append((raw_second_zero and law_second != 0,
                 {"raw_head_second_zero": raw_second_zero,
                  "nonzero_normalized_gate_second_00": law_second}))
    if len(rows) != len(menu["negative_cases"]):
        raise ValueError("frozen negative count mismatch")
    for ident, (detected, witness) in zip(menu["negative_cases"], rows):
        checks.eq(ident, detected, True)
        sink.write(encode({"negative_id": ident, "detected": detected,
                           "witness": witness, "pre_frozen": True}))
    return len(rows)
