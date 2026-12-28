"""Synthetic-only fixtures; no FIELD, hidden cache, corpus or model is opened."""
import hashlib
import importlib.util
from pathlib import Path
import sys

import numpy as np

from prefilter import FIELD_SOURCE_SHA256


def load_reference(source):
    source = Path(source).resolve()
    if hashlib.sha256(source.read_bytes()).hexdigest() != FIELD_SOURCE_SHA256:
        raise ValueError("frozen field source identity mismatch")
    name = "pft_prefilter_frozen_reference"
    spec = importlib.util.spec_from_file_location(name, source)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def fixture(reference, cells=33, radius2=0.125):
    centers = np.eye(128, dtype=np.float32)[:cells]
    field = reference.LocalParameterField(centers, np.full(cells, radius2),
                                          np.arange(cells), np.full(cells, 2.))
    protected = np.full((16, 128), 5., dtype=np.float32)
    return field, protected


def same_words(left, right):
    return (left.shape == right.shape and left.dtype == right.dtype == np.float32
            and np.array_equal(left.view(np.uint32), right.view(np.uint32)))
