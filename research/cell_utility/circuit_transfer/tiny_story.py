"""A narrow, read-only Stories260K forward pass. No network or object loading."""
import hashlib
import math
from pathlib import Path
import struct

import numpy as np

PINS = {
    "stories260K.bin": "b0a507e7ad0f626624f17112325e66691f9076d622e1d3274d103d00299f2696",
    "tok512.bin": "037cb335abb25d1fa9e8ecae30ed2a3a8ace9302862ebcdc05d51a6bbb10c312",
    "run.c": "9c4f2d5c6ae01b71726d1cc37530d71e60bff0ec7cc012565f16a43c1ca658bd",
}


def checked(root, name):
    b = (Path(root) / name).read_bytes()
    if hashlib.sha256(b).hexdigest() != PINS[name]:
        raise ValueError("wrong public object " + name)
    return b


class Tokens:
    def __init__(self, root):
        b = checked(root, "tok512.bin")
        self.raw, self.score = [], []
        off = 4
        for _ in range(512):
            score, n = struct.unpack_from("<fi", b, off)
            self.raw.append(b[off+8:off+8+n])
            self.score.append(score)
            off += n+8
        self.id = {v: i for i, v in enumerate(self.raw)}
        if len(self.id) != 512 or off != len(b):
            raise ValueError("unexpected token table")

    def encode(self, text):
        if not isinstance(text, str) or "\x00" in text:
            raise ValueError("plain non-NUL text only")
        ids = [1]
        if text:
            ids.append(self.id[b" "])
        for c in text:
            b = c.encode()
            if b in self.id:
                ids.append(self.id[b])
            else:
                ids.extend(3+v for v in b)
        while True:
            best = -math.inf
            for i, (u, v) in enumerate(zip(ids, ids[1:])):
                k = self.id.get(self.raw[u] + self.raw[v])
                if k is not None and self.score[k] > best:
                    at, chosen, best = i, k, self.score[k]
            if best == -math.inf:
                return ids
            ids[at:at+2] = [chosen]

    def piece(self, k):
        return bytes([k-3]) if 3 <= k < 259 else self.raw[k]


def rms(x):
    return np.sqrt(np.mean(x*x, axis=-1, keepdims=True)+1.e-5)


def rotate(x):
    n = len(x)
    z = x.reshape(n, -1, 4, 2)
    phase = np.arange(n)[:, None, None] * np.power(1.e4, -np.arange(4)/4)
    a, b = np.cos(phase), np.sin(phase)
    u, v = z[..., 0], z[..., 1]
    return np.stack([a*u-b*v, b*u+a*v], axis=-1).reshape(n, -1, 8)


def attend(q, k, v):
    n = len(q)
    q = rotate(q).transpose(1, 0, 2)
    k = rotate(k).transpose(1, 2, 0).repeat(2, axis=0)
    v = v.reshape(n, 4, 8).transpose(1, 0, 2).repeat(2, axis=0)
    scores = (q @ k) / math.sqrt(8)
    scores[:, np.triu_indices(n, 1)[0], np.triu_indices(n, 1)[1]] = -np.inf
    p = np.exp(scores - scores.max(axis=-1, keepdims=True))
    return ((p/p.sum(axis=-1, keepdims=True)) @ v).transpose(1, 0, 2).reshape(n, 64)


class Network:
    def __init__(self, root):
        b = checked(root, "stories260K.bin")
        if struct.unpack_from("<7i", b) != (64, 172, 5, 8, 4, 512, 512):
            raise ValueError("unexpected network")
        w = np.frombuffer(b, "<f4", offset=28).astype(np.float64)
        w.flags.writeable = False
        off = 0

        def read(*shape):
            nonlocal off
            base = off
            off += math.prod(shape)
            return w[base:off].reshape(shape)

        self.embed = read(512, 64)
        self.att_norm = read(5, 64)
        self.q, self.k, self.v, self.o = (read(5, size, 64) for size in (64, 32, 32, 64))
        self.mlp_norm = read(5, 64)
        self.gate = read(5, 172, 64)
        self.down = read(5, 64, 172)
        self.up = read(5, 172, 64)
        self.gamma = read(64)
        self.unembed = self.embed*self.gamma
        self.unembed.flags.writeable = False
        self.parameters = off
        if off+4096 != len(w):
            raise ValueError("unexpected rotary cache")

    def forward(self, ids, delta=None):
        ids = np.asarray(ids)
        if (ids.ndim != 1 or not 1 <= len(ids) <= 512 or ids.dtype.kind not in "iu"
                or np.any(ids < 0) or np.any(ids >= 512)):
            raise ValueError("invalid context")
        if delta is not None and (delta.shape != (172, 64) or not np.isfinite(delta).all()):
            raise ValueError("invalid last down projection update")
        h = self.embed[ids]
        for i in range(5):
            x = h/rms(h)*self.att_norm[i]
            a = attend(x @ self.q[i].T, x @ self.k[i].T, x @ self.v[i].T)
            h = h + a @ self.o[i].T
            x = h/rms(h)*self.mlp_norm[i]
            z = x @ self.gate[i].T
            key = z/(1+np.exp(-z)) * (x @ self.up[i].T)
            weight = self.down[i].T
            if i == 4 and delta is not None:
                weight = weight + delta
            h = h + key @ weight
        return key, h

    def logits(self, h):
        return (h/rms(h)) @ self.unembed.T
