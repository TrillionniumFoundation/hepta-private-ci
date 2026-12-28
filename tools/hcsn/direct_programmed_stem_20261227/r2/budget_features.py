"""Typed budget features and a feasible Q24 action for canonical Cell heads."""
from dataclasses import replace
from fractions import Fraction
import math
import numpy as np
from .knowledge.budget import budget_policies as bp

Q = 1 << 24
QUANTIZED_ROOT_ORDER = ("stop", "hold", "emit")


def action_profile(profile):
    """Future costs use exactly the coordinates admitted by the Q24 interface."""
    return tuple(round(profile[k]*Q)/Q for k in ("duration", "power", "resource"))


def valid_spent(value):
    if type(value) is not dict:
        raise ValueError("the durable spent ledger requires exact rational storage")
    result = bp.exact(value)
    if bp.rational_payload(result) != value or not 0 <= result <= 2048:
        raise ValueError("invalid canonical spent ledger")
    return result


def add_cost(spent, cost):
    if type(cost) is not float or not math.isfinite(cost) or cost < 0:
        raise ValueError("observed cost must be finite and nonnegative")
    return bp.rational_payload(valid_spent(spent)+Fraction.from_float(cost))


def features(session, policies, spent_exact, last_cost, budget, profile_mismatches, max_events):
    spent = valid_spent(spent_exact)
    remaining = bp.exact(0 if budget is None else budget)-spent
    # This query view selects one depth from the immutable 0..3 artifact.
    # It is never serialized as a different weight artifact.
    depth = min(policies.horizon, max_events-session.revision)
    if depth < 0:
        raise ValueError("event bound exceeded")
    query = replace(policies, horizon=depth)
    decision = query.evaluate(session.posterior, remaining)
    roots = decision["root_scores"]
    scaled = {name: (-2. if roots[name] is None else roots[name]/4) for name in bp.ACTIONS}
    scaled["stop"] = 0.  # Recovery does not declare overspent history feasible.
    q_scores = {name:int(round(scaled[name]*Q)) for name in bp.ACTIONS}
    chosen = max(QUANTIZED_ROOT_ORDER,key=lambda name:q_scores[name])
    p = np.asarray(session.posterior)
    level = policies.levels[depth]
    if remaining < 0:
        index, q_value, q_cost = 0, 0., Fraction(0)
    else:
        candidates = [i for i,c in enumerate(level.costs)
                      if c <= remaining and int(level.actions[i]) == bp.ACTIONS.index(chosen)]
        if not candidates:
            raise ValueError("quantized head selected an infeasible root")
        all_scores = level.alpha @ p
        index = candidates[int(np.argmax(all_scores[candidates]))]
        q_value, q_cost = float(all_scores[index]), level.costs[index]
    regret = decision["value"]-q_value
    if not -1e-12 <= regret <= 4/Q+1e-12:
        raise ValueError("Q24 root regret exceeds the nearest-rounding bound")
    values = [float(p[1]),session.predict("hold")["endpoint_ready"],
              session.predict("emit")["endpoint_ready"],scaled["hold"],scaled["emit"],
              decision["value"]/4,last_cost/4,float(remaining)/256,0.]
    if any(not math.isfinite(v) or not -8 <= v <= 8 for v in values):
        raise ValueError("budget features exceed canonical Q24 range")
    ordered = sorted((v for v in roots.values() if v is not None),reverse=True)
    ambiguous = len(ordered)>1 and ordered[0]-ordered[1] <= 4/Q
    return dict(feature_vector_q24=[int(round(v*Q)) for v in values],decoded_features=values,
        selected_action=decision["action"],selected_action_q24=chosen,root_values=roots,
        q24_action_ambiguous=ambiguous,q24_utility_regret=regret,q24_utility_regret_bound=4/Q,
        budget_decision=decision,quantized_policy=dict(action=chosen,policy_index=index,
            value=q_value,max_cost_exact=bp.rational_payload(q_cost),plan=query.plan(index),
            feasible=remaining>=0),posterior=list(session.posterior),
        spent_utility=float(spent),spent_utility_exact=bp.rational_payload(spent),
        budget_margin=float(remaining),remaining_budget_exact=bp.rational_payload(remaining),
        observed_cost=last_cost,internal_time=session.internal_time,event_count=session.revision,
        profile_mismatches=profile_mismatches,planning_horizon=depth,
        future_cost_contract="declared Q24 action profiles; past realized costs are retained exactly",
        advisory=True,effect_authority="none")
