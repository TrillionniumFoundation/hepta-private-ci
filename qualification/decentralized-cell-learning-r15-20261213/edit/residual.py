"""Refine a rounded 16-bit model without sending any query features."""
from hashlib import sha256
import struct
import zlib
import numpy as np


def segments(data, direct, bits):
    if direct:
        k, n, nc = struct.unpack_from('<HHB', data)
        p = 5+2*k+2*(62+k)+nc
        yield p, n, nc
    else:
        yield 0, 62, 48
        yield 48*(62*(bits//8)+(bits != 64)), 48, 27


def pieces(value, pos, n, c):
    scale = np.exp2(-np.frombuffer(value, 'i1', c, pos).astype(float))
    codes = np.frombuffer(value, '<i2', n*c, pos+c).reshape(n, c)
    return scale, codes


def extra(network, cache, direct):
    """Send one byte for each original 16-bit coefficient, with no repeated header."""
    out = []
    for b, model in sorted(network.items()):
        coarse = cache[b]
        for (p,n,c), (q,_,_) in zip(segments(model, direct, 64),
                                    segments(coarse, direct, 16), strict=True):
            orig = np.frombuffer(model, '<f8', n*c, p).reshape(n,c)
            unit, codes = pieces(coarse, q, n, c)
            delta = orig/unit-codes
            if np.abs(delta).max() > .5:
                raise ValueError('stale model')
            refinement = np.clip(np.floor((delta+.5)*256), 0, 255)
            out.append(refinement.astype('u1').tobytes())
    return b''.join(out)


def refine(cache, data, direct, decode):
    """Refine only a temporary view. The next temporal update references coarse bytes."""
    out = {}
    start = 0
    for b, coarse in sorted(cache.items()):
        mats = []
        for pos, n, c in segments(coarse, direct, 16):
            unit, codes = pieces(coarse, pos, n, c)
            u = np.frombuffer(data, 'u1', n*c, start).reshape(n,c)
            start += n*c
            mats.append((codes+(u.astype(float)-127.5)/256)*unit)
        if direct:
            a, c, _, radius = decode(coarse, True, 16)
            k, n, nc = struct.unpack_from('<HHB', coarse)
            idx = np.frombuffer(coarse, '<u2', 62+k, 5+2*k)
            labels = np.frombuffer(coarse, 'u1', nc, pos-nc)
            w = np.zeros((n+1, 27))
            w[1:, labels] = mats[0]
            out[b] = (a, c, w[idx], radius/256)
        else:
            _, ra, _, rb = decode(coarse, False, 16)
            out[b] = (mats[0], ra/256, mats[1], rb/256)
    assert start == len(data)
    return out


def mapped(old, head):
    """Align coefficients by the first current feature in each equivalence class."""
    k0, n0, c0 = struct.unpack_from('<HHB', old)
    k, n, nc = struct.unpack_from('<HHB', head)
    m0 = np.frombuffer(old, '<u2', 62+k0, 5+2*k0)
    m = np.frombuffer(head, '<u2', 62+k, 5+2*k)
    old_ids = np.frombuffer(old, '<u2', k0, 5)
    ids = np.frombuffer(head, '<u2', k, 5)
    group = np.zeros(1892, dtype=np.int32)
    group[:62], group[old_ids] = m0[:62], m0[62:]
    select = np.r_[np.arange(62), ids]
    reps = np.full(n+1, 1892, dtype=np.int32)
    np.minimum.at(reps, m, select)
    positions = group[reps[1:]]
    head_pos = 5+2*k+2*(62+k)
    before = 5+2*k0+2*(62+k0)
    old_class = np.frombuffer(old, 'u1', c0, before)
    cols = np.frombuffer(head, 'u1', nc, head_pos)
    unit, codes = pieces(old, before+c0, n0, c0)
    full = np.zeros((n0+1, 27))
    full[1:, old_class] = codes*unit
    return full[positions][:, cols]


def diff(wire, prior, direct, undo):
    body = bytearray(wire)
    for p,n,c in segments(wire, direct, 16):
        unit, coded = pieces(wire, p, n, c)
        if not prior:
            predictor = 0
        elif direct:
            predictor = np.rint(mapped(prior, wire)/unit).astype('<i2')
        else:
            old_unit, old_codes = pieces(prior, p, n, c)
            predictor = np.rint(old_codes*old_unit/unit).astype('<i2')
        if undo:
            lanes = np.frombuffer(wire, 'u1', 2*n*c, p+c).reshape(2,-1)
            restored = lanes.T.copy().view('<i2').reshape(n,c) + predictor
            blob = restored.astype('<i2', copy=False).tobytes()
        else:
            raw = (coded - predictor).astype('<i2', copy=False)
            blob = raw.view('u1').reshape(-1, 2).T.tobytes()
        body[p+c:p+c+2*n*c] = blob
    return bytes(body)


def base(cache):
    return sha256(b''.join(struct.pack('<BI', k, len(v))+v for k,v in sorted(cache.items()))).digest()


def transmit(cache, changed, direct, delta):
    packed = [base(cache)]
    for b, record in changed.items():
        data = diff(record, cache.get(b), direct, False) if delta else record
        packed.extend([struct.pack('<BI', b, len(data)), data])
    cache.update(changed)
    return zlib.compress(b''.join(packed), 1)


def unpack(cache, packet, direct, delta):
    src = zlib.decompress(packet)
    if src[:32] != base(cache):
        raise ValueError('mismatched predecessor')
    j = 32
    patch = {}
    while j < len(src):
        b, n = struct.unpack_from('<BI', src, j)
        part = src[j+5:j+5+n]
        patch[b] = diff(part, cache.get(b), direct, True) if delta else part
        j += 5+n
    assert len(src)==j
    cache.update(patch)
    return patch
