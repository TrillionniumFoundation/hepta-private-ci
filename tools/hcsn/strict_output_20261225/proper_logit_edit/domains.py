"""Reuse the immutable physical paired-target geometry in class coordinates."""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from target_domain import ProbabilityTargets


class PairedTargets:
    """Absolute probability targets; no baseline scores or labels are required."""
    def __init__(self, lower, upper):
        self.domain = ProbabilityTargets(np.zeros_like(lower), lower, upper)

    def project(self, probability):
        return self.domain.project(probability)

    def linear(self, cost):
        return self.domain.linear(cost)

    def check(self, probability):
        return self.domain.check(probability)
