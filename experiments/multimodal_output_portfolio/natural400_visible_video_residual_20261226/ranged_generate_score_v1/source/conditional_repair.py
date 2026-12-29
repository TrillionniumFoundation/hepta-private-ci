"""A fixed, falsifiable visible-only conditional-value model.

The two endpoint regimes in THEORY are exactly realizable examples. Between
them this affine CE model is an uncalibrated prospective hypothesis, not a
claim about the natural-data population. No hidden target enters this API.
"""
from fractions import Fraction
from hashlib import sha256
from video_residual import Geometry, validate_geometry, endpoint_discrepancy

PRICE = Fraction(1, 2000)
REPAIR_UNITS = 1
ROUTER_UNITS = 1
PHYSICAL_EDGE_UNITS = 18
MODE_NAMES = ("fixed_no_repair", "fixed_repair",
              "paid_router", "hepta_continuation")
EXPECTED_OWNER = "d891bc232a5294c4893e0bc287456efb90b9fe3f1de5fb9c35e45ffdff82f9d3"
MODEL_SCOPE = "declared_two_regime_CE_hypothesis_not_natural_calibration"
MODEL_DESCRIPTION = (
    "r=mean(abs(visible_first-visible_last))/255;"
    "CE_no=11/16+5*r/16;CE_repair=1-25*r/288;"
    "strict_positive_predicted_increment_after_own_incremental_fee;"
    "equality_stops;eta=4;no_fit;no_hidden_target")
MODEL_ID = sha256(MODEL_DESCRIPTION.encode("ascii")).hexdigest()

def conditional_values(visible):
    validate_geometry(visible)
    r = endpoint_discrepancy(visible)
    no_repair = Fraction(11, 16) + Fraction(5, 16) * r
    repair = Fraction(1) - Fraction(25, 288) * r
    return {"geometry_identity": visible.identity, "r": r,
            "gross_ce_no_model": no_repair,
            "gross_ce_repair_model": repair,
            "model_id": MODEL_ID, "model_scope": MODEL_SCOPE,
            "natural_conditional_law_validated": False}

def choose(visible, owner_identity, mode):
    if owner_identity != EXPECTED_OWNER:
        raise ValueError("Prospective policy is frozen to the declared complete owner")
    if mode not in MODE_NAMES:
        raise ValueError("One of the four frozen comparison arms")
    route = mode in ("paid_router", "hepta_continuation")
    physics = mode == "hepta_continuation"
    if route:
        values = conditional_values(visible)
        advantage = values["gross_ce_repair_model"] - values["gross_ce_no_model"]
        incremental = PRICE * (REPAIR_UNITS + (PHYSICAL_EDGE_UNITS if physics else 0))
    else:
        values = {"geometry_identity": None if visible is None else visible.identity,
                  "r": None, "gross_ce_no_model": None, "gross_ce_repair_model": None,
                  "model_id": None, "model_scope": "fixed_action_no_router_evaluation",
                  "natural_conditional_law_validated": False}
        advantage, incremental = None, None
    repair = mode == "fixed_repair" or (route and advantage > incremental)
    # Router charge is sunk and common to its stop/continue comparison.
    # Beating the free static bypass still requires paying that extra charge.
    return {**values, "mode": mode, "repair": bool(repair),
            "router_charged": bool(route),
            "physical_edge": bool(physics and repair),
            "incremental_fee_compared": incremental,
            "predicted_gross_ce_advantage": advantage,
            "selection_uses": "visible_geometry_and_frozen_conditional_model",
            "guaranteed_actual_improvement": False,
            "c0_optimal_action_claimed": False, "target_accesses": 0}

def extra_units(decision):
    if type(decision) is not dict or decision.get("mode") not in MODE_NAMES:
        raise ValueError("Exact frozen decision record")
    mode = decision["mode"]
    if (type(decision.get("repair")) is not bool
            or type(decision.get("physical_edge")) is not bool
            or type(decision.get("router_charged")) is not bool
            or decision["physical_edge"] !=
               (mode == "hepta_continuation" and decision["repair"])
            or decision["router_charged"] !=
               (mode in ("paid_router", "hepta_continuation"))
            or (mode == "fixed_no_repair" and decision["repair"])
            or (mode == "fixed_repair" and not decision["repair"])):
        raise ValueError("Decision fee/profile fields disagree")
    return ((ROUTER_UNITS if decision["router_charged"] else 0)
            + (REPAIR_UNITS if decision["repair"] else 0)
            + (PHYSICAL_EDGE_UNITS if decision["physical_edge"] else 0))
