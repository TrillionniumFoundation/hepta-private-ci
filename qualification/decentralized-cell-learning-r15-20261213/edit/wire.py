"""A measured lab link between trusted Python peers on this machine."""
from hashlib import sha256
import os
import socket
import struct
import sys
import zlib

for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[name] = '1'
import numpy as np
import residual

if not __debug__:
    raise RuntimeError('assertions required')
HEADER = struct.Struct('<IIc')
WEIGHTS = np.left_shift(np.uint64(1), np.arange(61, dtype=np.uint64))
A, B = np.triu_indices(61, 1)
WIDTH = 48


def send(s, version, kind, data=b''):
    head = HEADER.pack(len(data), version, kind)
    packet = head + data + sha256(head+data).digest()
    s.sendall(packet)
    return len(packet)


def receive(s):
    raw = s.recv(HEADER.size, socket.MSG_WAITALL)
    n, version, kind = HEADER.unpack(raw)
    if n > 2_000_000:
        raise ValueError('unexpected payload size')
    part = s.recv(n+32, socket.MSG_WAITALL)
    if len(part) != n+32 or sha256(raw+part[:-32]).digest() != part[-32:]:
        raise ValueError('truncated or inconsistent frame')
    return version, kind, part[:-32], len(part)+len(raw)


def quant(w, bits):
    if bits == 64:
        return w.astype('<f8', copy=False).tobytes()
    largest = np.abs(w).max(axis=0)
    top = (1 << (bits - 1)) - 1
    e = np.floor(np.log2(top/np.maximum(1e-10, largest)))
    assert np.max(np.abs(e)) < 64
    q = np.rint(w * np.exp2(e))
    assert np.max(np.abs(q)) <= top
    return e.astype('i1').tobytes() + q.astype(f'<i{bits//8}').tobytes()


def dequant(data, rows, cols, bits):
    if bits == 64:
        return np.frombuffer(data, '<f8').reshape(rows, cols), None
    unit = np.exp2(-np.frombuffer(data, 'i1', cols).astype(float))
    q = np.frombuffer(data, f'<i{bits//8}', offset=cols).reshape(rows, cols)
    return q*unit, unit/2


def offsets(data):
    k, n, nc = struct.unpack_from('<HHB', data)
    return k, n, nc, 5+2*k+2*(62+k)+nc


def encode(data, direct, bits):
    if bits == 64:
        return data
    if direct:
        _, n, nc, off = offsets(data)
        return data[:off] + quant(np.frombuffer(data, '<f8', offset=off).reshape(n, nc), bits)
    w = np.frombuffer(data, '<f8')
    return quant(w[:62*WIDTH].reshape(62, WIDTH), bits) + quant(w[62*WIDTH:].reshape(WIDTH, 27), bits)


