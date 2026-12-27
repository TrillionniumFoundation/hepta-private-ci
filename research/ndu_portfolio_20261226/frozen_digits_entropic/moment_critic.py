"""Fit conditional exponential-moment advantages, never averages of CE labels."""

import numpy as np

from canonical_generator import ETA
from canonical_generator import FEE
from canonical_generator import IMAGE
from canonical_generator import TEXT
from canonical_generator import child_choices


def child_targets(tree, rewards):
    stop_t = np.exp(-ETA * rewards["q0"][:, None, :])
    refine_i = np.exp(-ETA * (rewards["q_ti"] - FEE * IMAGE))
    stop_i = np.exp(-ETA * rewards["q_i"])
    refine_t = np.exp(ETA * FEE * TEXT) * (tree["p_it"] * np.exp(-ETA * rewards["q_it"])).sum(-1)
    return stop_t - refine_i, stop_i - refine_t


def root_targets(policy, tree, rewards):
    do_i, do_t = child_choices(policy, tree)
    after_t = np.where(do_i,
                       np.exp(-ETA * (rewards["q_ti"] - FEE * IMAGE)),
                       np.exp(-ETA * rewards["q0"][:, None, :]))
    after_i = np.where(do_t,
                       np.exp(ETA * FEE * TEXT) * (tree["p_it"] * np.exp(-ETA * rewards["q_it"])).sum(-1),
                       np.exp(-ETA * rewards["q_i"]))
    first_t = np.exp(ETA * FEE * (TEXT + policy["width"])) * (tree["p_t"] * after_t).sum(-1)
    first_i = np.exp(ETA * FEE * (IMAGE + policy["width"])) * after_i
    stop = np.exp(-ETA * rewards["q0"])
    return np.stack((stop - first_t, stop - first_i), -1)


def fit_candidates(helper, child_tree, child_rewards, root_tree, root_rewards):
    """Only original train halves enter; no validation or test arguments exist."""
    design_t = helper.regression_design(child_tree["features_after_t"],
                                       child_tree["p0"][..., None] * child_tree["p_t"], True)
    design_i = helper.regression_design(child_tree["features_after_i"], child_tree["p0"], True)
    design_root = helper.regression_design(root_tree["features_root"], root_tree["p0"], True)
    target_t, target_i = child_targets(child_tree, child_rewards)
    candidates = []
    for ridge in (0.0001, 0.01, 1.0):
        after_t = helper.fit_head(design_t, target_t, ridge)
        after_i = helper.fit_head(design_i, target_i, ridge)
        for margin in (0.0, 0.005, 0.02):
            policy = {"width": 100, "eta": ETA, "ridge": ridge, "margin": margin,
                      "response": "M_STOP_minus_M_action", "after_t": after_t, "after_i": after_i}
            policy["root"] = helper.fit_head(design_root, root_targets(policy, root_tree, root_rewards), ridge)
            candidates.append(policy)
    return candidates
