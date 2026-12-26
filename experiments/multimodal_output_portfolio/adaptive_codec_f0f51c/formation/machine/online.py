"""A single request: root program first, then only the strictly purchased signal."""

import ctypes
import json
from pathlib import Path

import numpy as np
from curves import MENU, geometry
from encoder import PRICE, SCALE, choose, decide, solve
from market import arrays, counts, curves, market, root, symbol
from native import from_words
from portfolio import MENU as PACKAGES
from select_rule import sha

from emit import HERE, ROLES, selected

ACTIONS = {(p.mask, p.source): i for i, p in enumerate(PACKAGES)}
BYTE = ctypes.c_uint8
UINT = ctypes.c_uint32
BUFFER = ctypes.POINTER(BYTE)


def data(file):
    return json.loads(Path(file).read_text())


def load(path, digest):
    if sha(path) != digest:
        raise ValueError("unqualified image")
    return ctypes.CDLL(str(path.resolve()))


class Pixels:
    def __init__(self, directory, receipt):
        self.core = load(directory / "mix.so", receipt["shared"])
        self.c = self.core.mixbyte
        self.c.argtypes = [UINT] * 3
        self.c.restype = UINT
        self.wrapper = load(directory / "driver.so", receipt["driver"])
        self.call = self.wrapper.apply_pixels
        self.call.argtypes = [
            ctypes.c_void_p,
            BUFFER,
            BUFFER,
            BUFFER,
            ctypes.c_size_t,
            UINT,
        ]
        self.call.restype = ctypes.c_int
        self.count = 0

    def __call__(self, p, q, k):
        if (
            type(k) is not int
            or not 0 <= k <= 8
            or p.shape != q.shape
            or p.shape not in ((1, 32, 32, 3), (1, 4, 32, 32, 3))
            or any(v.dtype != np.uint8 or not v.flags.c_contiguous for v in (p, q))
        ):
            raise ValueError("noncontiguous or invalid packet")
        out = np.empty_like(p)
        if (
            self.call(
                self.c,
                p.ctypes.data_as(BUFFER),
                q.ctypes.data_as(BUFFER),
                out.ctypes.data_as(BUFFER),
                p.size,
                k,
            )
            != 0
        ):
            raise ArithmeticError("HIA rejected pixels")
        self.count += int(p.size)
        return out


class Program:
    def __init__(self, directory, folder, corpus, mode):
        proof = data(HERE / "build_v1.json")
        record = data(HERE.parent / "study_v1.json")
        lock = data(HERE.parent / "validation_v1.json")[corpus]
        if proof["study"] != sha(HERE.parent / "study_v1.json") or any(
            sha(folder / name) != v for name, v in lock["input"].items()
        ):
            raise ValueError("program context changed")
        key = f"{corpus}_{mode}"
        own = proof["decisions"][key]
        if own["source"] != sha(HERE / (key + ".hia")):
            raise ValueError("program source mismatch")
        self.image = load(directory / (key + ".so"), own["shared"])
        self.functions = [getattr(self.image, k) for k in ROLES]
        for f in self.functions:
            f.argtypes = [BYTE, BYTE]
            f.restype = BYTE
        self.cut = lock["cut"]
        self.pixels = Pixels(directory, proof["pixels"])
        self.width_price = PRICE if mode == "primary" else 0.0
        tr = market(arrays(folder, corpus, "train"), self.cut)
        tau = record[corpus]["selected"]["flex"]["tau"]
        tables = curves(*counts(tr), tau)
        self.root_values = []
        for row, rule in zip(tables, selected(corpus, mode), strict=True):
            solved = solve(row)
            if rule != decide(solved, "flex", self.width_price)[1]:
                raise ValueError("different fitted rule")
            emit = solved[0][0] / SCALE
            buy = choose(solved[1], self.width_price)[0] / SCALE
            if (buy > emit + 1e-12) != rule.purchase:
                raise ValueError("precision ambiguity")
            self.root_values.append((emit, buy))
        self.count = [0, 0, 0]

    def invoke(self, role, b, item):
        if (
            type(role) is not int
            or role not in range(3)
            or any(type(z) is not int or not 0 <= z < 256 for z in (b, item))
        ):
            raise ValueError("wire type")
        self.count[role] += 1
        v = self.functions[role](b, item)
        if v == 255:
            raise ValueError("rejected command")
        return v


class Control:
    def __init__(self, device):
        self.device = device
        self.phase = "initial"
        self.action = 0
        self.width = 0
        self.state = None
        self.message = None
        self.decoded_early = False

    def decode(self, signal):
        if self.message is not None or signal < 0 or signal >= 1 << self.width:
            raise ValueError("unexpected message")
        self.message = signal
        self.action = self.device.invoke(2, self.b, signal)
        if not 1 <= self.action <= len(MENU):
            raise ValueError("bad blend request")

    def needs_message(self):
        if self.phase != "purchased":
            raise ValueError("not purchased")
        return self.width > 0

    def observe(self, obs, heads, letter, known):
        if not self.needs_message() or self.state is not None or set(obs) != {0, 2}:
            raise ValueError("invalid signal")
        frames = []
        for src in (0, 2):
            out = from_words(obs[src], letter, heads[src])
            frames.append(np.concatenate((out.image[:, None], out.video), 1))
        g = geometry(obs[2].visual[:, -4:], *frames)[0]
        self.state = symbol(np.r_[known[0], known[2], g], self.device.cut)
        msg = self.device.invoke(1, self.b, self.state)
        self.decode(msg)

    def __call__(self, budget, known, path):
        if budget != 6:
            raise ValueError("foreign budget")
        if self.phase == "initial" and not path and set(known) == {0}:
            self.b = root(known[0], self.device.cut)
            decision = self.device.invoke(0, self.b, 0)
            emit, buy = self.device.root_values[self.b]
            if (decision != 0) != (buy > emit + 1e-12) or decision > 4:
                raise ArithmeticError("wrong root")
            if decision:
                self.phase = "purchased"
                self.width = decision - 1
                if self.width == 0:
                    self.decode(0)
                    self.decoded_early = True
            else:
                self.phase = "emit"
            return 0, emit, 2, buy
        if (
            self.phase != "purchased"
            or path != (2,)
            or self.message is None
            or set(known) != {0, 2}
        ):
            raise ValueError("illegal grant sequence")
        self.phase = "emit"
        i, v = self.coefficients()
        idx = ACTIONS[(2, (0, 2 * int(i > 0), 0, 2 * int(v > 0)))]
        # No further legally useful purchase. The only remaining event is emission.
        return idx, 0.0, 0, 0.0

    def coefficients(self):
        if self.phase != "emit":
            raise ValueError("not ready")
        return MENU[self.action - 1] if self.action else (0, 0)

    def pixels(self, p, q, k):
        if self.phase != "emit":
            raise ValueError("early raster")
        return self.device.pixels(p, q, k)
