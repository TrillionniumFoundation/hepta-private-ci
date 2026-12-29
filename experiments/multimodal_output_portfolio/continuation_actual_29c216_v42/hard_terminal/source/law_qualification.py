"""Six fixed exact boundary examples; no functions run on import.

Positive factors in Q03/Q06 are analytic constants for the stated CE, not
an exp/log implementation test or a native C0 qualification.
"""
from fractions import Fraction as F
from law_algebra import two_law, joint_quality, affine_ndu, held_state_preference_derivative

CASES = (
    {"id": "Q01", "theta": (F(-1, 4), F(1, 4)), "rho": F(1, 20),
     "gross": (F(0), F(1)), "hard_rule": "indicator(theta>=0)"},
    {"id": "Q02", "theta": (F(-1, 4), F(1, 4)),
     "rho_rule": (F(1, 10), F(-1, 20)),
     "drop_gross": (F(1), F(0)), "gain_gross": (F(1, 4), F(3, 4))},
    {"id": "Q03", "prior": (F(1, 2), F(1, 2)), "factors": (F(1), F(1, 4)),
     "eta": F(4), "root_seed": F(2, 3), "real_payoff_definition": "(0, log(2)/2)",
     "ln2_strict_lower": F(2, 3)},
    {"id": "Q04", "same_information_prior": (F(3, 4), F(1, 4)),
     "tables": ((F(1), F(0)), (F(0), F(1))), "uniform_prior": (F(1, 2), F(1, 2))},
    {"id": "Q05", "quality_A": (F(3, 5),) * 4,
     "quality_B": (F(9, 10), F(1, 2), F(9, 10), F(9, 10)), "rho": F(1, 20)},
    {"id": "Q06", "prior": (F(1, 2), F(1, 2)),
     "factors": ((F(1), F(1, 4)), (F(1, 4), F(1))), "eta": F(4),
     "equal_root_seeds": (F(1, 2), F(1, 2)), "asymmetric_root_seeds": (F(3, 4), F(1, 4))},
)


def evaluate(request):
    if type(request) is not dict or request not in CASES:
        raise ValueError("Only the six exact preregistered examples")
    ident = request["id"]
    if ident == "Q01":
        return {"id": ident, "held_gradient": F(0),
                "values": tuple(affine_ndu(g, request["rho"]) for g in request["gross"])}
    if ident == "Q02":
        c, slope = request["rho_rule"]
        rhos = tuple(c + slope * theta for theta in request["theta"])
        drop = tuple(affine_ndu(g, rho) for g, rho in zip(request["drop_gross"], rhos))
        gain = tuple(affine_ndu(g, rho) for g, rho in zip(request["gain_gross"], rhos))
        return {"id": ident, "rhos": rhos, "drop": drop, "gain": gain,
                "held": tuple(held_state_preference_derivative(g, rhos[0])
                              for g in (request["drop_gross"][0], request["gain_gross"][0]))}
    if ident == "Q03":
        local = two_law(request["prior"], request["factors"], request["eta"], F(1))
        root = two_law(request["prior"], request["factors"], request["eta"], request["root_seed"])
        score = (-request["prior"][1], 1 - request["prior"][1])
        return {"id": ident, "local": local, "root": root,
                "score_mean": sum((p * s for p, s in zip(request["prior"], score)), F()),
                "LR_column": sum((p * a * s for p, a, s in
                                  zip(request["prior"], local["score_multiplier"], score)), F()),
                "ordinary_return_LR_strict_lower": request["ln2_strict_lower"] / 8,
                "ordinary_log_constant_evaluated": False}
    if ident == "Q04":
        means = tuple(sum((p * v for p, v in zip(request["same_information_prior"], row)), F())
                      for row in request["tables"])
        uniform = tuple(sum((p * v for p, v in zip(request["uniform_prior"], row)), F())
                        for row in request["tables"])
        return {"id": ident, "means": means, "CE_regret_lower_bounds": tuple(1 - x for x in means),
                "uniform_CE_regret_lower_bounds": tuple(1 - x for x in uniform),
                "uses_proved_CE_le_mean_not_evaluated_CE": True}
    if ident == "Q05":
        a, b = joint_quality(request["quality_A"]), joint_quality(request["quality_B"])
        return {"id": ident, "joint": (a, b),
                "NDU": (affine_ndu(a, request["rho"]), affine_ndu(b, request["rho"])),
                "quality_differences": tuple(b - a for a, b in zip(request["quality_A"], request["quality_B"]))}
    local = tuple(two_law(request["prior"], factors, request["eta"], F(1))
                  for factors in request["factors"])
    columns = tuple(x["normalized_logit_bar"][1] for x in local)
    return {"id": ident, "local": local, "shared_second_logit_columns": columns,
            "equal_shared_sum": sum((x * s for x, s in zip(columns, request["equal_root_seeds"])), F()),
            "asymmetric_shared_sum": sum((x * s for x, s in zip(columns, request["asymmetric_root_seeds"])), F())}


