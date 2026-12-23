"""Complete analytic VJP of the finite affine formation portfolio.

The underlying HCSN VJP differentiates its discrete model and mathematical
equilibrium at the converged state, not floating-point solver branches.
"""
import math
import numpy as np


def reverse_affine(model, trace):
    if trace.owner is not model or trace.configuration != model.configuration():
        raise ValueError("trace belongs to another portfolio or changed configuration")
    p, probability = trace.parameters, trace.probability
    value = float(probability@trace.returns)
    # This is affine expectation. No CE denominator, exponential return tilt,
    # derivative of a discrete action index, or learned baseline is introduced.
    logits_bar = probability*(trace.returns-value)
    gradients = {k: np.zeros_like(v) for k, v in p.items()}
    gradients["actor.weight"] = np.outer(logits_bar, trace.root_features)
    gradients["actor.bias"] = np.array(logits_bar, copy=True)
    root_bar = p["actor.weight"].T@logits_bar
    input_bar, u0_bar = np.zeros(5), 0.0
    terminal = [dict(boundary=0., active=np.zeros(c.bins), refractory=np.zeros(c.ages))
                for c in model.body.cells]
    work = dict(population_adjoint_solves=0, controller_adjoint_solves=0)
    control_bars = [[], [], []]
    feedback_bars = np.zeros(2)

    def add_body(result):
        for name, derivative in result["parameters"].items():
            gradients["body."+name] += derivative
        for name in work:
            work[name] += result["work"][name]

    def add_readout(modality, feature, cotangent):
        gradients["readout.weight"][modality] += cotangent*feature
        gradients["readout.bias"][modality] += cotangent
        return cotangent*p["readout.weight"][modality]

    def add_formation(control, cotangent):
        if not control.enabled:
            return np.zeros(6), 0.0
        drive_bar = cotangent*model.maximum*(1-control.tanh_drive**2)
        gradients["formation.weight"][control.row] += drive_bar*control.feature
        row = p["formation.weight"][control.row]
        return drive_bar*row[:6], float(drive_bar*row[6])

    joint_scale = probability[0]*model.terminal_discount
    joint_output_bar = joint_scale*trace.output_partials[0]
    for modality in (0, 1):
        root_bar += add_readout(modality, trace.root_features, joint_output_bar[modality])
    # Joint commits at t=1. Its u is frozen until T=2, so no extra decay factor.
    joint_u1_bar = float(joint_scale*trace.preference_partials[0])
    joint_control = trace.controls[0][0]
    joint_nu_bar = (model.gain*joint_u1_bar-probability[0]*model.interval_discount
                    *model.formation_price*joint_control.value)
    feature_bar, preference_bar = add_formation(joint_control, joint_nu_bar)
    root_bar += feature_bar
    u0_bar += model.decay*joint_u1_bar+preference_bar
    control_bars[0].append(float(joint_nu_bar))

    for first in (0, 1):
        leaf, missing = first+1, 1-first
        first_control, second_control = trace.controls[leaf]
        terminal_scale = probability[leaf]*model.terminal_discount
        output_bar = terminal_scale*trace.output_partials[leaf]
        u2_bar = float(terminal_scale*trace.preference_partials[leaf])
        second_nu_bar = (model.gain*u2_bar-probability[leaf]*model.one_discount
                         *model.interval_discount*model.formation_price*second_control.value)
        # nu1 uses the live after-feature AND inherited u1. Its fee derivative
        # travels through both paths just as its terminal derivative does.
        formation_feature_bar, preference_bar = add_formation(second_control, second_nu_bar)
        after_bar = add_readout(missing, trace.continuation_features[first], output_bar[missing])
        after_bar += formation_feature_bar
        u1_bar = model.decay*u2_bar+preference_bar
        result = model.body.vjp(trace.continuations[first],
                                observations=after_bar.reshape(1, 3, 2))
        add_body(result)
        next_input_bar = result["inputs"][0]
        input_bar += next_input_bar
        feedback_bars[first] = float(next_input_bar@model.preference_embedding)
        u1_bar += feedback_bars[first]
        first_output_bar = output_bar[first]+float(next_input_bar@model.feedback[first])
        root_bar += add_readout(first, trace.root_features, first_output_bar)
        first_nu_bar = (model.gain*u1_bar-probability[leaf]*model.interval_discount
                        *model.formation_price*first_control.value)
        feature_bar, preference_bar = add_formation(first_control, first_nu_bar)
        root_bar += feature_bar
        u0_bar += model.decay*u1_bar+preference_bar
        control_bars[leaf].extend((float(first_nu_bar), float(second_nu_bar)))
        # Both sequential branches share the physical root state. Sum their
        # incoming state cotangents before reversing that root exactly once.
        for total, seed in zip(terminal, result["initial"]):
            total["boundary"] += seed.boundary
            total["active"] += seed.active
            total["refractory"] += seed.refractory

    state_class = type(model.initial[0])
    terminal_seed = tuple(state_class(q["boundary"], q["active"], q["refractory"])
                          for q in terminal)
    result = model.body.vjp(trace.root, observations=root_bar.reshape(1, 3, 2),
                            terminal=terminal_seed)
    add_body(result)
    input_bar += result["inputs"][0]
    scalars = (value, u0_bar, *[v for route in control_bars for v in route])
    arrays = [input_bar, logits_bar, feedback_bars, *gradients.values()]
    arrays += [a for state in result["initial"] for a in (state.active, state.refractory)]
    if (not all(math.isfinite(v) for v in scalars)
            or any(not np.isfinite(a).all() for a in arrays)
            or any(not math.isfinite(s.boundary) for s in result["initial"])):
        raise ArithmeticError("nonfinite complete formation VJP")
    return dict(value=value, parameters=gradients, encoded_input=input_bar,
                initial_preference=float(u0_bar), initial_state=result["initial"],
                return_weights=np.array(probability, copy=True), logits_cotangent=logits_bar,
                formation_cotangents=tuple(tuple(v) for v in control_bars),
                preference_feedback_cotangents=feedback_bars,
                fixed_half_quality=float(probability@trace.fixed_half_quality),
                fixed_half_return=float(probability@trace.fixed_half_returns), work=work)
