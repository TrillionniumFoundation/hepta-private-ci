"""Single-writer, in-memory orthogonal bindings with a bounded undo log."""
from dataclasses import dataclass
from hashlib import sha256
import re

import numpy as np


class Refusal(ValueError):
    """The requested mutation was not committed."""


def _sylvester(width):
    h = np.ones((1, 1), np.float32)
    while len(h) < width:
        h = np.block([[h, h], [h, -h]])
    h /= np.float32(np.sqrt(width))
    h.flags.writeable = False
    return h


# H_256 = H_16 (x) H_16. Row 16*i+j is the ordered pair (i,j).
_BASES = {width: _sylvester(width) for width in (16, 256)}
_MAX_GENERATION = (1 << 64) - 1


def _row(address):
    if type(address) is not tuple or len(address) not in (1, 2) or any(
        type(x) is not int or not 0 <= x < 16 for x in address
    ):
        raise Refusal("expected a tuple of one or two integer symbols in 0..15")
    if len(address) == 1:
        return _BASES[16][address[0]]
    return _BASES[256][16 * address[0] + address[1]]


def _value(v):
    if type(v) is not np.ndarray or v.shape != (4,) or v.dtype != np.float32:
        raise Refusal("expected exactly four F32 lanes")
    if not np.all(np.abs(v) == 1) and not np.all(v == 0):
        raise Refusal("expected bipolar lanes or the all-zero erasure")
    return tuple(map(int, v))


def _digest(fields):
    return sha256(b"dual-f32-v1\0" + b"".join(
        fields[d].astype("<f4", copy=False).tobytes() for d in (16, 256)
    )).hexdigest()


@dataclass(frozen=True)
class Version:
    owner: str
    generation: int
    payload: str
    lineage: str

    def __post_init__(self):
        if type(self.owner) is not str or not re.fullmatch(r"[a-zA-Z0-9._:-]{1,128}", self.owner):
            raise Refusal("invalid owner")
        if type(self.generation) is not int or not 1 <= self.generation <= _MAX_GENERATION:
            raise Refusal("invalid generation")
        for digest in (self.payload, self.lineage):
            if type(digest) is not str or not re.fullmatch("[0-9a-f]{64}", digest):
                raise Refusal("invalid digest")


@dataclass(frozen=True)
class Receipt:
    parent: Version
    child: Version
    address: tuple[int, ...]
    before: tuple[int, ...]
    after: tuple[int, ...]

    def __post_init__(self):
        if type(self.parent) is not Version or type(self.child) is not Version:
            raise Refusal("untyped receipt")
        _row(self.address)
        for lanes in (self.before, self.after):
            if type(lanes) is not tuple or any(type(x) is not int or abs(x) > 1 for x in lanes):
                raise Refusal("invalid lane data")
            _value(np.array(lanes, np.float32))


def _advance(owner, parent, fields, op):
    payload = _digest(fields)
    generation = 1 if parent is None else parent.generation + 1
    link = "-" if parent is None else parent.lineage
    lineage = sha256(f"{link}|{op}|{owner}|{generation}|{payload}".encode()).hexdigest()
    return Version(owner, generation, payload, lineage)


class Cell:
    """Publish one new version per change, including undo. Owners must be unique."""

    def __init__(self, owner, depth=64):
        if type(depth) is not int or depth < 1:
            raise Refusal("positive integer log depth required")
        self._depth = depth
        self._fields = {d: np.zeros((4, d), np.float32) for d in _BASES}
        self._version = _advance(owner, None, self._fields, "new")
        self._history = ()

    @property
    def version(self):
        return self._version

    @property
    def history(self):
        return self._history

    def _check(self, expected):
        if type(expected) is not Version or expected != self._version:
            raise Refusal("version or owner mismatch")
        if _digest(self._fields) != expected.payload:
            raise Refusal("corrupt payload")

    def weights(self, width):
        self._check(self._version)
        if type(width) is not int or width not in _BASES:
            raise Refusal("unsupported field width")
        return self._fields[width].copy()

    def read(self, address):
        self._check(self._version)
        key = _row(address)
        v = self._fields[key.size] @ key
        _value(v)
        return v

    def inherit(self, expected, owner):
        self._check(expected)
        if owner == expected.owner:
            raise Refusal("new owner required")
        child = Cell(owner, self._depth)
        child._fields = {d: f.copy() for d, f in self._fields.items()}
        child._version = _advance(owner, expected, child._fields, "inherit")
        return child

    def _candidate(self, address, value):
        key = _row(address)
        field = self._fields[key.size]
        old = field @ key
        before = _value(old)
        after = _value(value)
        if before == after:
            raise Refusal("unchanged write")
        updated = field + np.outer(value - old, key)
        if _value(updated @ key) != after:
            raise Refusal("write failed verification")
        return {**self._fields, key.size: updated}, before, after

    def write(self, expected, address, value):
        self._check(expected)
        fields, before, after = self._candidate(address, value)
        version = _advance(expected.owner, expected, fields, "write")
        receipt = Receipt(expected, version, address, before, after)
        history = (self._history + (receipt,))[-self._depth:]
        self._fields, self._history, self._version = fields, history, version
        return receipt

    def undo(self, expected, receipt):
        self._check(expected)
        if type(receipt) is not Receipt or not self._history or self._history[-1] != receipt:
            raise Refusal("expected the latest retained receipt")
        last = self._history[-1]
        if last.child.payload != expected.payload:
            raise Refusal("postimage mismatch")
        fields, before, _ = self._candidate(last.address, np.array(last.before, np.float32))
        if before != last.after or _digest(fields) != last.parent.payload:
            raise Refusal("inverse failed preimage verification")
        version = _advance(expected.owner, expected, fields, "undo")
        self._fields, self._history, self._version = fields, self._history[:-1], version
        return version
