"""Apply an immutable 17-by-16 transition table to one dual field."""
from dataclasses import dataclass
from hashlib import sha256

import numpy as np

from .field import Cell, Receipt, Refusal

EMPTY = 16


def encode(index):
    if index is None:
        return np.zeros(4, np.float32)
    if type(index) is not int or not 0 <= index < 16:
        raise Refusal("symbol outside 0..15")
    return np.array([1. if index & (1 << j) else -1. for j in range(4)], np.float32)


@dataclass(frozen=True)
class Outcome:
    status: str
    receipt: Receipt | None = None


class BoundCell:
    """A pair of typed registers, one per arity. None denotes erase."""

    def __init__(self, owner, transition):
        if (type(transition) is not np.ndarray or transition.shape != (17, 16)
                or transition.dtype.kind not in "iu" or transition.min() < 0
                or transition.max() > EMPTY):
            raise Refusal("invalid transition table")
        self._table = transition.astype(np.uint8).tobytes()
        if type(owner) is not str or not owner:
            raise Refusal("invalid owner")
        self._memory = Cell(owner + "." + sha256(self._table).hexdigest())

    @property
    def version(self):
        return self._memory.version

    def get(self, address):
        value = self._memory.read(address)
        if not np.any(value):
            return None
        return sum(1 << j for j, v in enumerate(value) if v > 0)

    def put(self, expected, address, request):
        if type(expected) is not type(self.version) or expected != self.version:
            raise Refusal("stale update")
        old = self.get(address)
        if request is None:
            chosen = None
        else:
            if type(request) is not int or not 0 <= request < EMPTY:
                raise Refusal("invalid symbol")
            chosen = self._table[(EMPTY if old is None else old) * 16 + request]
            if chosen == EMPTY:
                return Outcome("refused")
        if chosen == old:
            return Outcome("unchanged")
        return Outcome("changed", self._memory.write(expected, address, encode(chosen)))

    def undo(self, expected, receipt):
        return self._memory.undo(expected, receipt)

    def weights(self, width):
        return self._memory.weights(width)
