"""Literal frozen coordinate block from the successful PEN source mapping."""
import numpy as np

def transform_paths(paths):
    reconstructed = []
    for points in paths:
        distances = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
        assert distances[-1] > 0
        positions = np.linspace(0, distances[-1], 8)
        sampled = np.floor(np.column_stack([np.interp(positions, distances, points[:, j]) for j in range(2)]))
        span = sampled.max(0) - sampled.min(0)
        reconstructed.append(np.rint(100 * (sampled - sampled.min(0)) / np.maximum(span, 1e-100)).ravel())
    reconstructed = np.asarray(reconstructed)
    return reconstructed
