"""Literal frozen C.score body, isolated from original RNG/report APIs.
This module changes neither input dtypes, operation order nor return semantics.
"""
import numpy as np

def score(field, h):
    values = np.asarray(h, dtype=np.float64) @ field.astype(np.float64).T
    return float(values[1]-values[0])

