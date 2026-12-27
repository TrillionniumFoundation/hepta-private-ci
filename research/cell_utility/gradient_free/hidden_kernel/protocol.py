"""Task packets and packed symmetric statistics. Little-endian float64 tensors."""
from struct import Struct

import numpy as np

from ..hidden_federated import wire as w
from ..hidden_stream import protocol as p
from . import kernel as k

CONFIG = Struct("!ddB")
SCALE = Struct("!d")


def prototype_bytes(name):
    return 8*k.D*k.basis(name) if "nys" in name else 0


def encode(options, centers):
    out = []
    for name in k.ARMS:
        option = options[name]
        packet = w.binary(centers[name]) if "nys" in name else b""
        if len(packet) != prototype_bytes(name):
            raise ValueError("bad prototype packet")
        out.append(CONFIG.pack(option["sigma2"], option["ridge"], k.WEIGHTS.index(option["rule"]))+packet)
    return b"".join(out)


def decode(data):
    configs = {}
    for name in k.ARMS:
        size = CONFIG.size+prototype_bytes(name)
        if len(data) < size:
            raise ValueError("truncated configuration")
        sigma2, ridge, index = CONFIG.unpack_from(data)
        if (not 0 <= index < len(k.WEIGHTS) or ridge not in k.RIDGES
                or not np.isfinite(sigma2) or sigma2 <= 0):
            raise ValueError("bad configuration")
        configs[name] = ridge, k.WEIGHTS[index], SCALE.pack(sigma2)+data[CONFIG.size:size]
        data = data[size:]
    if data:
        raise ValueError("trailing configuration")
    return configs


def feature(name, seed, packet):
    if len(packet) != SCALE.size+prototype_bytes(name):
        raise ValueError("malformed dictionary")
    anchors = None
    if "nys" in name:
        anchors = np.frombuffer(packet, w.F8, offset=SCALE.size).reshape(-1, k.D)
    return k.Features(name, seed, SCALE.unpack_from(packet)[0], anchors)


def numbers(name):
    d = k.width(name)+1
    return d*(d+1)//2+d*w.K


def expected(name, stage, tasks):
    if not tasks:
        return dict(exchanges=0, down=0, up=0)
    fixed = SCALE.size+prototype_bytes(name) if stage == 0 else 0
    return dict(exchanges=1, down=4*(w.HEAD.size+fixed)+tasks,
                up=4*w.HEAD.size+8*numbers(name)*tasks)


class Running:
    def __init__(self, name, ridge, rule):
        if ridge not in k.RIDGES or rule not in k.WEIGHTS:
            raise ValueError("wrong ridge")
        self.ridge, self.rule = ridge, rule
        self.d = k.width(name)+1
        self.total = np.zeros(numbers(name))
        self.cache = {}

    def update(self, counts, incoming, gone):
        if (set(counts) != set(incoming) or set(incoming) & self.cache.keys()
                or len(gone) != len(set(gone)) or set(gone)-self.cache.keys()
                or any(i in p.INITIAL for i in gone)):
            raise ValueError("incompatible task update")
        mapped = {}
        for t, packet in incoming.items():
            if len(packet) != self.total.nbytes:
                raise ValueError("incomplete statistic")
            v = np.frombuffer(packet, w.F8)
            # The final diagonal is the mass of the intercept.
            if not np.isfinite(v).all() or v[self.d*(self.d+1)//2-1] != counts[t]:
                raise ValueError("task mass mismatch")
            mapped[t] = v*k.task_weight(self.rule, counts[t])
        for t, change in mapped.items():
            self.cache[t] = change
            self.total += change
        for t in gone:
            self.total -= self.cache.pop(t)

    def solve(self):
        i, j = np.triu_indices(self.d)
        a = np.empty((self.d, self.d))
        a[i, j] = a[j, i] = self.total[:len(i)]
        a.flat[::self.d+1] += self.ridge
        return np.linalg.solve(a, self.total[len(i):].reshape(self.d, w.K))
