"""Strict two-layer boundary-message restriction of a byte-pinned full-law model.

Only compact allowed parameters exist: 58 hidden + six upper-cell readout
coefficients + one intercept. The source law and reverse pass are imported
unchanged. No training or performance claim is implemented by this module.
"""
import hashlib
import importlib.util
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
MODEL_SHA256 = 'b647e64307c545197bc5ce32c0d48fce6e2df900aacb5b7f23e296a1a3b0c353'
GEOMETRY_SHA256 = 'ef269b1af65d381b9471a59d25712c07478d3bc70ab553ef46c34c8fbe0af1a7'
SCHEMA = 'hcsn.strict-two-layer-boundary.v1'
CELLS, INPUTS, MOMENTS = 4, 5, 3
LOWER, UPPER = (0, 1), (2, 3)
# (receiver, sender): own boundary plus lower -> upper; no other crosslinks.
LEVEL_EDGES = ((0, 0), (1, 1), (2, 2), (3, 3),
               (2, 0), (2, 1), (3, 0), (3, 1))
SHAPES = {
    'input': (2, INPUTS), 'bias': (CELLS,),
    'direct': (CELLS, MOMENTS), 'boundary': (CELLS, MOMENTS),
    'level': (len(LEVEL_EDGES),), 'boundary_bias': (CELLS,),
    'decay_raw': (CELLS,), 'initial_boundary': (CELLS,),
    'readout': (2*MOMENTS,), 'offset': (1,),
    'center': (2*MOMENTS,), 'scale': (2*MOMENTS,),
}
HIDDEN = tuple(k for k in SHAPES if k not in ('readout', 'offset', 'center', 'scale'))
TRAINABLE = HIDDEN + ('readout', 'offset')
DENSE_SHAPES = {
    **SHAPES, 'input': (CELLS, INPUTS),
    'direct': (CELLS, CELLS*MOMENTS), 'boundary': (CELLS, CELLS*MOMENTS),
    'level': (CELLS, CELLS), 'readout': (CELLS*MOMENTS,),
    'center': (CELLS*MOMENTS,), 'scale': (CELLS*MOMENTS,),
}


