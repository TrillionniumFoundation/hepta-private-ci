"""Analytic updates confined to an explicitly checked protection nullspace.

This is a floating-point research implementation, not a permission issuer or
an all-input retention certificate. Ill-conditioned protection rank is refused.
"""
from pathlib import Path
import sys

import numpy as np

RANK_ROOT = Path(__file__).resolve().parent.parent / 'deepafl_rank_reduction_20261205_f0372'
sys.path.insert(0, str(RANK_ROOT))
import kernels


def matrix(value, width=None, allow_empty_rows=False):
    if (not isinstance(value, np.ndarray) or value.dtype != np.float64
            or value.ndim != 2 or value.shape[1] == 0
            or (not allow_empty_rows and value.shape[0] == 0)
            or (width is not None and value.shape[1] != width)
            or not np.isfinite(value).all()):
        raise ValueError('incompatible or nonfinite float64 matrix')


def null_basis(protected, width, rank_floor):
    """Require maximal possible row/column rank; never silently truncate it.

    A caller with dependent anchors must first supply a separately established
    independent representation. This routine does not invent that reduction.
    """
    matrix(protected, width, allow_empty_rows=True)
    if not np.isfinite(rank_floor) or not 0 < rank_floor < 1:
        raise ValueError('invalid declared rank qualification floor')
    if protected.shape[0] == 0:
        return np.eye(width), {'rank': 0, 'nullity': width, 'singular_ratio': None}
    with np.errstate(over='raise', invalid='raise', divide='raise'):
        _, singulars, vt = np.linalg.svd(protected, full_matrices=True)
        kernels.require_finite(singulars, vt)
        if singulars[0] == 0 or singulars[-1] / singulars[0] <= rank_floor:
            raise ValueError('protection rank unsupported; no direction was discarded')
        rank = min(protected.shape)
        basis = vt[rank:].T.copy()
        residual = protected @ basis
        kernels.require_finite(residual)
        return basis, {'rank': rank, 'nullity': width - rank,
                       'singular_ratio': float(singulars[-1] / singulars[0]),
                       'null_residual_frobenius': float(np.linalg.norm(residual))}


def residual_update(f, residual, head, gamma, protected, rank_floor):
    kernels.validate(f, residual, head, gamma)
    basis, info = null_basis(protected, f.shape[1], rank_floor)
    if basis.shape[1] == 0:
        return {'kind': 'reduced', 'left': np.zeros((f.shape[1], 0)),
                'u': np.zeros((head.shape[0], 0)), 'delta': np.zeros((len(f), len(head))),
                'protection': info}
    with np.errstate(over='raise', invalid='raise', divide='raise'):
        layer = kernels.reduced_update(f @ basis, residual, head, gamma)
        layer['left'] = basis @ layer['left']
        layer['protection'] = info
        kernels.require_finite(layer['left'], layer['delta'])
        return layer


def head_update(hidden, y, previous, lam, protected, rank_floor):
    matrix(hidden)
    matrix(y)
    matrix(previous, y.shape[1])
    if (hidden.shape[0] != y.shape[0] or previous.shape[0] != hidden.shape[1]
            or not np.isfinite(lam) or lam <= 0):
        raise ValueError('invalid head objective')
    basis, info = null_basis(protected, hidden.shape[1], rank_floor)
    if basis.shape[1] == 0:
        return previous.copy(), info
    with np.errstate(over='raise', invalid='raise', divide='raise'):
        design = hidden @ basis
        residual = y - hidden @ previous
        normal = design.T @ design + lam * np.eye(basis.shape[1])
        cross = design.T @ residual
        kernels.require_finite(normal, cross)
        increment = np.linalg.solve(normal, cross)
        head = previous + basis @ increment
        kernels.require_finite(head)
        return head, info


def fit(x_new, y_new, anchor_x, initial, maps, base_head, lam, gamma, rank_floor):
    """Three constrained head edits and two constrained feature edits.

    Each head penalizes its change from that stage's incoming head. This is an
    explicitly different objective from absolute-weight ridge in the main study.
    """
    hidden = np.tanh(x_new @ initial)
    anchors = np.tanh(anchor_x @ initial)
    initial_anchors = anchors.copy()
    anchor_scores = anchors @ base_head
    head, info = head_update(hidden, y_new, base_head, lam, anchors, rank_floor)
    head_protection, layers = [info], []
    checks = [{'stage': 'initial_head', 'hidden_max_absolute': 0.0,
               'score_max_absolute': float(np.max(np.abs(anchors @ head - anchor_scores), initial=0))}]
    for index, projection in enumerate(maps):
        features, protected = np.tanh(hidden @ projection), np.tanh(anchors @ projection)
        layer = residual_update(features, y_new - hidden @ head, head,
                                gamma, protected, rank_floor)
        hidden += layer.pop('delta')
        anchors += (protected @ layer['left']) @ layer['u'].T
        layers.append(layer)
        head, info = head_update(hidden, y_new, head, lam, anchors, rank_floor)
        head_protection.append(info)
        checks.append({'stage': f'residual_and_head_{index}',
                       'hidden_max_absolute': float(np.max(np.abs(anchors - initial_anchors), initial=0)),
                       'score_max_absolute': float(np.max(np.abs(anchors @ head - anchor_scores), initial=0))})
    return {'head': head, 'layers': layers, 'training_hidden': hidden,
            'anchor_hidden': anchors, 'anchor_base_scores': anchor_scores,
            'anchor_scores': anchors @ head, 'head_protection': head_protection,
            'retention_by_layer': checks}