def decode(data, direct, bits):
    if not direct:
        cut = WIDTH*(62*(bits//8)+(bits != 64))
        return (*dequant(data[:cut], 62, WIDTH, bits), *dequant(data[cut:], WIDTH, 27, bits))
    k, n, nc, off = offsets(data)
    ids = np.frombuffer(data, '<u2', k, 5).astype(int)-62
    idx = np.frombuffer(data, '<u2', 62+k, 5+2*k)
    cls = np.frombuffer(data, 'u1', nc, off-nc)
    mat, radius = dequant(data[off:], n, nc, bits)
    w = np.zeros((n+1, 27))
    w[1:, cls] = mat
    err = np.zeros(27)
    if radius is not None:
        err[cls] = radius
    return (A[ids], B[ids], w[idx], err)


def packet(raw, direct, bits, compress=True):
    body = []
    for b, data in raw.items():
        item = encode(data, direct, bits)
        body.extend((struct.pack('<BI', b, len(item)), item))
    combined = b''.join(body)
    return zlib.compress(combined, 1) if compress else combined


def install(record, body, direct, bits, compress=True):
    src = zlib.decompress(body) if compress else body
    pos = 0
    while pos < len(src):
        b, n = struct.unpack_from('<BI', src, pos)
        record[b] = decode(src[pos+5:pos+5+n], direct, bits)
        pos += n+5
    assert pos == len(src)


def evaluate(net, direct, x, bounded=False):
    z = np.empty((len(x), 27))
    if bounded:
        err = np.zeros_like(z)
    if direct:
        gates = x[:, 47]
        for b in (0, 1):
            which = gates == b
            if not np.any(which):
                continue
            a, c, w, radius = net[b]
            v = x[which]
            f = np.column_stack([v, np.ones(len(v)), v[:, a]*v[:, c]])
            z[which] = f @ w
            if bounded:
                err[which] = f.sum(1, keepdims=True)*radius
    else:
        a, ra, b, rb = net[0]
        f = np.column_stack([x, np.ones(len(x))])
        u = f @ a
        h = np.tanh(u)
        z[:] = h @ b
        if bounded:
            delta = f.sum(1, keepdims=True)*ra
            slope = 1 - np.tanh(np.maximum(np.abs(u)-delta, 0))**2
            dh = np.minimum(slope*delta, 1+np.abs(h))
            err[:] = dh @ (np.abs(b)+rb) + np.abs(h).sum(1, keepdims=True)*rb
    p = z.argmax(1).astype('u1')
    if not bounded:
        return p
    u = np.arange(len(p))
    high = z+err
    high[u, p] = -np.inf
    unsure = z[u, p]-err[u, p] <= high.max(1)+1e-9
    return p, unsure


def bits_to_x(masks):
    return ((masks[:, None] & WEIGHTS) != 0).astype('u1')


def remote(peer, version, masks):
    keys, inv = np.unique(masks, return_inverse=True)
    blob = zlib.compress(keys.astype('<u8').tobytes(), 1)
    send(peer, version, b'?', blob)
    v, kind, data, _ = receive(peer)
    assert (v, kind) == (version, b'!')
    return np.frombuffer(data, 'u1')[inv], len(keys)


def server(s):
    """No training records, archive modules or held-out labels are loaded here."""
    last = -1
    while True:
        v, kind, data, _ = receive(s)
        if v <= last:
            raise ValueError('non-monotone sequence')
        last = v
        if kind == b'X':
            break
        if kind == b'I':
            masks = np.frombuffer(data, '<u8')
            x = bits_to_x(masks)
            cache = {}
            bases = {}
            send(s, v, b'K')
            continue
        direct, bits, policy = struct.unpack_from('<BBB', data)
        n = k = hard = 0
        prior = b''
        if bits == 0:
            p, k = remote(s, v, masks)
            n = len(p)
        else:
            current = cache.setdefault((direct, bits, policy), {})
            if policy in (3, 4):
                prior_frames = bases.setdefault((direct, bits, policy), {})
                patch = residual.unpack(prior_frames, data[3:], direct, policy == 4)
                current.update({b: decode(frame, direct, bits) for b, frame in patch.items()})
            else:
                install(current, data[3:], direct, bits, policy != 5)
            if bits == 64:
                p = evaluate(current, direct, x)
            else:
                p, uncertain = evaluate(current, direct, x, True)
                n = int(uncertain.sum())
                if n:
                    prior = p.tobytes()
                    if policy == 1:
                        p[uncertain], k = remote(s, v, masks[uncertain])
                    elif policy in (3, 4):
                        send(s, v, b'R')
                        vv, typ, blob, _ = receive(s)
                        assert vv == v and typ == b'!'
                        sharp = residual.refine(prior_frames, blob, direct, decode)
                        again, uncertain2 = evaluate(sharp, direct, x[uncertain], True)
                        p[uncertain] = again
                        uncertain[uncertain] = uncertain2
                        hard = int(uncertain.sum())
                    if policy != 1 and uncertain.any():
                        send(s, v, b'F')
                        vv, typ, packet_body, _ = receive(s)
                        assert vv == v and typ == b'!'
                        whole = {}
                        install(whole, packet_body, direct, 64)
                        p[uncertain] = evaluate(whole, direct, x[uncertain])
        # A single digest suffices for validation by the harness. To avoid reading
        # labels or returning all actions, compare uncorrected choices by digest too.
        prior_tag = sha256(prior or p.tobytes()).digest()
        counts = struct.pack('<II', n, k) if '--first' in sys.argv else struct.pack('<III', n, k, hard)
        body = counts + prior_tag + sha256(p.tobytes()).digest()
        send(s, v, b'K', body)


if __name__ == '__main__':
    with socket.socket(fileno=int(sys.argv[1])) as conn:
        server(conn)
