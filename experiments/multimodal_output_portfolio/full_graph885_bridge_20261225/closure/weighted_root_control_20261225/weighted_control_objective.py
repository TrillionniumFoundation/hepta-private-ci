"""Action-wise weighted implicit continuation, action CE, then context CE."""
from dataclasses import dataclass
import numpy as np
import weighted_control_core as core
from weighted_control_dependencies import adapter, dep, driver, kernel, target_law, terminal

CONTINUATION_BOX = driver.ContinuationBox(-.35, 1.)


@dataclass
class Objective:
    tree: object
    law: object
    leaves: dict
    values: dict
    action_values: dict
    action_posteriors: dict
    implicit_steps: dict
    context_posterior: np.ndarray
    loss: float
    metrics: dict


def evaluate(tree, law):
    if tree.profile != core.PROFILE or type(law) is not target_law.JointTargetLaw:
        raise ValueError("the exact new physical profile and complete joint law are required")
    law.validate_for(tree.observed)
    tree.visible_kernel.check()
    n = len(tree.observed)
    leaves = {path: terminal.terminal(node.outputs, tree.observed, law)
              for path, node in tree.nodes.items()}
    values, action_values, posteriors, steps = {}, {}, {}, {}
    collisions = 0
    for path in sorted(tree.nodes, key=len, reverse=True):
        node = tree.nodes[path]
        q_values = np.zeros((n, 3))
        q_values[:, 0] = leaves[path].value-core.EMIT_UNITS*core.PRICE
        if len(path) < 2:
            for action in (1, 2):
                minus, plus = path+((action, -1),), path+((action, 1),)
                children = np.stack((values[minus], values[plus]), axis=1)
                identical = dep.old_core.identical_public_state(
                    tree.nodes[minus].state, tree.nodes[plus].state)
                if np.any(identical & (children[:, 0] != children[:, 1])):
                    raise ValueError("one public physical result has two continuation values")
                step = adapter.forward(node.state, children.tolist(),
                    node.signals[action].probability_plus.tolist(),
                    bounds=CONTINUATION_BOX, current_fees=[core.REFINE_UNITS*core.PRICE]*n)
                steps[path, action] = step
                q_values[:, action] = step.values
                collisions += int(identical.sum())
        value, posterior, _ = kernel.entropic(node.log_policy, q_values, core.ETA)
        if np.any(value < -.0195-1e-13) or np.any(value > 1+1e-13):
            raise FloatingPointError("the proved depth-two continuation range failed")
        values[path], action_values[path], posteriors[path] = value, q_values, posterior
    context = values[()]-core.INIT_UNITS*core.PRICE
    root, context_posterior, _ = kernel.entropic(
        np.full((1, n), -np.log(n)), context[None, :], core.ETA)
    if root[0] < -.0200-1e-13:
        raise FloatingPointError("the complete root fee lower bound failed")
    paths = tuple(tree.nodes)
    log_mass = np.stack([tree.nodes[path].log_reach+tree.nodes[path].log_policy[:, 0]
                         for path in paths], axis=1)
    physical_values = np.stack([leaves[path].value-core.PRICE*core.work(len(path))
                                for path in paths], axis=1)
    physical_context, _, physical_mass = kernel.entropic(log_mass, physical_values, core.ETA)
    physical_root, _, _ = kernel.entropic(np.full((1, n), -np.log(n)),
                                         physical_context[None, :], core.ETA)
    units = np.array([core.work(len(path)) for path in paths])
    mean_work = float(np.mean(physical_mass @ units))
    metrics = {"profile": core.PROFILE, "root_recursive_utility": float(root[0]),
        "visible_kernel_source_id": tree.visible_kernel.source_id,
        "target_law_source_id": law.law_source_id, "target_law_content_digest": law.content_digest,
        "root_physical_flat_ce_diagnostic": float(physical_root[0]),
        "mean_context_recursive_utility": float(context.mean()),
        "mean_physical_work": mean_work, "maximum_path_work": int(units.max()),
        "complete_context_count": n, "physical_state_nodes_per_context": len(paths),
        "visible_collisions_checked": collisions,
        "root_context_risk_weights": context_posterior[0].tolist(),
        "full_tree_forward_ledger": dict(tree.ledger),
        "maximum_implicit_residual": max(abs(s.residual) for b in steps.values() for s in b.steps),
        "minimum_monotonicity_margin": min(s.monotonicity_margin for b in steps.values() for s in b.steps),
        "physical_reach_is_not_training_credit": True,
        "new_kernel_tariff_units_per_selected_refinement": core.KERNEL_UNITS,
        "deployment_cost_scope": "sample actor first; evaluate only the selected visible kernel and physical path",
        "full_tree_online_search_charged_by_path_tariff": False,
        "original_38_budget_profile_modified": False,
        "joint_target_law_is_realized_target": False,
        "new_external_target_information_proved": False,
        "actual_media_codec_executed": False}
    return Objective(tree, law, leaves, values, action_values, posteriors, steps,
                     context_posterior[0], float(-root[0]), metrics)
