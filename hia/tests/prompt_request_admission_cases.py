"""Concrete Vec-backed Rust oracle cases and separately labelled raw count cases."""
from dataclasses import dataclass
from itertools import product
import struct

U64_MAX = (1 << 64) - 1
ZERO = bytes(32)
ONE = bytes([1]) + bytes(31)


@dataclass(frozen=True)
class Case:
    candidate_count: int = 0
    maximum_selected: int = 1
    budget: int = 0
    objective: bytes = ONE
    registry: bytes = ONE

    def source(self):
        assert len(self.objective) == len(self.registry) == 32
        return (struct.pack("<6Q", 1, 1, self.candidate_count,
                            self.maximum_selected, self.budget, 0)
                + self.objective + self.registry + bytes(16))


def cases():
    values = {}

    def add(label, case):
        values.setdefault(case.source(), (label, case))

    for count, selected, budget, objective, registry in product(
            (0, 1, 4095, 4096, 4097), (0, 1, 127, 128, 129, U64_MAX),
            (0, 1, 999999, 1000000, 1000001, U64_MAX), (ZERO, ONE), (ZERO, ONE)):
        add(f"matrix/{count}/{selected}/{budget}/{objective[0]}/{registry[0]}",
            Case(count, selected, budget, objective, registry))
    for bit in range(256):
        raw = bytearray(32)
        raw[bit // 8] = 1 << (bit % 8)
        add(f"objective-bit/{bit}", Case(objective=bytes(raw)))
        add(f"registry-bit/{bit}", Case(registry=bytes(raw)))
    for bit in range(64):
        add(f"selected-bit/{bit}", Case(maximum_selected=1 << bit))
        add(f"budget-bit/{bit}", Case(budget=1 << bit))
    result = list(values.values())
    assert len(result) == 1355
    assert all(case.candidate_count <= 4097 for _, case in result)
    return result


def raw_count_cases():
    # These do not construct or claim an original Vec of the encoded length.
    # Each frame selects the original first branch: candidate_count > 4096.
    result = []
    for count in (4098, 1 << 32, 1 << 63, U64_MAX):
        result.append((f"raw-count-only/{count}", Case(candidate_count=count), 1))
        result.append((f"raw-count-priority/{count}",
                       Case(count, 0, U64_MAX, ZERO, ZERO), 1))
    return result


def malformed_sources():
    source = Case().source()
    result = []
    for offset in (0, 8):
        for value in (0, 2, U64_MAX):
            raw = bytearray(source)
            struct.pack_into("<Q", raw, offset, value)
            result.append((f"tag/{offset}/{value}", bytes(raw)))
    for offset in (*range(40, 48), *range(112, 128)):
        raw = bytearray(source)
        raw[offset] = 1
        result.append((f"reserved/{offset}", bytes(raw)))
    return result
