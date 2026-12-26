"""Versioned selected 320-leaf metrics for same-mu training constraints.
The old selected_leaf.py and default model objective remain unchanged.
"""
import torch

from model import (ACTOR, BASE, BUDGET, FEE, GENERATOR_SHAPES, IMAGE, ROUTES, TEXT, WIDTHS,
                   JointLowCost, key)

DENOMINATOR = 1 << 20
FLOOR_DENOMINATOR = 8
MAX_BATCH = 64
MAX_DRAWS = 100
RESIDUAL_MACS = (ACTOR, TEXT + 2 * ACTOR, TEXT + IMAGE + 2 * ACTOR,
                 IMAGE + 2 * ACTOR, IMAGE + TEXT + 2 * ACTOR)
PHYSICAL_MACS = tuple(BASE + value for value in RESIDUAL_MACS)
MAX_FORWARD_MACS = MAX_BATCH * (BASE + MAX_DRAWS * sum(RESIDUAL_MACS))


def need(condition, message):
    if not condition:
        raise ValueError(message)

