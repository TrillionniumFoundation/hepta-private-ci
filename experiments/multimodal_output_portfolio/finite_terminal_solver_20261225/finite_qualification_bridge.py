"""Pinned terminal parity and both lawful input-derivative contracts."""
import numpy as np
from solver_problem import ETA, WorkPlan
from finite_solver import solve, cotangent, settle_emit
from solver_adjoint import finite_pullback
from joint_law_adapter import from_joint_law
from solver_reference import target_law, old_terminal, model, q
from finite_qualification_support import source_id, softmax, direction, check


def fixtures():
    rng = np.random.default_rng(202612283)
    observed = np.zeros((2, 64))
    observed[:, model.VISIBLE] = .15+.7*rng.random((2, 32))
    beta = np.array([[.55, .30, .15], [.20, .35, .45]])
    labels = np.array([[0, 4, 9], [0, 4, 9]], dtype=np.int64)
    images = .12+.76*rng.random((2, 3, 64))
    law = target_law.JointTargetLaw.bind(observed, beta, labels, images,
        source_id=source_id("general-complete-joint"), contract="general_score_snapshot")
    return rng, observed, law


def run_checks():
    rng, observed, law = fixtures()
    bridge = from_joint_law(observed, law)
    outputs = .3*rng.normal(size=(2, 42))
    _, probabilities = model.log_softmax(outputs[:, :10])
    initial_image = q.sigmoid(outputs[:, 10:])
    initial = np.broadcast_to(initial_image[:, None, :], (2, 10, 32)).copy()
    zero = solve(bridge.problem, WorkPlan(0, 100000, (0,)*10, price_per_unit=0.), initial)
    scores = np.log(probabilities)+ETA*zero.final.value
    tilt = softmax(scores)
    maximum = scores.max(axis=1)
    mixed_loss = (maximum+np.log(np.exp(scores-maximum[:, None]).sum(axis=1)))/ETA
    old = old_terminal.terminal(outputs, observed, law)
    old_output, old_copy, old_logits, old_images = old_terminal.pullback(old, np.ones(2))
    finite = finite_pullback(zero, cotangent(zero, tilt))
    new = bridge.pullback(finite)
    token_bar = (tilt-probabilities)/ETA
    image_bar = finite.initial.sum(axis=1)*q.sigmoid_derivative(outputs[:, 10:])
    new_output = np.concatenate((token_bar, image_bar), axis=1)
    parity = {"value": float(np.max(abs(mixed_loss+old.value))),
              "output": float(np.max(abs(new_output-old_output))),
              "copy_input": float(np.max(abs(new.partial_input-old_copy))),
              "law_logits": float(np.max(abs(new.law_logits-old_logits))),
              "support_images": float(np.max(abs(new.support_images-old_images)))}
    if max(parity.values()) > 3e-12:
        raise AssertionError(parity)
    plan = WorkPlan(4, 100000, (1,)*10, external_units=5)
    result = solve(bridge.problem, plan, initial)
    settlement = settle_emit(result, .003)
    gradient = finite_pullback(result, settlement.cotangent)
    bars = bridge.pullback(gradient)
    rows = []

    def evaluate_snapshot(new_observed, beta, images):
        other = target_law.JointTargetLaw.bind(new_observed, beta, law.labels, images,
            source_id=law.law_source_id, contract="general_score_snapshot")
        new_bridge = from_joint_law(new_observed, other)
        executed = solve(new_bridge.problem, plan, initial)
        if not np.array_equal(executed.selected, result.selected):
            raise AssertionError("A fixed snapshot direction crossed a token-choice boundary")
        return settle_emit(executed, .003).root_loss

    for group in ("observed", "law_logits", "support_images"):
        source = bars.partial_input if group == "observed" else getattr(bars, group)
        for index in range(2):
            d = direction(rng, source.shape)
            if group == "observed":
                d[:, model.MISSING] = 0.
                d /= np.linalg.norm(d)
                fn = lambda h, d=d: evaluate_snapshot(observed+h*d, law.probabilities, law.images)
            elif group == "law_logits":
                fn = lambda h, d=d: evaluate_snapshot(observed, softmax(np.log(law.probabilities)+h*d), law.images)
            else:
                fn = lambda h, d=d: evaluate_snapshot(observed, law.probabilities, law.images+h*d)
            check(rows, f"bridge_snapshot_{group}_{index}", float(np.sum(source*d)), fn)
    weight = np.zeros((64, 3))
    weight[np.flatnonzero(model.VISIBLE)[:3]] = np.array([[.8, -.4, .2], [-.2, .6, -.1], [.1, -.3, .7]])
    templates = np.array([.15, .5, .85])[:, None]+.025*np.sin(np.arange(32)[None, :]+np.arange(3)[:, None])
    provider = target_law.FrozenAffineLawMap(weight, np.array([-.2, .1, .3]), np.array([0, 4, 9]), templates)
    mapped_law = provider.bind(observed)
    mapped = from_joint_law(observed, mapped_law)
    mapped_result = solve(mapped.problem, plan, initial)
    mapped_settlement = settle_emit(mapped_result, .003)
    mapped_gradient = finite_pullback(mapped_result, mapped_settlement.cotangent)
    mapped_bars = mapped.pullback(mapped_gradient)
    total = mapped.total_input(mapped_bars, provider)

    def total_score(value):
        new_bridge = from_joint_law(value, provider.bind(value))
        executed = solve(new_bridge.problem, plan, initial)
        if not np.array_equal(executed.selected, mapped_result.selected):
            raise AssertionError("A fixed law-map direction crossed a token-choice boundary")
        return settle_emit(executed, .003).root_loss

    for index in range(2):
        d = direction(rng, total.shape)
        d[:, model.MISSING] = 0.
        d /= np.linalg.norm(d)
        check(rows, f"bridge_map_total_input_{index}", float(np.sum(total*d)),
              lambda h, d=d: total_score(observed+h*d))
    omitted = float(np.linalg.norm(total-mapped_bars.partial_input))
    if omitted < 1e-5 or np.any(mapped_bars.partial_input != 0):
        raise AssertionError("The completion-law example must expose the omitted probability-map chain")
    return {"comparisons": rows, "fixed_snapshot_comparisons": 12, "frozen_map_total_input_comparisons": 4,
            "pinned_stochastic_token_terminal_parity": parity,
            "snapshot_selected_tokens": result.selected.tolist(),
            "mapped_selected_tokens": mapped_result.selected.tolist(),
            "negative_omitted_frozen_law_input_norm": omitted,
            "general_score_fixture_is_not_a_completion_posterior": True,
            "completion_law_copies_only_actually_visible_pixels": True,
            "declared_law_was_not_fit_to_any_realized_target": True}, {
                "observed": observed, "probabilities": law.probabilities, "labels": law.labels,
                "support_images": law.images, "initial": initial, "mixed_logits": outputs,
                "mapped_total_input_bar": total, "snapshot_partial_input_bar": bars.partial_input}
