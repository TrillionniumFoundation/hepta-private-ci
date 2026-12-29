"""Explicit public JSON projection; typed originals stay in phase stores."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import numpy as np
from actor72_io import write


def project(value):
    visits = 0
    def walk(x, depth):
        nonlocal visits
        visits += 1
        if visits > 300000 or depth > 64:
            raise ValueError('Bounded compact public projection, never a full endpoint graph')
        if x is None or type(x) in (str, bool, int, float):
            return x
        if type(x) is Fraction:
            return {'numerator': str(x.numerator), 'denominator': str(x.denominator)}
        if type(x) is np.ndarray:
            if x.dtype.hasobject or x.ndim > 8 or x.nbytes > 4 << 20:
                raise ValueError('Bounded exact compact array projection')
            a = np.ascontiguousarray(x); raw = a.tobytes()
            return {'schema': 'ndu.modal4.public-array-words.v1', 'dtype': a.dtype.str,
                    'shape': list(a.shape), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
                    'data_hex': raw.hex(), 'typed_original_retained_separately': True}
        if isinstance(x, np.generic):
            a = np.asarray(x)
            return {'schema': 'ndu.modal4.public-scalar-word.v1',
                    'dtype': a.dtype.str, 'word_hex': a.tobytes().hex()}
        if type(x) is bytes:
            return {'schema': 'ndu.modal4.public-bytes.v1', 'bytes': len(x),
                    'sha256': hashlib.sha256(x).hexdigest(), 'data_hex': x.hex()}
        if type(x) in (tuple, list):
            return [walk(v, depth+1) for v in x]
        if type(x) is dict and all(type(k) is str for k in x):
            return {k: walk(v, depth+1) for k, v in x.items()}
        raise TypeError('Public projection accepts no opaque owner, runtime, Path, or tuple-key map')
    return walk(value, 0)


def save(path, value):
    raw = (json.dumps(project(value), sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    if len(raw) > 16 << 20:
        raise ValueError('Compact complete JSON byte cap')
    return write(Path(path), raw)
