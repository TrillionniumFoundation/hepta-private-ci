"""Shape-checked raw7/uncertainty10 fits with train/calibration separation."""
from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path

import numpy as np

from critic import fit_expected_value, fit_log_moment
from freeze_decisions import HERE, need, sha
from score_decisions import ce
from .inference import DIMENSIONS, decide

PLAN_SHA256 = "b9c2ecde7215e18a8f8d92d0f28cad73e47173029d04b2a4387c76ba0cb0565b"
SOLVER_SHA256 = "4fbdc5fc9f18a894a79d317f79db3c4708bb4a2816f08f3fbc091aa6d7369e8c"


def fit_suite(training, calibration, plan):
    need(sha((HERE / "critic.py").read_bytes()) == SOLVER_SHA256, "frozen dimension-generic solver")
    need(training and calibration and all(row["experimental_split"] == "train" for row in training)
         and all(row["experimental_split"] == "calibration" for row in calibration), "train/calibration scopes")
    need({r["participant_id"] for r in training}.isdisjoint({r["participant_id"] for r in calibration}), "disjoint fit/calibration participants")
    need({r["packet_index"] for r in training}.isdisjoint({r["packet_index"] for r in calibration}), "disjoint fit/calibration packets")
    candidates, selected, ranks = {}, {}, {}
    for family, dimensions in DIMENSIONS.items():
        need(len(plan["feature_families"][family]) == dimensions, "declared feature dimension")
        x = np.asarray([row["features"][family] for row in training], dtype=np.float64)
        need(x.shape == (len(training), dimensions) and np.isfinite(x).all(), "typed fitting design")
        need((x[:, (0, 5)] == 1).all() and (x[:, (2, 3, 4)] == 0).all() and ((0 <= x) & (x <= 1)).all(), "completed raw design ranges")
        ranks[family] = {"numerical_design_rank": int(np.linalg.matrix_rank(x)), "columns": dimensions,
                         "structural_rank_upper_bound": 3 if family == "raw7" else 6,
                         "coefficients_dropped": False, "rank_is_float_diagnostic": True}
        for rate_text in plan["output_token_utility_rates"]:
            eta = F(rate_text)
            for method in plan["objectives"]:
                key = method + "/" + family + "/eta_" + rate_text.replace("/", "_")
                keys = []
                for lambda_text in plan["regularization_candidates"]:
                    regularization = float(F(lambda_text))
                    heads = {}
                    for head, action in (("stop", "initial"), ("refine", "refine")):
                        quality = np.asarray([float(F(row["quality"][action])) for row in training])
                        need(np.isfinite(quality).all() and ((0 <= quality) & (quality <= 1)).all(), "raw quality range")
                        tokens = np.asarray([row["refine_output_tokens"] if action == "refine" else 0 for row in training])
                        need(((0 <= tokens) & (tokens <= 64)).all(), "refinement token bound")
                        target = np.exp(float(eta) * tokens - quality) if method == "ndu" else quality - float(eta) * tokens
                        fitter = fit_log_moment if method == "ndu" else fit_expected_value
                        heads[head] = fitter(x, target, regularization)
                        need(len(heads[head]["weights"]) == dimensions, "fitted head dimension")
                    choices = [decide(row["features"][family], row["initial_output_tokens"], heads,
                                      family, method, float(eta), plan["token_budget"]) for row in calibration]
                    quality = [F(row["quality"][choice["action"]]) for row, choice in zip(calibration, choices)]
                    costs = [row["initial_output_tokens"] + (row["refine_output_tokens"] if choice["action"] == "refine" else 0)
                             for row, choice in zip(calibration, choices)]
                    candidate = key + "/lambda_" + lambda_text.replace("/", "_")
                    candidates[candidate] = {"feature_family": family, "feature_count": dimensions, "method": method,
                        "variant": "raw", "eta": rate_text, "regularization": lambda_text, "heads": heads,
                        "calibration_net_ce": ce(quality, costs, eta), "calibration_cost_includes_initial_tokens": True,
                        "calibration_decisions": [{"packet_index": row["packet_index"], **choice} for row, choice in zip(calibration, choices)]}
                    keys.append(candidate)
                optimum = max(Decimal(candidates[candidate]["calibration_net_ce"]) for candidate in keys)
                tied = [candidate for candidate in keys if optimum - Decimal(candidates[candidate]["calibration_net_ce"]) <= Decimal("1e-12")]
                chosen = max(tied, key=lambda candidate: F(candidates[candidate]["regularization"]))
                selected[key] = {"candidate": chosen, "regularization": candidates[chosen]["regularization"],
                                 "calibration_net_ce": candidates[chosen]["calibration_net_ce"], "within_tolerance_candidates": tied}
    need(len(candidates) == plan["candidate_count"] == 36 and len(selected) == plan["selected_family_count"] == 12, "complete predeclared comparison")
    return {"schema": "hepta.ndu.fitted-constrained-raw-critics.v1", "candidates": candidates, "selected": selected,
            "feature_design_diagnostics": ranks, "all_candidates_retained": True, "sealed_targets_read": False,
            "train_packet_indices": [row["packet_index"] for row in training],
            "calibration_packet_indices": [row["packet_index"] for row in calibration],
            "train_participants": sorted({row["participant_id"] for row in training}),
            "calibration_participants": sorted({row["participant_id"] for row in calibration}),
            "decoder_training_calls": 0, "normalized_scores_are_calibrated_semantic_posteriors": False,
            "regularization_selection_uses_test_targets": False, "numerical_diagnostics_are_strict_real_bounds": False}
