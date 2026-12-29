"""QRS1: packed triangular float64 QR summaries with run-coded row IDs.

The default retains all float64 bits, including the signs of structural zeros.
For a centered response only, centered=True replaces its last column by
minus the accurately summed prefix. That option is not bit preserving.
"""
import math
import operator
import struct

import numpy as np

_HEADER = struct.Struct("<4sBHHIIHd")


def _put(buf, number):
    while number >= 128:
        buf.append((number & 127) | 128)
        number >>= 7
    buf.append(number)


def _runs(row_ids):
    ranges = []
    for raw in row_ids:
        x = operator.index(raw)
        if x < 0 or x >= 1 << 63 or (ranges and x < ranges[-1][1]):
            raise ValueError("expected sorted unique nonnegative int64 row IDs")
        if ranges and x == ranges[-1][1]:
            ranges[-1][1] += 1
        else:
            ranges.append([x,x+1])
    return ranges


def encode(summary, centered=False):
    """Encode an upstream Summary. The caller explicitly opts into zero-sum coding."""
    r = np.asarray(summary.r, dtype="<f8")
    rhs = np.asarray(summary.rhs, dtype="<f8")
    m,d = r.shape
    n = len(summary.row_ids)
    k = rhs.shape[1]
    residual = float(summary.residual_squared)
    coord = summary.coordinate_id.encode("utf-8")
    if not (m == min(n,d) > 0 and rhs.shape == (m,k) and k >= 2 and coord
            and np.isfinite(r).all() and np.isfinite(rhs).all()
            and math.isfinite(residual) and residual >= 0):
        raise ValueError("incompatible summary")
    if centered and any(abs(math.fsum(row)) > 1e-10*k for row in rhs):
        raise ValueError("zero-sum encoding requires centered responses")
    below = np.tril_indices(m, -1)
    if np.any(r[below] != 0):
        raise ValueError("expected an upper trapezoid")
    # Most QR sign conventions flip an entire row. Preserve mixed signs too.
    signs = np.signbit(r[below])
    row_signs = np.signbit(r[1:,0])
    mixed = not np.array_equal(signs, row_signs[below[0]-1])
    mask = np.packbits(signs if mixed else row_signs, bitorder="little")
    flags = int(bool(centered)) | (int(mixed) << 1)
    runs = _runs(summary.row_ids)
    out = bytearray(_HEADER.pack(b"QRS1",flags,d,k,n,len(runs),len(coord),residual))
    out.extend(coord)
    origin = 0
    for start,end in runs:
        _put(out,start-origin)
        _put(out,end-start)
        origin = end
    out.extend(mask.tobytes())
    out.extend(r[np.triu_indices(m, 0, d)].tobytes())
    out.extend(rhs[:,:k-1 if centered else k].tobytes(order="C"))
    return bytes(out)


def decode(blob, qr):
    """Return an immutable float64 Summary constructed by the injected QR module."""
    magic,flags,d,k,n,count,length,residual = _HEADER.unpack_from(blob)
    if magic != b"QRS1" or flags > 3 or min(d,n,length,count) == 0 or k < 2:
        raise ValueError("unsupported header")
    pos = _HEADER.size
    coord = bytes(blob[pos:pos+length]).decode("utf-8")
    pos += length

    def number():
        nonlocal pos
        value = 0
        for shift in range(0,63,7):
            digit = blob[pos]
            pos += 1
            value |= (digit & 127) << shift
            if digit < 128:
                return value
        raise ValueError("row range")

    ids = []
    origin = 0
    for j in range(count):
        gap = number()
        span = number()
        if not span or (j and not gap) or len(ids)+span > n or origin+gap+span > 1 << 63:
            raise ValueError("noncanonical run")
        ids.extend(range(origin+gap,origin+gap+span))
        origin += gap+span
    m = min(d,n)
    centered = flags & 1
    bits = m*(m-1)//2 if flags & 2 else m-1
    octets = (bits+7)//8
    upper = d*m-m*(m-1)//2
    if len(ids) != n or len(blob) != pos+octets+8*(upper+m*(k-centered)):
        raise ValueError("inconsistent dimensions")
    mask = np.unpackbits(np.frombuffer(blob, "u1", octets, pos), bitorder="little")[:bits]
    pos += octets
    r = np.zeros((m,d), dtype=np.float64)
    below = np.tril_indices(m, -1)
    negative = mask if flags & 2 else mask[below[0]-1]
    r[below] = np.where(negative, -0.0, 0.0)
    r[np.triu_indices(m,0,d)] = np.frombuffer(blob,"<f8",upper,pos)
    pos += 8*upper
    rhs = np.empty((m,k),dtype=np.float64)
    rhs[:,:k-centered] = np.frombuffer(blob,"<f8",offset=pos).reshape(m,k-centered)
    if centered:
        rhs[:,-1] = [-math.fsum(row) for row in rhs[:,:-1]]
    r.flags.writeable = False
    rhs.flags.writeable = False
    return qr.Summary(r, rhs, residual, tuple(ids), coord)
