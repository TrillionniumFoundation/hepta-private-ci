"""One-factor revision: require an exact path bound above the original mean gate."""
from fractions import Fraction
import math
import numpy as np


class GainCore:
    """Delegate the pinned V1 core unchanged except target eligibility."""
    def __init__(self, core, threshold, world_count):
        if not math.isfinite(threshold) or threshold <= 0 or world_count != 32:
            raise ValueError("fixed positive original threshold and 32 GEN worlds required")
        self.core = core
        self.threshold = Fraction.from_float(threshold)
        self.world_count = world_count

    def __getattr__(self, name):
        return getattr(self.core, name)

    def select_target(self, worlds, work, budget):
        if len(worlds) != self.world_count:
            raise ValueError("fixed complete GEN world count")
        cutoff = self.world_count * self.threshold
        selected = None
        for world, item in enumerate(worlds):
            context = item["context"]
            for node, weight in enumerate(context["path_weights"]):
                if weight <= 0:
                    continue
                budget()
                h = item["H"][node]
                for target in np.flatnonzero(item["masks"][node]):
                    target = int(target)
                    advantage = context["advantage"][node][target]
                    if advantage <= 0:
                        continue
                    self.core.charge(work, "reachable_positive_target_checks")
                    gain_bound = weight * advantage
                    if gain_bound <= cutoff:
                        self.core.charge(work, "positive_targets_below_fixed_gain_bound")
                        continue
                    self.core.charge(work, "targets_above_fixed_gain_bound")
                    response = self.core.local_projection(
                        item["scores"][node], item["masks"][node], target, work)
                    if response is None:
                        continue
                    norm = float(np.linalg.norm(response) / np.linalg.norm(h))
                    key = (norm, -gain_bound, item["world_index"], node, target)
                    if selected is None or key < selected["key"]:
                        selected = dict(key=key, world=world, node=node, target=target,
                            path_gain_bound=gain_bound,
                            local_delta=response[:, None] * h[None, :] / float(h @ h))
        return selected
