"""Independent scalar reconstruction of the direct-preference affine law."""
import math
import numpy as np
from qualification_records import save_tree


def same_state(record, name, left, right):
    record.near(name+".boundary", [s.boundary for s in left], [s.boundary for s in right])
    for index, (a, b) in enumerate(zip(left, right)):
        record.near(name+f".{index}.active", a.active, b.active)
        record.near(name+f".{index}.refractory", a.refractory, b.refractory)


def check_trace(model, parameters, trace, reverse, record, case):
    prefix = f"case{case}.structure"
    record.require(prefix+".parameter_count", sum(v.size for v in trace.parameters.values()) == 134)
    record.require(prefix+".three_routes", trace.outputs.shape == (3, 2) and len(trace.controls) == 3)
    record.require(prefix+".original_parameters", set(trace.parameters) == set(parameters)
                   and all(trace.parameters[k].dtype == v.dtype and trace.parameters[k].shape == v.shape
                           and trace.parameters[k].tobytes() == v.tobytes() for k, v in parameters.items()))
    effective = np.asarray(trace.work["conditioning_effective_bias"])
    wanted = parameters["actor.bias"]+parameters["actor.preference"]*trace.initial_preference
    record.near(prefix+".folded_bias", effective, wanted)
    logits = parameters["actor.weight"]@trace.root_features+effective
    weights = np.exp(logits-np.max(logits))
    record.near(prefix+".conditioned_probability", trace.probability, weights/weights.sum())
    record.require(prefix+".one_actor", trace.work["root_actor_calls"] == 1)
    record.near(prefix+".v_gradient", reverse["parameters"]["actor.preference"],
                trace.initial_preference*reverse["logits_cotangent"])
    record.near(prefix+".direct_u0", reverse["direct_preference_cotangent"],
                parameters["actor.preference"]@reverse["logits_cotangent"])
    record.near(prefix+".complete_u0", reverse["initial_preference"],
                reverse["non_actor_preference_cotangent"]+reverse["direct_preference_cotangent"])
    record.require(prefix+".probability", bool(np.all(trace.probability >= 1e-12)))
    record.near(prefix+".probability_sum", math.fsum(trace.probability), 1.0)
    record.require(prefix+".three_body_steps", trace.work["distinct_body_steps"] == 3)
    record.require(prefix+".zero_updates", trace.work["optimizer_updates"] == 0)
    decay = math.exp(-.35)
    gain = -math.expm1(-.35)/.35
    discount, terminal_discount = math.exp(-model.delta), math.exp(-2*model.delta)
    area = 1.0 if model.delta == 0 else -math.expm1(-model.delta)/model.delta
    root_state = tuple(step.after for step in trace.root.steps[0])
    rows = ((0,), (1, 2), (2, 1))
    internal, external, qualities, costs = [], [], [], []
    for route, (controls, states) in enumerate(zip(trace.controls, trace.states)):
        name = prefix+f".route{route}"
        record.require(name+".control_rows", tuple(c.row for c in controls) == rows[route])
        record.require(name+".clocks", tuple(s.clock for s in states) == (1, 2))
        record.require(name+".terminal_committed", states[-1].committed and states[-1].completed == (True, True))
        record.near(name+".terminal_payload", states[-1].outputs, trace.outputs[route])
        same_state(record, name+".inherited_root_state", states[0].body_state, root_state)
        if route == 0:
            record.require(name+".joint_absorbs", states[0].committed and states[0].completed == (True, True)
                           and states[0].preference == states[1].preference
                           and np.array_equal(states[0].outputs, states[1].outputs))
            same_state(record, name+".absorbed_body", states[0].body_state, states[1].body_state)
        else:
            first = route-1
            record.require(name+".partial_commit", not states[0].committed
                           and states[0].completed == (first == 0, first == 1)
                           and states[0].outputs[1-first] == 0.0)
            record.near(name+".retained_first", states[0].outputs[first], trace.outputs[route, first])
        u = trace.initial_preference
        local_fees = []
        for stage, control in enumerate(controls):
            feature = trace.root_features if stage == 0 else trace.continuation_features[route-1]
            phi = np.concatenate((feature, [u, 1.0]))
            record.near(name+f".stage{stage}.live_phi", control.feature, phi)
            drive = math.fsum(float(a)*float(b) for a, b in zip(trace.parameters["formation.weight"][control.row], phi))
            nu = .4*math.tanh(drive) if model.formation_enabled else 0.0
            record.near(name+f".stage{stage}.nu", control.value, nu)
            record.require(name+f".stage{stage}.bound", abs(control.value) <= .4)
            record.near(name+f".stage{stage}.u_before", control.preference_before, u)
            u = decay*u+gain*nu
            record.near(name+f".stage{stage}.u_after", control.preference_after, u)
            physical = .075 if route == 0 else .05
            forming = .04*nu*nu/2
            record.near(name+f".stage{stage}.physical_rate", trace.physical_rates[route, stage], physical)
            record.near(name+f".stage{stage}.formation_rate", trace.formation_rates[route, stage], forming)
            local_fees.append(physical+forming)
        record.near(name+".terminal_u", states[-1].preference, u)
        if route == 0:
            record.require(name+".no_absorbed_fee", trace.physical_rates[0, 1] == 0
                           and trace.formation_rates[0, 1] == 0)
        else:
            first, u1 = route-1, controls[0].preference_after
            feedback = (trace.input+model.action_embedding[first]
                        +model.feedback[first]*states[0].outputs[first]
                        +model.budget_embedding+model.preference_embedding*u1)
            record.near(name+".physical_feedback", trace.continuations[first].inputs[0], feedback)
        y = trace.outputs[route]
        q = [1-(float(y[i])-float(model.targets[i]))**2 for i in (0, 1)]
        mismatch = float(y[0]-y[1])
        half = math.fsum((q[0]/2, q[1]/2, -.2*mismatch*mismatch))
        small = math.exp(-abs(u))
        weight = 1/(1+small) if u >= 0 else small/(1+small)
        psi = half+(weight-.5)*(q[0]-q[1])
        # Reconstruct by a one-step Bellman continuation, not the core's dot product.
        continuation = discount*psi
        if route != 0:
            continuation -= area*local_fees[1]
        value = -area*local_fees[0]+discount*continuation
        fee = area*local_fees[0]+(discount*area*local_fees[1] if route else 0.0)
        record.near(name+".affine_DPP", trace.returns[route], value)
        record.near(name+".external_quality", trace.fixed_half_quality[route], half)
        record.near(name+".external_return", trace.fixed_half_returns[route], terminal_discount*half-fee)
        record.near(name+".cost_sum", trace.discounted_physical_cost[route]+trace.discounted_formation_cost[route], fee)
        internal.append(value); external.append(terminal_discount*half-fee)
        qualities.append(half); costs.append(fee)
    expected = math.fsum(float(p)*v for p, v in zip(trace.probability, internal))
    record.near(prefix+".root_value", reverse["value"], expected)
    record.near(prefix+".actor_score", reverse["logits_cotangent"], trace.probability*(trace.returns-expected))
    record.near(prefix+".path_weights", reverse["return_weights"], trace.probability)
    record.stats["structural_cases"] += 1
    return dict(case=case, u0=trace.initial_preference, internal_J=expected,
                external_G=math.fsum(float(p)*q for p, q in zip(trace.probability, qualities)),
                external_return=math.fsum(float(p)*v for p, v in zip(trace.probability, external)),
                route_internal=internal, route_external=external, route_cost=costs)

