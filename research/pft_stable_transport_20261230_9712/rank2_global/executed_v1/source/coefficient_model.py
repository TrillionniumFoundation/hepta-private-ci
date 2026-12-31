"""A fixed binary64 coefficient family, interpreted over exact rationals."""
from fractions import Fraction as F
import math
import numpy as np


def checked(value, shape, name):
    if not isinstance(value, np.ndarray) or value.dtype != np.float64:
        raise ValueError(name + ': binary64 array required')
    if value.shape != shape or not np.isfinite(value).all():
        raise ValueError(name + ': shape or finiteness')
    return value


def extract(analytic):
    k, w, targets = (analytic[name] for name in ['K', 'original_selected_head', 'targets'])
    if not isinstance(k, np.ndarray) or k.ndim != 2 or min(k.shape) < 1:
        raise ValueError('K dimensions')
    if not isinstance(w, np.ndarray) or w.ndim != 1 or not 1 <= w.size <= 768:
        raise ValueError('w dimensions')
    if not isinstance(targets, np.ndarray) or targets.ndim != 2 or min(targets.shape) < 1:
        raise ValueError('target dimensions')
    d, n = k.shape
    groups, choices = targets.shape
    m = w.size
    if groups * choices != n or n > 43 or d > 768:
        raise ValueError('declared coefficient dimensions exceed protocol')
    shape = {'K': (d, n), 'original_selected_head': (m,), 'targets': (groups, choices),
        'fixed_contribution': (groups, choices), 'Z0_selected': (n, m),
        'gamma0': (groups,), 'gamma1': (groups,), 'C': (n, m), 'D': (n, m)}
    for name, dims in shape.items():
        checked(analytic[name], dims, name)
    if np.any(w == 0):
        raise ValueError('selected head coefficients must be nonzero')
    wf = [F(float(x)) for x in w]
    c = sum((x*x for x in wf), F(0))
    denominator = float(c)
    if not math.isfinite(denominator) or denominator <= 0:
        raise ValueError('head norm denominator not finite positive binary64')
    q0 = np.add(analytic['Z0_selected'] @ w, np.repeat(analytic['gamma0'], choices))
    q1 = np.add(np.subtract(targets, analytic['fixed_contribution']).reshape(n),
                np.repeat(analytic['gamma1'], choices))
    a0 = np.divide(np.negative(k @ q0), denominator)
    a1 = np.divide(k @ q1, denominator)
    v = k @ np.ones(n, dtype=np.float64)
    for name, array in [('a0', a0), ('a1', a1), ('v', v), ('q0', q0), ('q1', q1)]:
        if not np.isfinite(array).all():
            raise ValueError('nonfinite extracted ' + name)
    vectors = [[F(float(x)) for x in array] for array in [a0, a1, v]]
    gram = [[sum((x*y for x, y in zip(a, b)), F(0)) for b in vectors] for a in vectors]
    columns = [[(F(6)-F(float(analytic['C'][i,j])), -F(float(analytic['D'][i,j])))
                for i in range(n)] for j in range(m)]
    return {'gram': gram, 'w': wf, 'columns': columns, 'c': c,
        'arrays': {'a0': a0, 'a1': a1, 'v': v, 'q0': q0, 'q1': q1, 'w': w.copy()},
        'dimensions': {'feature': d, 'constraints': n, 'selected': m,
                       'groups': groups, 'choices': choices},
        'denominator_binary64': denominator}


def choose_binary64(u, umin):
    if type(u) is not F or type(umin) is not F or not 0 < umin <= u <= 1:
        raise ValueError('invalid exact chosen point/domain')
    value = float(u)
    if not math.isfinite(value) or value <= 0:
        raise ValueError('chosen point not representable')
    adjusted = False
    if F(value) < umin:
        value = float(np.nextafter(value, math.inf))
        adjusted = True
    if not umin <= F(value) <= 1:
        raise ValueError('binary64 domain cannot be retained in one nextafter')
    return value, adjusted


def candidate_factors(model, u):
    if type(u) is not float or not math.isfinite(u) or not 0 < u <= 1:
        raise ValueError('binary64 candidate point')
    uf = F(u)
    kappa_exact = [max([F(0)]+[a+b*uf for a,b in col]) for col in model['columns']]
    kappa = np.asarray([float(x) for x in kappa_exact], dtype=np.float64)
    arrays = model['arrays']
    a = np.add(arrays['a0'], np.multiply(u, arrays['a1']))
    left = np.column_stack([a, arrays['v']])
    right = np.column_stack([arrays['w'], kappa])
    if not np.isfinite(left).all() or not np.isfinite(right).all():
        raise ValueError('candidate factors overflow')
    return left, right


def reciprocal_scale(u):
    if type(u) is not float or not math.isfinite(u) or not 0 < u <= 1:
        raise ValueError('head scale domain')
    scale = 1.0/u
    if not math.isfinite(scale):
        raise ValueError('head scale overflow')
    return scale


def scaled_head(parent_head, rows, selected_physical_head, u):
    if (not isinstance(parent_head, np.ndarray) or parent_head.dtype != np.float32
            or parent_head.ndim != 1 or not np.isfinite(parent_head).all()):
        raise ValueError('parent head')
    if (not isinstance(rows, np.ndarray) or rows.dtype != np.int64 or rows.ndim != 1
            or rows.size < 1 or np.any(rows < 0) or np.any(rows >= parent_head.size)
            or not np.all(np.diff(rows) > 0)):
        raise ValueError('head rows')
    checked(selected_physical_head, (rows.size,), 'selected physical head')
    scale = reciprocal_scale(u)
    out = parent_head.copy()
    with np.errstate(over='ignore', invalid='ignore'):
        out[rows] = np.add(parent_head[rows].astype(np.float64),
                           np.multiply(scale-1.0, selected_physical_head)).astype(np.float32)
    if not np.isfinite(out).all():
        raise ValueError('nonfinite stored head')
    return out, scale


def fraction_record(x):
    if type(x) is not F:
        raise TypeError('exact fraction required')
    p = 10**18
    lo = x.numerator*p // x.denominator
    hi = -((-x.numerator*p)//x.denominator)
    def dec(integer):
        sign = '-' if integer < 0 else ''
        integer = abs(integer)
        return sign + str(integer//p) + '.' + str(integer%p).zfill(18)
    return {'numerator_hex': hex(x.numerator), 'denominator_hex': hex(x.denominator),
            'decimal_lower': dec(lo), 'decimal_upper': dec(hi)}


def serializable(value):
    if type(value) is F:
        return fraction_record(value)
    if isinstance(value, dict):
        return {key: serializable(item) for key,item in value.items()}
    if isinstance(value, (tuple,list)):
        return [serializable(item) for item in value]
    return value
