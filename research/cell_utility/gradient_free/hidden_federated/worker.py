"""Shard server. No data reads except the channel inherited from the measuring process."""
import socket
import sys

import numpy as np
from threadpoolctl import threadpool_info

import hybrid as h
from ..hidden_fit import projection as p
from . import wire as w


def signed(classes, local, splits):
    if (splits.shape != (w.K, 8) or not np.isin(splits, [-1, 1]).all()
            or not np.all(splits.sum(axis=0) == 0) or np.any(local >= 3)):
        raise ValueError("bad codebook")
    n = len(classes)
    sign = np.full((n, w.H), -1.)
    sign[np.arange(n), classes] = 1.
    starts = 10+3*classes.astype(int)
    sign[np.arange(n)[:, None], starts[:, None]+np.arange(3)] = 0.
    sign[np.arange(n), starts+local] = 1.
    sign[:, 40:] = splits[classes]
    return sign


def components(x, y, b, readout):
    z = h.hidden(x, b)
    residual = z @ readout-y
    direction = (residual @ readout[:-1].T)*(1.-z[:, :-1]**2)
    return x.T @ direction, z.T @ residual


def refresh(previous, current):
    before, value = previous.ravel(), current.ravel()
    change = np.abs(value-before)
    order = np.argsort(-change, kind="stable")[:w.TOP]
    before[order] = value[order]
    return order.astype(w.U2).tobytes()+w.binary(value[order])


class Shard:
    def __init__(self):
        self.x = None
        self.key = None

    def process(self, mode, step, seed, data):
        if mode == w.HELLO:
            if any(item["num_threads"] != 1 for item in threadpool_info()):
                raise RuntimeError("workers require single-thread BLAS")
            return b""
        if mode == w.INSTALL:
            if self.x is not None:
                raise ValueError("duplicate shard installation")
            n, total = w.SHAPE.unpack_from(data)
            if not 0 < n <= total or len(data) != w.SHAPE.size+n*(w.D*8+1):
                raise ValueError("bad installation")
            classes = np.frombuffer(data, dtype=np.uint8, count=n, offset=len(data)-n)
            features = np.frombuffer(data, dtype=w.F8, count=n*w.D,
                                     offset=w.SHAPE.size).reshape(n, w.D)
            if (classes >= w.K).any() or not np.isfinite(features).all():
                raise ValueError("bad shard")
            self.classes, self.x, self.total, self.y = classes, features, total, np.eye(w.K)[classes]
            return b""
        if self.x is None:
            raise ValueError("missing shard")
        if mode in (w.SYNC, w.LOCAL):
            b, head = w.attributes(data)
            if step == 0:
                self.key = mode, seed, 0
                self.adam = [(np.zeros_like(v), np.zeros_like(v)) for v in (b, head)]
            if self.key != (mode, seed, step):
                raise ValueError("unordered optimizer step")
            self.key = mode, seed, step+1
            if mode == w.SYNC:
                db, dh = components(self.x, self.y, b, head)
                return w.binary(db)+w.binary(dh)
            b, head = b.copy(), head.copy()
            for sub in range(8):
                grads = components(self.x, self.y, b, head)
                regularized = tuple(g/len(self.x)+v/self.total for g, v in zip(grads, (b, head), strict=True))
                h.adam((b, head), regularized, self.adam, step*8+sub+1)
            return w.binary(b)+w.binary(head)
        if mode in (w.FULL, w.SHORT, w.SPARSE):
            if step != 0 or len(data) != len(self.x)+80:
                raise ValueError("bad assignment")
            splits = np.frombuffer(data[:80], dtype=np.int8).reshape(w.K, 8)
            local = np.frombuffer(data[80:], dtype=np.uint8)
            code = signed(self.classes, local, splits)
            self.bounds = p.bounds(code)
            self.mode = mode
            self.key = w.PROJECT, seed, 0
            gram = self.x.T @ self.x
            self.cache = np.ascontiguousarray(self.x.T @ code)
            return w.binary(gram[np.triu_indices(w.D)])+w.binary(self.cache)
        if mode != w.PROJECT or self.key != (w.PROJECT, seed, step):
            raise ValueError("stale projection request")
        last = 48 if self.mode == w.FULL else 8
        if step > last or len(data) != w.ROWS*8:
            raise ValueError("projection budget")
        self.key = w.PROJECT, seed, step+1
        b = np.frombuffer(data, dtype=w.F8).reshape(w.D, w.H)
        pre = self.x @ b
        target = np.clip(pre, *self.bounds)
        chunks = [w.binary([np.sum((pre-target)**2)])]
        if step < last:
            cross = self.x.T @ target
            chunks.append(refresh(self.cache, cross) if self.mode == w.SPARSE else w.binary(cross))
        if step in p.ROUNDS:
            for scale in p.SCALES:
                z = h.hidden(self.x, scale*b)
                chunks.extend((w.binary((z.T @ z)[np.triu_indices(w.H+1)]), w.binary(z.T @ self.y)))
        return b"".join(chunks)


def main(fd):
    with socket.socket(fileno=fd) as sock:
        shard = Shard()
        while True:
            try:
                mode, step, seed, message = w.receive(sock, 0)
            except EOFError:
                return
            response = shard.process(mode, step, seed, message)
            w.send(sock, mode, 1, step, seed, response)


if __name__ == "__main__":
    main(int(sys.argv[1]))
