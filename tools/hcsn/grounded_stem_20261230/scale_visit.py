"""Bounded ACT visit detector using one genuine ready channel per address.

The two input states are folded through the actual first layer. This is the
compiled scalar variant, not dense execution. See scale_visit_build.py.
"""
import json
from pathlib import Path

SCALES = ("0.1B", "0.5B", "1B")
PATH = Path(__file__).with_name("scale_visit_weights.json")


class Visit:
    """Use tick/seen for a bank, or step for a single binary channel."""

    def __init__(self, scale, *, config=None):
        if scale not in SCALES:
            raise ValueError("scale")
        if config is None:
            config = json.loads(PATH.read_text())["scales"][scale]
        self.alpha = tuple(config["alpha"])
        self.beta = tuple(config["beta"])
        self.polarity = config["polarity"]
        self.threshold = config["threshold"]
        self.ready = [0.5] * 32
        self.zero = 0.5
        self.size = 0

    @staticmethod
    def _check(address):
        if type(address) is not int or not 0 <= address < 32:
            raise ValueError("address")

    def tick(self, address):
        if address is not None:
            self._check(address)
        if self.size >= 16:
            raise ValueError("history exceeds 16")
        previous = self.ready
        self.ready = [self.alpha[0] * x + self.beta[0] for x in previous]
        if address is not None:
            self.ready[address] = self.alpha[1] * previous[address] + self.beta[1]
        self.zero = self.alpha[0] * self.zero + self.beta[0]
        self.size += 1

    def seen(self, address):
        self._check(address)
        return self.polarity * (self.ready[address] - self.zero) > self.threshold

    def step(self, bit):
        if type(bit) is not int or bit not in (0, 1):
            raise ValueError("bit")
        self.tick(0 if bit else None)
        return int(self.seen(0))
