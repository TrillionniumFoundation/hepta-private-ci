"""Analytic event-level controls; state features never use target labels."""

import importlib.util
from pathlib import Path
import sys

import numpy as np

sys.dont_write_bytecode = True
PARENT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("frozen_temporal_mechanics", PARENT / "mechanics.py")
REFERENCE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REFERENCE)


class EventMaps:
    def __init__(self, cfg):
        self.cfg = cfg
        self.cache = {}
        self.reference = self.compose("rot_native", (cfg["event_interval_ticks"],))

    def compose(self, feature, ticks):
        dynamics = "diag8_shared_input" if feature == "diag8" else "rot_be"
        key = dynamics, tuple(ticks)
        if key not in self.cache:
            product, drive = np.eye(8), np.zeros(8)
            for tick in ticks:
                matrix, injection = REFERENCE.coefficients(self.cfg, dynamics, tick)
                product, drive = matrix @ product, matrix @ drive + injection
            self.cache[key] = product, drive
        return self.cache[key]

    def event(self, feature, grid, index):
        patterns = self.cfg["grids"][grid]
        if feature == "rot_canonical_event":
            return self.reference
        matrix, drive = self.compose(feature, tuple(patterns[index % len(patterns)]))
        if feature == "rot_event_gcal":
            drive = self.reference[1]
        return matrix, drive

    def transport(self, grid, event_index):
        current = self.event("rot_native", grid, event_index)[1]
        reference = self.reference[1]
        transform = np.zeros((8, 8))
        for block in range(4):
            ix = slice(block * 2, block * 2 + 2)
            denominator = complex(*current[ix])
            if abs(denominator) <= 1e-14:
                raise RuntimeError("Event input map is too small for the frozen transport rule")
            ratio = complex(*reference[ix]) / denominator
            transform[ix, ix] = [[ratio.real, -ratio.imag], [ratio.imag, ratio.real]]
        return transform

    def features(self, inputs, feature, grid):
        bins = inputs.shape[1]
        if feature.startswith("history"):
            return inputs @ REFERENCE.history_matrix(feature, bins).T
        state = np.zeros((len(inputs), 8))
        for event in range(bins):
            matrix, drive = self.event(feature, grid, event)
            state = state @ matrix.T + inputs[:, event, None] * drive
        if feature == "rot_terminal_transport":
            state = state @ self.transport(grid, bins - 1).T
        return state

    def response(self, feature, grid, bins):
        if feature.startswith("history"):
            return REFERENCE.history_matrix(feature, bins)
        result = np.zeros((8, bins))
        for event in range(bins):
            matrix, drive = self.event(feature, grid, event)
            result = matrix @ result
            result[:, event] += drive
        if feature == "rot_terminal_transport":
            result = self.transport(grid, bins - 1) @ result
        return result

    def fit_features(self, inputs, feature, mode):
        if mode == "single":
            return self.features(inputs, feature, self.cfg["single_train_grid"])
        result = np.zeros((len(inputs), 8))
        choices = self.cfg["multi_train_grids"]
        for i, grid in enumerate(choices):
            indices = np.arange(i, len(inputs), len(choices))
            result[indices] = self.features(inputs[indices], feature, grid)
        return result


def fit_readout(cfg, state, labels):
    mean, scale = state.mean(axis=0), state.std(axis=0)
    scale = np.where(scale > 1e-12, scale, 1.0)
    normalized = (state - mean) / scale
    label_mean = labels.mean(axis=0)
    normal = normalized.T @ normalized / len(state) + cfg["ridge_mean_loss_alpha"] * np.eye(8)
    weights = np.linalg.solve(normal, normalized.T @ (labels - label_mean) / len(state))
    weights /= scale[:, None]
    return weights, label_mean - mean @ weights, mean, scale


def grid_diagnostics(maps):
    result = []
    reference_matrix, reference_drive = maps.reference
    for grid, patterns in maps.cfg["grids"].items():
        for event, ticks in enumerate(patterns):
            matrix, drive = maps.event("rot_native", grid, event)
            transport = maps.transport(grid, event)
            blocks = []
            for block in range(4):
                ix = slice(block * 2, block * 2 + 2)
                value = complex(matrix[ix, ix][0, 0], matrix[ix, ix][1, 0])
                ref = complex(reference_matrix[ix, ix][0, 0], reference_matrix[ix, ix][1, 0])
                blocks.append({"block": block, "event_pole_real": value.real, "event_pole_imag": value.imag, "reference_pole_distance": abs(value - ref)})
            result.append({
                "grid": grid, "pattern_index": event, "ticks": ticks,
                "microsteps": len(ticks), "state_transition_distance_l2": float(np.linalg.norm(matrix - reference_matrix, 2)),
                "raw_input_map_distance_l2": float(np.linalg.norm(drive - reference_drive)),
                "transported_input_map_distance_l2": float(np.linalg.norm(transport @ drive - reference_drive)),
                "transport_commutator_l2": float(np.linalg.norm(transport @ matrix - matrix @ transport, 2)),
                "transport_condition": float(np.linalg.cond(transport)), "blocks": blocks,
            })
    return result
