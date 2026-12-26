"""Strict-coordinate convenience layer over the frozen liquidity-field v1.

The underlying table and runtime arithmetic remain unchanged. This layer checks
the absolute input dtype before subtracting b, preventing silent promotion.
"""
import numpy as np
import liquidity_field as base

prepare_numpy = base.prepare_numpy
prepare_torch = base.prepare_torch
condition_numpy = base.condition_numpy
condition_torch = base.condition_torch
channels_numpy = base.channels_numpy
channels_torch = base.channels_torch


def evaluate_numpy(static, liquidity, coordinate, *, absolute=False):
    coordinate = np.asarray(coordinate)
    if coordinate.dtype not in (np.dtype("float64"), np.dtype("complex128")) or not coordinate.size:
        raise ValueError("coordinate requires nonempty binary64 values before conversion")
    return base.evaluate_numpy(static, liquidity, coordinate, absolute=absolute)


def evaluate_torch(static, liquidity, coordinate, *, absolute=False):
    import torch
    if coordinate.dtype != torch.float64 or coordinate.device != static["matrix"].device or not coordinate.numel():
        raise ValueError("coordinate requires nonempty float64 on table device before conversion")
    return base.evaluate_torch(static, liquidity, coordinate, absolute=absolute)
