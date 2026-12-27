"""Evaluate the loaded compact coefficients with scalar coordinate checks.

The common default compact graph supports a single typed event. We capture
the immutable base once and resolve the active head again for each event.
"""
import math

import numpy as np

from field_compact import require


def prepare(stored):
    families = tuple(tuple(map(float,row)) for row in stored.family_coefficients)
    s = stored.shared
    c = tuple(map(float,stored.crease))

    def field(i, values):
        require(isinstance(i,int) and not isinstance(i,bool) and 0 <= i < 7)
        x,y,u,b = map(float,values)
        require(-1 <= x <= 1 and -1 <= y <= 1 and 0 <= u <= 1 and 0 <= b <= 1)
        gain,tonic,cost,discount,shift = families[i]
        one = s["unit"]
        e = y-x
        v = one-b
        logit = s["belief_signal_gain"]*x+s["belief_target_gain"]*y
        if logit >= 0:
            p = one/(one+one*math.exp(-logit))
        else:
            a = math.exp(logit)
            p = one*a/(one+one*a)
        z = -(s["utility_error_cost_offset"]+cost)*e*e-s["utility_uncertainty_penalty"]*u-s["utility_budget_penalty"]*v
        absolute = c[4]*max(c[0]*x+c[1]*y,0)+c[5]*max(c[2]*x+c[3]*y,0)
        return (gain*e/(s["drive_denominator_bias"]+u)+tonic*x,
                s["boundary_uncertainty_gain"]*(u-s["boundary_uncertainty_center"])+s["boundary_budget_gain"]*v+s["boundary_target_gain"]*y+shift,
                p,e,x+s["forecast_gain"]*(one-u)*e,z,u,
                b/(s["budget_gate_offset"]+b)*(one-s["budget_gate_uncertainty"]*u),
                math.exp(-discount*(one+s["continuation_uncertainty"]*u))*(one-s["continuation_error_penalty"]*e*e),
                (one-u)*b+c[6]*absolute,s["learn_product_gain"]*u*b*(c[7]+absolute),
                z+b*p-s["action_uncertainty_penalty"]*u,
                math.tanh((one+s["communication_role_gain"]*i)*(x+y))*b,
                u+s["abstain_budget_gain"]*v+c[8]*absolute)

    def headed(i, values):
        numerical = field(i,values)
        result = stored.heads[i].astype(np.float64) @ np.asarray(numerical)
        require(np.isfinite(result).all())
        return result
    return field,headed