def _check_hash(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise RuntimeError(f'Pinned upstream source changed: {path.name}')


def _load_upstream():
    path = HERE/'upstream/model.py'
    _check_hash(path, MODEL_SHA256)
    spec = importlib.util.spec_from_file_location('_hcsn_strict_fixed_upstream', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


UPSTREAM = _load_upstream()


def _validate(params, shapes):
    if set(params) != set(shapes):
        raise ValueError('Parameter keys differ from the strict schema')
    out = {}
    for key, shape in shapes.items():
        value = np.asarray(params[key], dtype=np.float64)
        if value.shape != shape or not np.isfinite(value).all():
            raise ValueError(f'Invalid finite parameter shape: {key}')
        out[key] = value
    if np.any(out['scale'] <= 0):
        raise ValueError('Fixed upper-feature scales must be positive')
    return out


def validate(params):
    return _validate(params, SHAPES)


def copy_parameters(params):
    return {k: v.copy() for k, v in validate(params).items()}


def from_dense(params):
    """Project a legacy parameter dictionary; finite forbidden entries are discarded.

    This is an explicit import projection. The strict serialized format never
    stores these forbidden entries and does not silently accept dense shapes.
    """
    p = _validate(params, DENSE_SHAPES)
    out = {k: p[k].copy() for k in ('bias', 'boundary_bias', 'decay_raw',
                                   'initial_boundary', 'offset')}
    out['input'] = p['input'][:2].copy()
    for key in ('direct', 'boundary'):
        out[key] = np.stack([p[key][i, MOMENTS*i:MOMENTS*(i+1)] for i in range(CELLS)])
    out['level'] = np.array([p['level'][i, j] for i, j in LEVEL_EDGES])
    for key in ('readout', 'center', 'scale'):
        out[key] = p[key][2*MOMENTS:].copy()
    return copy_parameters(out)


def initialize(seed):
    """Deterministic projection of the pinned source initialization; no fitting."""
    return from_dense(UPSTREAM.initialize(seed))


def expand(params):
    """Internal injective expansion with every disallowed route fixed to zero."""
    p = validate(params)
    out = {key: np.zeros(shape, dtype=np.float64) for key, shape in DENSE_SHAPES.items()}
    out['scale'].fill(1.)
    for key in ('bias', 'boundary_bias', 'decay_raw', 'initial_boundary', 'offset'):
        out[key] = p[key].copy()
    out['input'][:2] = p['input']
    for key in ('direct', 'boundary'):
        for i in range(CELLS):
            out[key][i, MOMENTS*i:MOMENTS*(i+1)] = p[key][i]
    for coefficient, (i, j) in zip(p['level'], LEVEL_EDGES):
        out['level'][i, j] = coefficient
    for key in ('readout', 'center', 'scale'):
        out[key][2*MOMENTS:] = p[key]
    return out


def restrict_gradient(gradient):
    """Adjoint of the allowed-parameter injection, not an approximate derivative."""
    out = {k: gradient[k].copy() for k in ('bias', 'boundary_bias', 'decay_raw',
                                         'initial_boundary', 'offset')}
    out['input'] = gradient['input'][:2].copy()
    for key in ('direct', 'boundary'):
        out[key] = np.stack([gradient[key][i, MOMENTS*i:MOMENTS*(i+1)] for i in range(CELLS)])
    out['level'] = np.array([gradient['level'][i, j] for i, j in LEVEL_EDGES])
    out['readout'] = gradient['readout'][2*MOMENTS:].copy()
    if not all(np.isfinite(v).all() for v in out.values()):
        raise ArithmeticError('Nonfinite restricted adjoint')
    return out


def counts(params):
    p = validate(params)
    hidden = sum(p[k].size for k in HIDDEN)
    head = p['readout'].size + p['offset'].size
    return {'hidden': hidden, 'head': head, 'total': hidden+head,
            'fixed_normalization_scalars': p['center'].size+p['scale'].size}


def flatten(params, keys=TRAINABLE):
    p = validate(params)
    if any(k not in TRAINABLE for k in keys):
        raise ValueError('Only trainable coordinates can be flattened here')
    return np.concatenate([p[k].ravel() for k in keys])


def perturb(params, direction, step=1.):
    """Update only the compact trainable coordinates; no forbidden optimizer slots."""
    if set(direction) != set(TRAINABLE) or not np.isfinite(step):
        raise ValueError('Update must have exactly the compact trainable keys')
    out = copy_parameters(params)
    for key in TRAINABLE:
        d = np.asarray(direction[key], dtype=np.float64)
        if d.shape != SHAPES[key] or not np.isfinite(d).all():
            raise ValueError(f'Invalid update: {key}')
        out[key] += step*d
    validate(out)
    return out


def cut_interlayer(params):
    out = copy_parameters(params)
    out['level'][4:] = 0.
    return out


class Network:
    """Full own-cell law, with previous-step boundary-only interlayer messages."""
    def __init__(self, arm='moving_boundary', dt=.025):
        _check_hash(HERE/'upstream/model.py', MODEL_SHA256)
        _check_hash(HERE/'upstream/geometry.npz', GEOMETRY_SHA256)
        self.base = UPSTREAM.Network(arm, dt, HERE/'upstream/geometry.npz')
        self.arm, self.dt, self.age = arm, dt, self.base.age

    def forward(self, params, inputs, target=None, gradient=False):
        p = expand(params)
        x = np.asarray(inputs, dtype=np.float64)
        if x.ndim != 3 or x.shape[0] < 1 or x.shape[1] < 1 or x.shape[2] != INPUTS or not np.isfinite(x).all():
            raise ValueError('Inputs must be finite (batch, positive steps, 5)')
        if target is not None:
            target = np.asarray(target, dtype=np.float64)
            if target.shape != (len(x),) or not np.isfinite(target).all():
                raise ValueError('Target must be finite, one scalar per example')
        elif gradient:
            raise ValueError('Loss gradient requires a target; use vjp for a seed')
        try:
            with np.errstate(over='raise', invalid='raise', divide='raise'):
                out = self.base.forward(p, x, target=target, gradient=gradient)
        except FloatingPointError as error:
            raise ArithmeticError('Parameters leave the representable pinned-law domain') from error
        # Only the six upper-cell features form the public task head.
        out['features'] = out['features'][:, 2*MOMENTS:].copy()
        if gradient:
            out['gradient'] = restrict_gradient(out['gradient'])
        return out

    def vjp(self, params, inputs, cotangent):
        """Parameter VJP of predictions using the unchanged upstream reverse pass.

        Upstream exposes squared-error reverse seeds. Form a detached target
        pred - batch*cotangent, so its exact residual/batch is the requested seed.
        This wrapper uses a second forward pass and makes no efficiency claim.
        Unrepresentable residual seeds are rejected rather than silently lost.
        """
        pred = self.forward(params, inputs)['prediction']
        cotangent = np.asarray(cotangent, dtype=np.float64)
        if cotangent.shape != pred.shape or not np.isfinite(cotangent).all():
            raise ValueError('Cotangent must be finite and match predictions')
        target = pred-len(pred)*cotangent
        restored = (pred-target)/len(pred)
        tolerance = 32*np.finfo(float).eps*np.maximum(abs(cotangent), np.finfo(float).tiny)
        if not np.isfinite(target).all() or np.any(abs(restored-cotangent) > tolerance):
            raise ArithmeticError('VJP seed is not representable through the pinned loss interface')
        return self.forward(params, inputs, target=target, gradient=True)['gradient']


def save(path, params):
    """Write only compact coordinates with pinned source/schema identities."""
    p = copy_parameters(params)
    metadata = {'__schema__': np.array(SCHEMA),
                '__model_sha256__': np.array(MODEL_SHA256),
                '__geometry_sha256__': np.array(GEOMETRY_SHA256),
                '__level_edges__': np.array(LEVEL_EDGES, dtype=np.int64)}
    with Path(path).open('xb') as file:
        np.savez_compressed(file, **p, **metadata)


def load(path):
    with np.load(path, allow_pickle=False) as data:
        expected = set(SHAPES) | {'__schema__', '__model_sha256__',
                                  '__geometry_sha256__', '__level_edges__'}
        if set(data.files) != expected:
            raise ValueError('Serialized parameter keys are not the compact schema')
        if (data['__schema__'].item() != SCHEMA
                or data['__model_sha256__'].item() != MODEL_SHA256
                or data['__geometry_sha256__'].item() != GEOMETRY_SHA256
                or not np.array_equal(data['__level_edges__'], np.array(LEVEL_EDGES))):
            raise ValueError('Serialized source or topology identity mismatch')
        return copy_parameters({key: data[key] for key in SHAPES})
