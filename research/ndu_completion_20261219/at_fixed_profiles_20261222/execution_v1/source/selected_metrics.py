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


def new_work():
    return dict(schema="hepta.selected-leaf.four-metric-work.v1", linear_events=[],
                linear_attempted_mac=0, linear_returned_mac=0,
                moment_exp_attempted_elements=0, moment_exp_returned_elements=0,
                planned_mac=None, metric_events=[], metric_scalar_attempted=0,
                metric_scalar_returned=0, completed=False, first_error=None)


def balanced_counts(batch):
    need(type(batch) is int and 1 <= batch <= MAX_BATCH, "batch_count")
    result = []
    for width in WIDTHS:
        counts = torch.full((batch, width), DENOMINATOR // width, dtype=torch.int64)
        counts[:, :DENOMINATOR % width] += 1
        result.append(counts)
    return tuple(result)


def make_words(generator, batch, samples=(1, 1, 1, 1, 1)):
    """Caller fixes an independent CPU generator and this plan before drawing."""
    need(isinstance(generator, torch.Generator) and str(generator.device) == "cpu",
         "explicit_cpu_leaf_generator")
    need(type(batch) is int and 1 <= batch <= MAX_BATCH, "batch_count")
    need(type(samples) is tuple and len(samples) == 5
         and all(type(n) is int and 1 <= n <= MAX_DRAWS for n in samples), "sample_plan")
    return tuple(torch.randint(DENOMINATOR, (batch, n), dtype=torch.int64,
                               device="cpu", generator=generator) for n in samples)


def _cpu(value, dtype, shape):
    return (isinstance(value, torch.Tensor) and value.device.type == "cpu"
            and value.dtype == dtype and tuple(value.shape) == tuple(shape))


def _plan(inputs, target, label, counts, words):
    need(isinstance(inputs, torch.Tensor) and inputs.ndim == 2, "inputs_rank")
    batch = len(inputs)
    need(1 <= batch <= MAX_BATCH and _cpu(inputs, torch.float64, (batch, 128))
