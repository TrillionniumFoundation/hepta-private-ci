"""Five-vertex away-step Frank-Wolfe; no finite-iteration convergence promise."""
from fractions import Fraction
import math
import sys
import time
from .common import Work, exact_feasibility
from .model import reduced
from .profile import Profile

OUTER_LIMIT = 256
LINE_STEPS = 40
EVALUATION_LIMIT = 1+OUTER_LIMIT*(LINE_STEPS+2)
GAMMA_TOLERANCE = 1e-8
JOIN_TOLERANCE = 5e-11
NEGATIVE_GAP_TOLERANCE = 1e-12
MASS_TOLERANCE = 128*sys.float_info.epsilon


def close_weights(raw, drop=None):
    """Recorded F64 mass closure; not an exact line-search or interval certificate."""
    before = list(raw)
    if len(raw) != 5 or not all(math.isfinite(v) for v in raw):
        raise ArithmeticError("nonfinite barycentric weights")
    drop_adjustment = 0.0
    if drop is not None:
        if abs(raw[drop]) > MASS_TOLERANCE:
            raise ArithmeticError("drop endpoint residual exceeds fixed bound")
        drop_adjustment = -raw[drop]
        raw[drop] = 0.0
    if min(raw) < 0 or abs(math.fsum(raw)-1) > MASS_TOLERANCE:
        raise ArithmeticError("negative weight or excessive mass drift")
    anchor = max(range(5), key=lambda i: (raw[i], -i))
    exact_anchor = 1-sum((Fraction(raw[i]) for i in range(5) if i != anchor), Fraction())
    if exact_anchor < 0:
        raise ArithmeticError("mass closure requires a negative anchor")
    replacement = float(exact_anchor)
    if Fraction(replacement) > exact_anchor:
        replacement = math.nextafter(replacement, 0.0)
    correction = replacement-raw[anchor]
    if abs(correction) > MASS_TOLERANCE:
        raise ArithmeticError("mass closure correction exceeds fixed bound")
    raw[anchor] = replacement
    deficit = 1-sum((Fraction(v) for v in raw), Fraction())
    if deficit < 0 or float(deficit) > MASS_TOLERANCE or min(raw) < 0:
        raise ArithmeticError("dyadic simplex closure failed")
    return raw, {"raw_weights": before, "anchor": anchor, "anchor_delta": correction,
                 "drop_index": drop, "drop_delta": drop_adjustment,
                 "remaining_exact_mass_deficit": str(deficit),
                 "maximum_allowed_adjustment": MASS_TOLERANCE}


def compact(row):
    return {key: row[key] for key in ("early", "value", "activity", "late_amounts",
            "gamma_full", "gamma_simplex", "gamma_difference", "reduced_gradient",
            "initial_gradient", "feasibility", "weighted_row_gaps_observed",
            "gap_decomposition_error", "inner_value_gap_bound_observed")}


def final_gate(row):
    exact = exact_feasibility(row["policy"])
    gaps = row["weighted_row_gaps_observed"]
    checks = {"dyadic_policy_feasible": exact["dyadic_feasible"],
              "observed_policy_feasible": row["feasibility"]["observed_feasible"],
              "full_twenty_dimensional_gap": -NEGATIVE_GAP_TOLERANCE <= row["gamma_full"] <= GAMMA_TOLERANCE,
              "full_minus_proxy_matches_row_gaps": abs(row["gap_decomposition_error"]) <= JOIN_TOLERANCE,
              "proxy_close_to_full": abs(row["gamma_difference"]) <= JOIN_TOLERANCE,
              "late_actual_row_gaps": min(gaps) >= -NEGATIVE_GAP_TOLERANCE and max(gaps) <= JOIN_TOLERANCE,
              "nonpositive_layers": max(row["deadline"]+row["late"]+[row["value"]]) <= 1e-12}
    return {"accepted": all(checks.values()), "checks": checks, "exact_feasibility": exact,
            "formal_optimality_certificate": False, "inexact_inner_oracle": True}


