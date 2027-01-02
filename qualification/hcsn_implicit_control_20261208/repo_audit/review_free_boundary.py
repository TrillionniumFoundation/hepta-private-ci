"""Independent QVI boundary review using fixed-policy resolvents and slopes."""
from dataclasses import replace
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "math_work/new_free_boundary/model.py"
spec = importlib.util.spec_from_file_location("_new_reset_boundary_review", SOURCE)
model = importlib.util.module_from_spec(spec)
import sys
sys.modules[spec.name] = model
spec.loader.exec_module(model)


def policy_value(x, b, p):
    # No Lambert W and no optimized-value formula. Solve the killed-process
    # first-cycle reward and close the renewal relation for arbitrary b.
    roots = np.roots([.5*p.volatility**2, -p.drift, -p.discount])
    k = float(max(roots))
    def cycle(y):
        if y <= b:
            return 1., 0.
        h = np.exp(-k*(y-b))
        reward = p.reward_slope/p.discount * (y+p.drift/p.discount-h*(b+p.drift/p.discount))
        return h, reward
    hx, rx = cycle(x)
    ha, ra = cycle(p.reset_level)
    delta = np.exp(-p.discount*p.delay)
    denominator = 1.-delta*ha
    if denominator <= 0:
        return -np.inf
    intervention = (-p.reset_cost+delta*ra)/denominator
    return rx+hx*intervention


def main():
    base = model.Contract()
    solution = model.Solution(base)
    boundary_transition_a = -base.discount*base.reset_cost/(base.reward_slope*solution.one_minus_wait_discount)-solution.offset
    contracts = [base, replace(base, drift=.8), replace(base, drift=-2.),
                 replace(base, delay=0.), replace(base, delay=0., reset_cost=1e-8),
                 replace(base, reset_level=-10.), replace(base, reset_level=boundary_transition_a),
                 replace(base, delay=.4, reset_level=-5., reward_slope=2.)]
    rows = []
    for p in contracts:
        s = model.Solution(p)
        b = s.boundary
        x = max(p.reset_level+2., b+3.)
        value = float(s.evaluate(x)["value"])
        fixed_policy = policy_value(x,b,p)
        assert abs(value-fixed_policy) < 1e-8
        upper = min(b+2., p.reset_level-1e-12) if p.delay == 0. else b+2.
        optimum = minimize_scalar(lambda trial: -policy_value(x,trial,p), bounds=(b-2.,upper),
                                  method="bounded", options={"xatol":1e-11})
        maximum_policy_gain = float(-optimum.fun-value)
        assert maximum_policy_gain < 1e-8
        state = s.evaluate(b+np.array([-1.,-.1,0.,.1,1.]))
        residual = state["qvi_continuation_residual"]
        assert np.max(residual) < 1e-10
        assert np.max(abs(residual[3:])) < 1e-10
        h = 1e-6
        left = s.evaluate(b-h)
        edge = s.evaluate(b)
        right = s.evaluate(b+h)
        value_left_slope = float((edge["value"]-left["value"])/h)
        value_right_slope = float((right["value"]-edge["value"])/h)
        event_left_slope = float((edge["discounted_events"]-left["discounted_events"])/h)
        event_right_slope = float((right["discounted_events"]-edge["discounted_events"])/h)
        event_right_limit = -s.kappa/s.renewal_denominator
        assert value_left_slope == 0. and event_left_slope == 0.
        assert abs(value_right_slope) < 5e-5
        assert abs(event_right_slope-event_right_limit) / max(1.,abs(event_right_limit)) < 2e-5
        compiled_cost = s.cost_for_boundary(b)
        assert abs(compiled_cost-p.reset_cost) < 1e-10
        derivatives = {}
        for name, target in [("reset_cost", s.boundary_cost_derivative),
                             ("reset_level", s.boundary_reset_level_derivative),
                             ("reward_slope", s.boundary_reward_slope_derivative)]:
            delta = 1e-6*max(1.,abs(getattr(p,name)))
            delta = min(delta,1e-3*getattr(p,name)) if name != "reset_level" else delta
            steps = []
            for fraction in (1., .1, .01):
                step = delta*fraction
                lo = model.Solution(replace(p, **{name:getattr(p,name)-step})).boundary
                hi = model.Solution(replace(p, **{name:getattr(p,name)+step})).boundary
                fd = (hi-lo)/(2*step)
                steps.append(dict(step=step, finite_difference=fd,
                                  scaled_error=abs(fd-target)/max(1.,abs(target))))
            derivatives[name] = dict(analytic=target, steps=steps)
        rows.append(dict(contract=p.__dict__, regime=s.regime, boundary=b,
                         fixed_policy_value_error=abs(value-fixed_policy),
                         optimized_competing_policy_gain=maximum_policy_gain,
                         optimized_policy_boundary_error=abs(float(optimum.x)-b),
                         qvi_max_continuation_residual=float(residual.max()),
                         value_left_slope=value_left_slope,value_right_slope=value_right_slope,
                         event_left_slope=event_left_slope,event_right_slope=event_right_slope,
                         event_right_derivative_limit=event_right_limit,
                         inverse_cost_error=abs(compiled_cost-p.reset_cost), derivatives=derivatives))
    report = dict(scope="Independent fixed-policy pricing, local policy maximization, QVI, slope and boundary derivative review",
                  contract_count=len(rows), rows=rows,
                  max_fixed_policy_value_error=max(r["fixed_policy_value_error"] for r in rows),
                  max_competing_policy_gain=max(r["optimized_competing_policy_gain"] for r in rows),
                  event_channel_not_smooth_at_boundary=True,
                  source_sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (SOURCE,Path(__file__))})
    (HERE/"FREE_BOUNDARY_REVIEW.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k not in ("rows","source_sha256")},indent=2))


if __name__ == "__main__":
    main()
