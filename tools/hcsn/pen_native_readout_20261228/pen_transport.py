"""Lossless file framing for a pinned HCSNPD01 development model.

Version selection, native loader validation and lifecycle policy are external.
The payload is copied without converting any of its little-endian floats.
"""
from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
from struct import iter_unpack, pack

MAGIC = b"HCSNPD01"
TOTAL = 10664
OFFSET = 8704
BASE = "base.safetensors"
HEAD = "zz-head.safetensors"


def _prefix(name: str, size: int) -> bytes:
    header = ('{"%s":{"dtype":"F32","shape":[%d],"data_offsets":[0,%d]}}'
              % (name, size // 4, size)).encode("ascii")
    header += b" " * (-len(header) % 8)
    return pack("<Q", len(header)) + header


BODY = _prefix("weight", OFFSET - len(MAGIC))
READOUT = _prefix("head", TOTAL - OFFSET)
WHOLE = _prefix("weight", TOTAL - len(MAGIC))


def _check(data: bytes, expected: bytes) -> bytes:
    if type(data) is not bytes or len(data) != TOTAL or not data.startswith(MAGIC):
        raise ValueError("expected native HCSNPD01 bytes")
    if type(expected) is not bytes or len(expected) != 32 or sha256(data).digest() != expected:
        raise ValueError("model digest mismatch")
    if not all(isfinite(x) for x, in iter_unpack("<f", data[len(MAGIC):])):
        raise ValueError("non-finite scalar")
    return data


def _payload(data: bytes, prefix: bytes, size: int) -> bytes:
    if type(data) is not bytes or len(data) != len(prefix) + size or not data.startswith(prefix):
        raise ValueError("expected exact tensor file")
    return data[len(prefix):]


@dataclass(frozen=True)
class Release:
    base: bytes
    head: bytes

    def files(self) -> dict[str, bytes]:
        return {BASE: self.base, HEAD: self.head}

    def restore(self, expected: bytes) -> bytes:
        trunk = _payload(self.base, BODY, OFFSET - len(MAGIC))
        head = _payload(self.head, READOUT, TOTAL - OFFSET)
        return _check(MAGIC + trunk + head, expected)

    def changed(self, previous: "Release") -> dict[str, bytes]:
        """Offer only whole files that differ at the same path."""
        old = previous.files()
        return {name: data for name, data in self.files().items() if old[name] != data}


def split(data: bytes, expected: bytes) -> Release:
    raw = _check(data, expected)
    return Release(BODY + raw[len(MAGIC):OFFSET], READOUT + raw[OFFSET:])


def single_file(data: bytes, expected: bytes) -> bytes:
    return WHOLE + _check(data, expected)[len(MAGIC):]


def restore_single(data: bytes, expected: bytes) -> bytes:
    return _check(MAGIC + _payload(data, WHOLE, TOTAL - len(MAGIC)), expected)