def solve(profile, deadline=None):
    if not isinstance(profile, Profile):
        raise TypeError("validated multi-target initial-state Profile required")
    started = time.monotonic()
    work = Work(EVALUATION_LIMIT, deadline)
    state = {"schema": "ndu.multi-target-initial-afw.v1", "profile": profile.binding(),
             "complete": False, "status": "Running", "first_error": None,
             "trace": [], "current_line": None, "declared_initial_state": list(profile.initial), "final": None,
             "outer_updates": 0, "fw_steps": 0, "away_steps": 0, "drop_steps": 0,
             "line_bisections": 0, "formal_error_enclosure": False,
             "numerical_scope": "F64 continuous model with explicit bounded mass closure"}
    weights = [1.0, 0.0, 0.0, 0.0, 0.0]
    try:
        current = reduced(profile, weights[1:], work)
        state["trace"].append({"outer": 0, "weights": list(weights), "point": compact(current)})
        for outer in range(OUTER_LIMIT+1):
            state["final"], state["final_gate"] = current, final_gate(current)
            if state["final_gate"]["accepted"]:
                state["status"], state["complete"] = "ObservedGapAccepted", True
                break
            if outer == OUTER_LIMIT:
                state["status"] = "IterationLimit"
                state["first_error"] = {"type": "IterationLimit", "limit": OUTER_LIMIT}
                break
            scores = [0.0]+current["reduced_gradient"]
            dot = math.fsum(current["early"][i]*scores[i+1] for i in range(4))
            forward = max(range(5), key=lambda i: (scores[i], -i))
            active = [i for i in range(5) if weights[i] > 0]
            away = min(active, key=lambda i: (scores[i], i))
            forward_gain, away_gain = scores[forward]-dot, dot-scores[away]
            use_away = len(active) > 1 and away_gain > forward_gain
            chosen = away if use_away else forward
            vertex = [float(i+1 == chosen) for i in range(4)]
            direction = [(current["early"][i]-vertex[i]) if use_away
                         else (vertex[i]-current["early"][i]) for i in range(4)]
            maximum = weights[away]/(1-weights[away]) if use_away else 1.0
            initial_derivative = math.fsum(scores[i+1]*direction[i] for i in range(4))
            if not math.isfinite(maximum) or maximum <= 0 or initial_derivative <= 0:
                raise ArithmeticError("no positive admissible AFW direction before full-gap acceptance")
            line = {"outer": outer+1, "kind": "away" if use_away else "FW", "vertex": chosen,
                    "maximum_step": maximum, "forward_gain": forward_gain, "away_gain": away_gain,
                    "initial_derivative": initial_derivative, "queries": [], "current_query": None}
            state["current_line"] = line

            def evaluate_step(step):
                line["current_query"] = {"step": step}
                if use_away and step == maximum:
                    raw = [0.0 if i == chosen else weights[i]/(1-weights[chosen]) for i in range(5)]
                    line["current_query"]["endpoint_form"] = "survivors_divide_one_minus_active"
                else:
                    raw = [value*(1+step if use_away else 1-step) for value in weights]
                    raw[chosen] += -step if use_away else step
                new_weights, closure = close_weights(raw, chosen if use_away and step == maximum else None)
                line["current_query"]["closure"] = closure
                point = reduced(profile, new_weights[1:], work)
                derivative = math.fsum(point["reduced_gradient"][i]*direction[i] for i in range(4))
                if not math.isfinite(derivative):
                    raise ArithmeticError("nonfinite line derivative")
                line["queries"].append({"step": step, "value": point["value"],
                                        "derivative": derivative, "gamma_full": point["gamma_full"],
                                        "closure": closure, "early": point["early"]})
                line["current_query"] = None
                return new_weights, point, derivative

            picked_weights, picked, derivative = evaluate_step(maximum)
            if derivative < 0:
                low, high = 0.0, maximum
                for _ in range(LINE_STEPS):
                    middle = low+(high-low)/2
                    if not low < middle < high:
                        raise ArithmeticError("line bracket floating stagnation")
                    trial_weights, trial, derivative = evaluate_step(middle)
                    if derivative > 0:
                        low = middle
                    else:
                        high = middle
                    state["line_bisections"] += 1
                picked_weights, picked, derivative = evaluate_step(low+(high-low)/2)
                line["observed_bracket"] = [low, high]
            else:
                line["observed_bracket"] = [maximum, maximum]
            line["selected_early"] = picked["early"]
            line["selected_value"] = picked["value"]
            if picked["early"] == current["early"]:
                raise ArithmeticError("FloatingStagnation before full-gap acceptance")
            if picked["value"] < current["value"]-5e-12:
                raise ArithmeticError("observed AFW decrease beyond frozen tolerance")
            weights, current = picked_weights, picked
            state["outer_updates"] += 1
            state["away_steps" if use_away else "fw_steps"] += 1
            if use_away and weights[chosen] == 0:
                state["drop_steps"] += 1
            state["trace"].append({"outer": outer+1, "weights": list(weights),
                                   "point": compact(current), "line": line})
            state["current_line"] = None
        return state
    except BaseException as error:
        state["status"] = "NumericalFailure"
        state["first_error"] = {"type": type(error).__name__, "message": str(error),
                                "diagnostics": getattr(error, "diagnostics", None)}
        return state
    finally:
        state["counts"] = dict(work.state)
        state["wall_seconds"] = time.monotonic()-started
        state["weights"] = list(weights)
