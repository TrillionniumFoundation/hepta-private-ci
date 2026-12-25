"""Fixed stage-recursive utility on the unchanged, visible-state QVI tree."""
from dataclasses import dataclass
import numpy as np

from dependencies import base, core
from recursive_kernel import entropic, pullback


PROFILE = "hepta.qvi.finite-recursive.v1.terminal4.context4.kappa4_2_1.cap38"
UNIFORM_PROFILE = "hepta.qvi.finite-recursive.uniform4-regression.v1"
TEMPERATURES = {PROFILE: (4., 2., 1.), UNIFORM_PROFILE: (4., 4., 4.)}
EMIT_UNITS, CONTINUE_UNITS, ENCODER_UNITS = 3, 17, 1


@dataclass
class Objective:
    profile: str
    tree: object
    loss: float
    leaves: dict
    weights: dict
    labels: np.ndarray
    visible_difference: np.ndarray
    values: dict
    action_values: dict
    posteriors: dict
    value_bars: dict
    action_bars: dict
    actor_bars: dict
    metrics: dict


def evaluate(tree, labels, targets, *, profile=PROFILE):
    """Targets are offline reward inputs; they never enter core.forward.

    The old qualified evaluator supplies the identical physical terminal law
    and a separately labelled flat-CE diagnostic. Only its leaf quantities are
    reused in the new recursion; its risk weights are not used by this adjoint.
    """
    if tree.profile != core.PROFILE or profile not in TEMPERATURES:
        raise ValueError("wrong physical tree or undeclared utility profile")
    flat = core.evaluate(tree, labels, targets)
    kappas, n = TEMPERATURES[profile], len(tree.observed)
    values, action_values, posteriors, policies = {}, {}, {}, {}
    for path in sorted(tree.nodes, key=len, reverse=True):
        node, leaf = tree.nodes[path], flat.leaves[path]
        terminal = .5*(1-leaf["mse"])-np.log(leaf["conditional"])/core.ETA
        q_values = np.zeros((n, 3))
        q_values[:, 0] = terminal-core.PRICE*EMIT_UNITS
        for action in node.segments:
            q_values[:, action] = values[path+(action,)]-core.PRICE*CONTINUE_UNITS
        value, posterior, policy = entropic(node.log_policy, q_values, kappas[len(path)])
        values[path], action_values[path] = value, q_values
        posteriors[path], policies[path] = posterior, policy
    context_value = values[()]-core.PRICE*ENCODER_UNITS
    root, context_posterior, _ = entropic(np.full((1, n), -np.log(n)),
                                         context_value[None, :], core.ETA)
    value_bars = {path: np.zeros(n) for path in tree.nodes}
    value_bars[()] = -context_posterior[0]
    action_bars, actor_bars, weights = {}, {}, {}
    for path in sorted(tree.nodes, key=len):
        q_bar, actor_bar = pullback(value_bars[path], posteriors[path],
                                    policies[path], kappas[len(path)])
        action_bars[path], actor_bars[path] = q_bar, actor_bar
        weights[path] = -q_bar[:, 0]
        for action in tree.nodes[path].segments:
            value_bars[path+(action,)] += q_bar[:, action]
    if (any(np.any(weight <= 0) for weight in weights.values())
            or not np.isclose(sum(weight.sum() for weight in weights.values()), 1., rtol=0, atol=2e-13)):
        raise FloatingPointError("recursive terminal derivative weights lost positive unit mass")
    metrics = {"utility_profile": profile, "node_temperatures": list(kappas),
               "root_recursive_utility": float(root[0]),
               "mean_context_recursive_utility": float(context_value.mean()),
               "physical_flat_root_ce_eta4": flat.metrics["root_ce"],
               "physical_mean_conditional_ce_eta4": flat.metrics["mean_conditional_ce"],
               "mean_work": flat.metrics["mean_work"],
               "mean_correct_probability": flat.metrics["mean_correct_probability"],
               "mean_image_mse": flat.metrics["mean_image_mse"],
               "contexts": n, "physical_atoms_per_context": 70,
               "encoder_units_once": ENCODER_UNITS, "emit_edge_units": EMIT_UNITS,
               "continue_edge_units": CONTINUE_UNITS, "maximum_work": core.CAP,
               "stage2_temperature_is_inactive_under_forced_emit": True,
               "tariff": "abstract operation units, not measured MAC/FLOPs/latency"}
    return Objective(profile, tree, float(-root[0]), flat.leaves, weights, flat.labels,
                     flat.visible_difference, values, action_values, posteriors,
                     value_bars, action_bars, actor_bars, metrics)


def static_bypass_candidates(tree, labels, targets):
    """Whole-context fixed routes; no per-row target-conditioned selection.

    With one action per visited node the recursive aggregation is the identity,
    regardless of kappa. Bypass cost omits every actor invocation; deployment
    must use the qualified infer_static routine rather than this full tree.
    """
    return base.objective.static_bypass_candidates(core.evaluate(tree, labels, targets))
