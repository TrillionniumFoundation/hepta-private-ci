"""Lossless projection of already decoded values; no scientific arithmetic."""
from fractions import Fraction
import hashlib
import json
import math
import struct


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def f64(value):
    need(type(value) is float and math.isfinite(value), 'Original finite F64 scalar')
    return struct.pack('<d', value).hex()


def native_word(value):
    need(type(value) is str and len(value) == 16
         and all(c in '0123456789abcdef' for c in value), 'Original native BE F64 word')
    raw = bytes.fromhex(value)
    need(math.isfinite(struct.unpack('>d', raw)[0]), 'Finite original native word')
    return raw[::-1].hex()


def array_words(value, count):
    # NumPy appears only in the inherited inert decoder. No numerical ufunc runs.
    import rm_graph
    need(type(value) is rm_graph.np.ndarray and value.dtype.str == '<f8'
         and value.shape == (count,) and not value.flags.writeable,
         'Exact immutable saved F64 vector')
    raw = value.tobytes(order='C')
    need(len(raw) == 8 * count, 'Whole vector byte extent')
    out = [raw[i:i + 8].hex() for i in range(0, len(raw), 8)]
    need(all(math.isfinite(struct.unpack('<d', bytes.fromhex(w))[0]) for w in out),
         'Finite saved vector words')
    return out


def scalar(value):
    if type(value) is Fraction:
        return {'fraction': [str(value.numerator), str(value.denominator)]}
    return {'f64_le': f64(value)}


def project(value):
    if type(value) is float:
        return {'f64_le': f64(value)}
    if type(value) is Fraction:
        return scalar(value)
    if type(value) is bytes:
        return {'bytes_hex': value.hex()}
    if type(value) in (tuple, list):
        return [project(v) for v in value]
    if type(value) is dict:
        need(all(type(k) is str for k in value), 'String-key source metadata only')
        return {k: project(v) for k, v in value.items()}
    if value is None or type(value) in (str, bool, int):
        return value
    raise TypeError('Unregistered metadata projection: ' + type(value).__name__)


def encoded(value):
    return (json.dumps(project(value), sort_keys=True, separators=(',', ':'),
                       ensure_ascii=True, allow_nan=False) + '\n').encode('ascii')


def same(left, right, message):
    need(encoded(left) == encoded(right), message)


def cell(value, count, normalized):
    need(type(value) is dict and value['normalized'] is normalized
         and f64(value['eta']) == f64(4.0), 'Frozen eta4 and raw/normalized meaning')
    logs = array_words(value['log_words'], count)
    # Preserve actual returned words, never substitute a new point evaluation.
    diagnostic = {'value': f64(value['value']), 'raw_value': f64(value['raw_value']),
        'zero_value': f64(value['zero_value']), 'values': array_words(value['values'], count),
        'log_words': logs, 'posterior': array_words(value['posterior'], count),
        'prior': array_words(value['prior'], count), 'normalized': normalized}
    return logs, diagnostic
