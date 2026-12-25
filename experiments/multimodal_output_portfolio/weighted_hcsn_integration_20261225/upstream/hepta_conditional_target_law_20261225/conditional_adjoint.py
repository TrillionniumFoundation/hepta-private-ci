"""Complete QVI/shared-actor VJP with per-node tilted target and copy credits."""
from dataclasses import dataclass
import numpy as np
import conditional_core as core
from conditional_dependencies import kernel, model, q
from conditional_terminal import pullback
from target_law import FrozenAffineLawMap


@dataclass
class LawCotangents:
    tree: object
    law: object
    logits: np.ndarray
    images: np.ndarray
    conditional_input: object = None


def gradients(tree, objective, *, use_prior=False):
    if getattr(tree, "profile", None) != core.PROFILE or objective.tree is not tree:
        raise ValueError("exact conditional physical tree identity is required")
    law = tree.target_law.validate_for(tree.observed)
    p, n = tree.parameters, len(tree.observed)
    result = {k: np.zeros_like(v) for k, v in p.items()}
    xbar, copy_bar, feature_bars = np.zeros_like(tree.encoded), np.zeros_like(tree.observed), {}
    law_bars = LawCotangents(tree, law, np.zeros_like(law.probabilities), np.zeros_like(law.images))
    score_norm, actor_norm, preference_norm = 0., 0., 0.
    terminal_mass = np.zeros(n)
    order = sorted(tree.nodes, key=len, reverse=True)
    for path in order:
        node, leaf, weight = tree.nodes[path], objective.leaves[path], objective.weights[path]
        output_bar, direct_copy, probability_bar, support_bar = pullback(leaf, weight, use_prior=use_prior)
        copy_bar += direct_copy
        law_bars.logits += probability_bar
        law_bars.images += support_bar
        result["head_w"] += node.readout.T @ output_bar
        result["head_b"] += output_bar.sum(axis=0)
        feature_bar = output_bar @ p["head_w"].T
        actor_bar = objective.actor_bars[path]
        result["actor_w"] += node.actor_features.T @ actor_bar
        result["actor_b"] += actor_bar.sum(axis=0)
        actor_input_bar = actor_bar @ p["actor_w"].T
        feature_bar += actor_input_bar[:, :8]
        xbar += actor_input_bar[:, 8:13]
        feature_bar += objective.preference_bars[path]
        score_norm += float(np.sum(actor_bar**2))
        actor_norm += float(np.sum(actor_input_bar[:, :13]**2))
        preference_norm += float(np.sum(objective.preference_bars[path]**2))
        feature_bars[path] = feature_bar
        terminal_mass += weight
    state_bars = {path: q.zero_cotangent(node.state) for path, node in tree.nodes.items()}
    edge_count = 0
    for path in order:
        state_bar = state_bars[path]
        state_bar.boundary += feature_bars[path]*2/q.SPAN
        if not path:
            continue
        parent, edge = path[:-1], path[-1]
        action, sign = edge
        segment = tree.nodes[parent].segments[edge]
        body_bar, input_bar, previous = q.pullback(
            segment, np.zeros((core.TICKS+1, n, 8)), terminal=state_bar)
        result["body"] += body_bar
        edge_count += 1
        driver_bar = input_bar.sum(axis=0)
        xbar += driver_bar
        slope = core.OFFSET*model.tanh_derivative(p["driver_raw"][action-1]+sign*core.DELTA)
        result["driver_raw"][action-1] += kernel.credit_product(driver_bar.sum(axis=0), slope)
        for destination, incoming in zip(state_bars[parent].arrays(), previous.arrays()):
            destination += incoming
    base_bar, initial_input, adapter_bar = q.initial_pullback(
        p["body"], tree.encoded, p["adapter"], tree.nodes[()].state, state_bars[()])
    result["body"] += base_bar
    result["adapter"] += adapter_bar
    raw_bar = kernel.credit_product(xbar+initial_input, model.tanh_derivative(tree.encoder_raw))
    result["encoder_w"] = tree.centered.T @ raw_bar
    result["encoder_b"] = raw_bar.sum(axis=0)
    observed_bar = raw_bar @ p["encoder_w"].T+copy_bar
    observed_bar[:, core.MISSING] = 0.
    if not all(np.isfinite(v).all() for v in (*result.values(), observed_bar, law_bars.logits, law_bars.images)):
        raise FloatingPointError("nonfinite conditional-target full-tree adjoint")
    law_bars.conditional_input = observed_bar
    diagnostics = {"profile": core.PROFILE, "edge_reverse_sweeps": edge_count,
        "initial_reverse_sweeps": 1, "actor_score_norm": float(np.sqrt(score_norm)),
        "actor_input_norm": float(np.sqrt(actor_norm)), "preference_input_norm": float(np.sqrt(preference_norm)),
        "terminal_credit_mass": float(terminal_mass.sum()), "copy_input_norm": float(np.linalg.norm(copy_bar)),
        "law_logit_cotangent_norm": float(np.linalg.norm(law_bars.logits)),
        "support_image_cotangent_norm": float(np.linalg.norm(law_bars.images)),
        "terminal_weighting": "incorrect_prior_negative" if use_prior else "per-node-tilted-target",
        "returned_input_derivative": "partial conditional on the fixed law snapshot"}
    return result, observed_bar, law_bars, diagnostics


def total_input_gradient(tree, law_map, conditional_input_bar, law_bars):
    if (getattr(tree, "profile", None) != core.PROFILE or not isinstance(law_bars, LawCotangents)
            or law_bars.tree is not tree or law_bars.law is not tree.target_law
            or law_bars.conditional_input is not conditional_input_bar
            or not isinstance(conditional_input_bar, np.ndarray)
            or conditional_input_bar.shape != tree.observed.shape
            or not np.isfinite(conditional_input_bar).all()):
        raise ValueError("input and law cotangents must belong to the same exact tree")
    if not isinstance(law_map, FrozenAffineLawMap):
        raise ValueError("a declared frozen law-map pullback is required for a total input derivative")
    result = conditional_input_bar+law_map.pullback(tree.observed, tree.target_law,
                                                   law_bars.logits, law_bars.images)
    if not np.isfinite(result).all():
        raise FloatingPointError("nonfinite total observed-input derivative")
    return result
