"""Prespecified omitted-gradient controls and a tiny synthetic descent check."""
import numpy as np
import controlled_qvi as model
from controlled_adjoint import gradients, loss_and_grad, gradient_step
from controlled_objective import evaluate
from qualification_support import zero_direction, directional, loss, contraction


def omitted_chain_checks(parameters, observed, labels, targets, mean):
    isolated = {name: value.copy() for name, value in parameters.items()}
    isolated["head_w"].fill(0.)
    isolated["actor_w"].fill(0.)
    isolated["actor_w"][0] = [.8, -.4, -.4]
    isolated["actor_w"][4] = [.6, -.3, -.3]
    isolated["actor_w"][8] = [.9, -.45, -.45]
    isolated["actor_b"][:] = [.05, -.02, .03]
    tree = model.forward(isolated, observed, mean)
    objective = evaluate(tree, labels, targets)
    full, _, diagnostics = gradients(tree, objective)
    omitted = {name: gradients(tree, objective, ablation=name)[0]
               for name in ("omit_score", "omit_actor_state")}
    if diagnostics["decoder_readout_norm"] != 0 or diagnostics["actor_input_norm"] == 0:
        raise AssertionError("actor-only isolation did not remove the decoder state path")
    cases = []
    for name, group, index, omission in (
            ("actor_score", "actor_b", 0, "omit_score"),
            ("actor_to_state", "body", 72, "omit_actor_state"),
            ("actor_to_input", "encoder_b", 0, "omit_actor_state")):
        direction = zero_direction(isolated)
        direction[group][index] = 1
        checks = directional(isolated, direction, full, observed, labels, targets, mean, name)
        wrong = contraction(omitted[omission], direction)
        for row in checks:
            difference = abs(row["central"]-wrong)
            if (row["scaled_error"] > 2e-6 or abs(row["central"]) <= 1e-7
                    or difference <= max(1e-7, 100*abs(row["central"]-row["analytic"]))):
                raise AssertionError(f"omitted {name} was not exposed")
            row.update(omitted_analytic=wrong, omitted_absolute_error=difference,
                       omission=omission, omission_detected=True)
        cases.extend(checks)
    # Actor features cannot transmit state gradients when their weights are zero.
    decoder = {name: value.copy() for name, value in parameters.items()}
    decoder["actor_w"].fill(0.)
    decoder["head_w"].fill(0.)
    decoder["head_w"][0, 10:] = .4
    image_targets = targets.copy()
    image_targets[:, model.MISSING] = .1
    d_tree = model.forward(decoder, observed, mean)
    d_objective = evaluate(d_tree, labels, image_targets)
    d_gradient, _, d_diagnostics = gradients(d_tree, d_objective)
    if d_diagnostics["actor_input_norm"] != 0 or d_diagnostics["decoder_readout_norm"] == 0:
        raise AssertionError("decoder-only isolation failed")
    direction = zero_direction(decoder)
    direction["body"][72] = 1
    decoder_checks = directional(decoder, direction, d_gradient, observed, labels, image_targets,
                                  mean, "decoder_to_true_state")
    if any(c["scaled_error"] > 2e-6 or abs(c["central"]) <= 1e-7 for c in decoder_checks):
        raise AssertionError("decoder reward-to-state chain was not exercised")
    return {"omission_checks": cases, "decoder_only_checks": decoder_checks,
            "actor_only_diagnostics": diagnostics, "decoder_only_diagnostics": d_diagnostics}


def synthetic_descent(parameters, observed, labels, targets, mean):
    """Three updates of this artificial cohort only; every trial is retained."""
    current = {name: value.copy() for name, value in parameters.items()}
    fixed_bias = current["body"][68:76].copy()
    records = []
    for update in range(3):
        before, gradient, _, _ = loss_and_grad(current, observed, labels, targets, mean)
        trials = []
        accepted = None
        for exponent in range(11):
            rate = 2.**(-exponent)
            candidate = gradient_step(current, gradient, rate)
            direction = {name: candidate[name]-value for name, value in current.items()}
            slope = contraction(gradient, direction)
            after = loss(candidate, observed, labels, targets, mean)
            admit = slope < 0 and after <= before+1e-4*slope
            trials.append({"step_size": rate, "loss": after, "directional_slope": slope,
                           "accepted": admit})
            if admit:
                accepted = candidate
                break
        if accepted is None:
            raise AssertionError("no prespecified synthetic descent step was accepted")
        if not np.array_equal(accepted["body"][68:76], fixed_bias):
            raise AssertionError("redundant base initial bias was updated")
        records.append({"update": update+1, "loss_before": before, "trials": trials,
                        "loss_after": trials[-1]["loss"]})
        current = accepted
    return current, {"synthetic_only": True, "cohort": len(observed), "updates": records,
                     "fixed_base_initial_bias": True, "generalization_claim": False}
