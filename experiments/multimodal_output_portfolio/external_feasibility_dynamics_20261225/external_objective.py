"""Complete physical pooled CE, independently of nonentropic recursion."""
from dataclasses import dataclass
import numpy as np

@dataclass
class ExternalObjective:
    tree: object
    law: object
    leaves: dict
    paths: tuple
    log_path_mass: np.ndarray
    physical_values: np.ndarray
    terminal_weights: np.ndarray
    subtree_weights: dict
    action_weights: dict
    loss: float
    external_ce: float
    log_moment: float

def evaluate(reference, tree, law, *, shared_ndu=None):
    core, terminal = reference.core, reference.dep.terminal
    if tree.profile != core.PROFILE or type(law) is not reference.dep.target_law.JointTargetLaw:
        raise ValueError("Exact physical profile and complete joint target law required")
    law.validate_for(tree.observed)
    tree.visible_kernel.check()
    if shared_ndu is None:
        leaves = {path: terminal.terminal(node.outputs, tree.observed, law)
                  for path, node in tree.nodes.items()}
    else:
        if shared_ndu.tree is not tree or shared_ndu.law is not law:
            raise ValueError("Shared terminals must belong to the same exact tree and law")
        leaves = shared_ndu.leaves
    paths, n = tuple(tree.nodes), len(tree.observed)
    if len(paths) != 21 or not n:
        raise ValueError("The complete nonempty depth-two tree is required")
    logs = np.stack([tree.nodes[h].log_reach + tree.nodes[h].log_policy[:, 0]
                     for h in paths], axis=1)
    values = np.stack([leaves[h].value - core.PRICE*core.work(len(h))
                       for h in paths], axis=1)
    scores = logs - core.ETA*values
    if not np.isfinite(scores).all():
        raise FloatingPointError("Nonfinite complete physical path score")
    maximum = float(scores.max())
    with np.errstate(under="ignore", over="ignore", invalid="ignore"):
        shifted = np.exp(scores-maximum)
        total = float(shifted.sum())
        weights = shifted/total
    if (not np.isfinite(total) or total <= 0 or not np.isfinite(weights).all()
            or np.any(shifted <= 0) or np.any(weights <= 0)
            or abs(float(weights.sum())-1.) > 4e-14):
        raise FloatingPointError("Positive physical risk credit was lost")
    log_moment = maximum + float(np.log(total)) - float(np.log(n))
    loss = log_moment/core.ETA
    if not np.isfinite(loss):
        raise FloatingPointError("Nonfinite external loss")
    own = {h: weights[:, j].copy() for j, h in enumerate(paths)}
    subtree, actions = {}, {}
    for h in sorted(paths, key=len, reverse=True):
        a = np.zeros((n, 3))
        a[:, 0] = own[h]
        if len(h) < 2:
            for action in (1, 2):
                a[:, action] = subtree[h+((action, -1),)] + subtree[h+((action, 1),)]
        actions[h] = a
        subtree[h] = a.sum(axis=1)
    if abs(float(subtree[()].sum())-1.) > 6e-14:
        raise FloatingPointError("The complete descendant risk mass is not normalized")
    return ExternalObjective(tree, law, leaves, paths, logs, values, weights,
                             subtree, actions, float(loss), float(-loss), float(log_moment))
