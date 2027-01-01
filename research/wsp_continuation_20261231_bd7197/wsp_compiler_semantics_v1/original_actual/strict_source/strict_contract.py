"""Narrow real-arithmetic isolation guard for the pinned author's list splice.

No model is compiled, evaluated, or spliced on import. The caller supplies the
reviewed original ``splice`` (or its counting wrapper) as ``splice_fn``.
Arrays are W[in, out], b[out]. This is not a floating-point error certificate.
"""
from __future__ import annotations

from typing import Any, Callable
import numpy as np


class SpliceIsolationError(ValueError):
    """The finite, ReLU, fixed-tail sufficient conditions were not met."""


def _need(condition: bool, reason: str) -> None:
    if not condition:
        raise SpliceIsolationError(reason)


def _snapshot_layers(layers: Any, name: str) -> list:
    """Make owned copies, then validate the exact values used by the guard."""
    _need(type(layers) in (list, tuple), name + ": LAYER_SEQUENCE_REQUIRED")
    _need(len(layers) >= 2, name + ": AT_LEAST_ONE_HIDDEN_AND_HEAD")
    frozen = []
    previous_out = None
    for index, item in enumerate(layers):
        _need(type(item) in (list, tuple) and len(item) == 3,
              name + ": LAYER_TRIPLE_REQUIRED")
        weight, bias, activation = item
        _need(type(weight) is np.ndarray and type(bias) is np.ndarray,
              name + ": PLAIN_NUMPY_ARRAYS_REQUIRED")
        _need(weight.ndim == 2 and bias.ndim == 1,
              name + ": W_IN_OUT_AND_B_OUT_REQUIRED")
        _need(weight.dtype in (np.dtype("float32"), np.dtype("float64"))
              and bias.dtype in (np.dtype("float32"), np.dtype("float64")),
              name + ": NATIVE_F32_OR_F64_REQUIRED")
        _need(min(weight.shape) >= 1 and weight.shape[1] == bias.shape[0],
              name + ": NONEMPTY_MATCHING_WEIGHT_BIAS_SHAPES")
        if previous_out is not None:
            _need(weight.shape[0] == previous_out,
                  name + ": ADJACENT_LAYER_SHAPE_MISMATCH")
        wanted = "linear" if index == len(layers) - 1 else "relu"
        _need(type(activation) is str and activation == wanted,
              name + ": ONLY_EXPLICIT_RELU_HIDDEN_LINEAR_HEAD")
        w = weight.copy(order="C")
        b = bias.copy(order="C")
        _need(bool(np.isfinite(w).all()) and bool(np.isfinite(b).all()),
              name + ": NONFINITE_PARAMETER")
        frozen.append((w, b, activation))
        previous_out = weight.shape[1]
    return frozen


def guarded_splice(base_layers: Any, patch_layers: Any, *,
                   splice_fn: Callable[..., Any]) -> Any:
    """Call one supplied original tail splice after exact isolation checks.

    A shallower nonempty ReLU patch uses the original identity padding. Each
    base selected-to-retained hidden block and selected-to-output head block
    must be exactly zero. Signed zeros pass. Rejection calls no splicer.

    Checks and callback use the same private array snapshots, never caller
    writable objects. Guard rejection or callback exception does not write
    caller arrays. Concurrent external writers are outside this contract.
    The callback must be the pinned original list splice or transparent count
    wrapper. This guard cannot certify arbitrary callback code. It returns the
    callback's result without claiming F32/F64 bit identity or all-input
    numerical finiteness. Under its conditions the real function is base+patch.
    """
    _need(callable(splice_fn), "ORIGINAL_SPLICE_CALLBACK_REQUIRED")
    base_layers = _snapshot_layers(base_layers, "base")
    patch_layers = _snapshot_layers(patch_layers, "patch")
    base_hidden = len(base_layers) - 1
    patch_hidden = len(patch_layers) - 1
    _need(patch_hidden <= base_hidden, "PATCH_DEEPER_THAN_BASE")
    _need(base_layers[0][0].shape[0] == patch_layers[0][0].shape[0]
          and base_layers[-1][0].shape[1] == patch_layers[-1][0].shape[1],
          "INPUT_OUTPUT_DIMENSIONS_MUST_MATCH")
    # Original ReLU identity-padding width schedule; no target execution here.
    patch_widths = [int(layer[0].shape[1]) for layer in patch_layers[:-1]]
    patch_widths.extend([patch_widths[-1]] * (base_hidden - patch_hidden))
    tail_starts = []
    for index, patch_width in enumerate(patch_widths):
        base_width = int(base_layers[index][0].shape[1])
        _need(patch_width <= base_width, "PATCH_WIDTH_EXCEEDS_BASE")
        tail_starts.append(base_width - patch_width)
    for index in range(1, base_hidden):
        # Rows are previous-layer lanes; columns are current-layer lanes.
        block = base_layers[index][0][tail_starts[index - 1]:, :tail_starts[index]]
        _need(not bool(np.any(block != 0)),
              "NONZERO_SELECTED_TO_RETAINED_EDGE_AT_LAYER_" + str(index))
    head_block = base_layers[-1][0][tail_starts[-1]:, :]
    _need(not bool(np.any(head_block != 0)), "NONZERO_SELECTED_TO_OUTPUT_EDGE")
    # No alternative splicer, changed selection, or retry.
    return splice_fn(base_layers, patch_layers, select="tail")
