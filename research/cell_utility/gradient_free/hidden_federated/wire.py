"""Length-delimited, single-session frames over inherited Unix socketpairs."""
import os
import socket
from struct import Struct
import subprocess
import sys

import numpy as np

D, H, K = 97, 48, 10
HEAD = Struct("!BBHII")
SHAPE = Struct("!II")
HELLO, INSTALL, SYNC, LOCAL, FULL, SHORT, SPARSE, PROJECT = range(8)
LIMIT = 16*1024**2
F8, U2 = np.dtype("<f8"), np.dtype("<u2")
ROWS = D*H
WEIGHTS = ROWS+(H+1)*K
TOP = ROWS//4


def binary(a):
    return np.ascontiguousarray(a, dtype=F8).tobytes()


def send(sock, tag, reply, step, seed, payload):
    if len(payload) > LIMIT:
        raise ValueError("oversize message")
    sock.sendall(HEAD.pack(tag, reply, step, seed, len(payload))+payload)
    return HEAD.size+len(payload)


def read(sock, size):
    out = bytearray(size)
    view = memoryview(out)
    while view:
        count = sock.recv_into(view)
        if not count:
            raise EOFError("incomplete frame")
        view = view[count:]
    return bytes(out)


def receive(sock, reply):
    tag, flag, step, seed, length = HEAD.unpack(read(sock, HEAD.size))
    if flag != reply or length > LIMIT or tag > PROJECT:
        raise ValueError("bad framing")
    return tag, step, seed, read(sock, length)


def attributes(data):
    if len(data) != WEIGHTS*8:
        raise ValueError("wrong weight count")
    a = np.frombuffer(data, dtype=F8)
    if not np.isfinite(a).all():
        raise ValueError("nonfinite model")
    return a[:ROWS].reshape(D, H), a[ROWS:].reshape(H+1, K)


class Pool:
    """One process per shard. Each child inherits only its own anonymous socket endpoint."""
    def __init__(self, size):
        self.size = size
        self.endpoints, self.children = [], []
        self.reset()

    def reset(self):
        self.traffic = dict(up=0, down=0, exchanges=0)

    def __enter__(self):
        env = os.environ.copy()
        for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                    "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS"):
            env[key] = "1"
        try:
            for _ in range(self.size):
                owner, child = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
                owner.settimeout(120.)
                self.endpoints.append(owner)
                with child:
                    fd = child.fileno()
                    proc = subprocess.Popen([sys.executable, "-B", "-m",
                                             "gradient_free.hidden_federated.worker", str(fd)],
                                            env=env, stdin=subprocess.DEVNULL, pass_fds=(fd,))
                    self.children.append(proc)
            self.call(HELLO, 0, 0, b"")
            return self
        except BaseException:
            self.close()
            raise

    def close(self):
        for sock in self.endpoints:
            sock.close()
        statuses = []
        for child in self.children:
            try:
                statuses.append(child.wait(timeout=20.))
            except subprocess.TimeoutExpired:
                child.terminate()
                statuses.append(child.wait(timeout=20.))
        return statuses

    def __exit__(self, exc_type, *unused):
        if any(self.close()) and exc_type is None:
            raise RuntimeError("worker did not exit cleanly")

    def call(self, mode, step, seed, messages):
        if isinstance(messages, bytes):
            messages = [messages]*self.size
        if len(messages) != self.size:
            raise ValueError("wrong shard count")
        for sock, body in zip(self.endpoints, messages, strict=True):
            self.traffic["down"] += send(sock, mode, 0, step, seed, body)
        results = []
        for sock in self.endpoints:
            tag, number, key, payload = receive(sock, 1)
            if (tag, number, key) != (mode, step, seed):
                raise ValueError("mismatched response")
            self.traffic["up"] += HEAD.size+len(payload)
            results.append(payload)
        self.traffic["exchanges"] += 1
        return results

    def install(self, x, y, shards):
        bodies = []
        for ids in shards:
            classes = y[ids].argmax(axis=1).astype(np.uint8)
            bodies.append(SHAPE.pack(len(ids), len(x))+binary(x[ids])+classes.tobytes())
        if any(self.call(INSTALL, 0, 0, bodies)):
            raise ValueError("invalid installation response")