def checks(request, result):
    """Called only AFTER the complete evaluate return has been retained."""
    ident = request["id"]
    if result["id"] != ident:
        raise ValueError("Same named return")
    if ident == "Q01":
        return {"held_zero": result["held_gradient"] == 0, "before_zero": result["values"][0] == 0,
                "finite_improvement": result["values"][1] == F(20, 21)}
    if ident == "Q02":
        return {"same_preference_map": result["rhos"] == (F(9, 80), F(7, 80)),
                "drop": result["drop"] == (F(80, 89), F(0)),
                "held_positive": result["held"] == (F(320, 7921), F(80, 7921)),
                "gain": result["gain"] == (F(20, 89), F(20, 29)),
                "opposite_finite_outcomes": result["drop"][1] < result["drop"][0]
                                            and result["gain"][1] > result["gain"][0]}
    if ident == "Q03":
        local = result["local"]
        return {"factor_mean": local["factor_mean"] == F(5, 8),
                "tilted": local["posterior"] == (F(4, 5), F(1, 5)),
                "normalized_bar": local["normalized_logit_bar"] == (F(-3, 40), F(3, 40)),
                "raw_mass_difference": tuple(a + b for a, b in
                                              zip(local["raw_logit_bar"], local["raw_to_normalized_mass_bar"]))
                                       == local["normalized_logit_bar"],
                "score_zero_mean": result["score_mean"] == 0,
                "LR_tilted": result["LR_column"] == F(3, 40),
                "recursive_seed": result["root"]["normalized_logit_bar"] == (F(-1, 20), F(1, 20)),
                "ordinary_return_differs": result["ordinary_return_LR_strict_lower"] == F(1, 12)
                                           and F(1, 12) > result["LR_column"]}
    if ident == "Q04":
        return {"shared_policy_values": result["means"] == (F(3, 4), F(1, 4)),
                "sum_one": sum(result["means"]) == 1,
                "alias_loss": max(result["CE_regret_lower_bounds"]) >= F(1, 2),
                "uniform_loss": result["uniform_CE_regret_lower_bounds"] == (F(1, 2), F(1, 2))}
    if ident == "Q05":
        return {"original_joint_rule": result["joint"] == (F(3, 5), F(13, 20)),
                "global_gain": result["NDU"][1] - result["NDU"][0] == F(1, 21),
                "image_tradeoff": result["quality_differences"][1] == F(-1, 10),
                "all_quality_differences": result["quality_differences"]
                                            == (F(3, 10), F(-1, 10), F(3, 10), F(3, 10))}
    return {"opposed_local_signals": result["shared_second_logit_columns"] == (F(3, 40), F(-3, 40)),
            "shared_cancellation": result["equal_shared_sum"] == 0,
            "weighted_nonzero": result["asymmetric_shared_sum"] == F(3, 80),
            "both_local_laws_supported": all(min(x["prior"]) > 0 for x in result["local"])}
