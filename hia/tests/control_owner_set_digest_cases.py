"""Actual owner lists only; expected digests come exclusively from original Rust."""
from dataclasses import dataclass
import hashlib
from itertools import permutations
from pathlib import Path
import struct

ALPHABET = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-:"
MASK = (1 << 64) - 1
LENGTH_VALUES = (
    0, 1, 2, 255, 256, 65535, 65536,
    (1 << 32) - 2, (1 << 32) - 1, 1 << 32, (1 << 32) + 1,
    (1 << 63) - 1, 1 << 63, (1 << 64) - 2, (1 << 64) - 1,
)

@dataclass(frozen=True)
class Case:
    label: str
    owners: tuple[bytes, ...]

def pack_blob(value):
    return struct.pack("<Q", len(value)) + value

def pack_case(case):
    return struct.pack("<Q", len(case.owners)) + b"".join(pack_blob(value) for value in case.owners)

def records(values):
    return b"".join(pack_blob(value) for value in values)

def cases():
    result = [Case("empty", ())]
    for value in ALPHABET:
        raw = bytes([value])
        result.append(Case(f"single-byte-{value:02x}", (raw,)))
        result.append(Case(f"full-id-{value:02x}", (raw * 128,)))
    for length in range(1, 129):
        raw = (ALPHABET * 2)[:length]
        result.append(Case(f"every-id-length-{length}", (raw,)))
    for index, values in enumerate(permutations((b"A", b"a", b":"))):
        result.append(Case(f"ordered-permutation-{index}", values))
    for label, values in (
        ("duplicates-two", (b"A", b"A")),
        ("duplicates-interleaved", (b"A", b"z", b"A", b"z", b"A")),
        ("case-sensitive-duplicates", (b"A", b"a", b"A")),
        ("length-delimited-left", (b"a", b"bc")),
        ("length-delimited-right", (b"ab", b"c")),
    ):
        result.append(Case(label, values))
    for count in (0, 1, 2, 3, 7, 8, 15, 16, 31, 32, 33, 63, 64, 65,
                  127, 128, 129, 255, 256, 257, 1023, 1024, 1025):
        for width in (1, 128):
            result.append(Case(f"count-{count}-width-{width}", (b"Z" * width,) * count))
    for count in (8192, 8193, 16384):
        result.append(Case(f"long-stream-count-{count}-width-128", (b"Q" * 128,) * count))
    state = 0xC01D5E70A11CE
    def next_word():
        nonlocal state
        state = (state * 6364136223846793005 + 1442695040888963407) & MASK
        return state
    for index in range(512):
        values = []
        for _ in range((next_word() >> 19) % 65):
            if values and next_word() % 5 == 0:
                values.append(values[next_word() % len(values)])
            else:
                length = 1 + (next_word() >> 23) % 128
                values.append(bytes(ALPHABET[(next_word() >> 29) % len(ALPHABET)] for _ in range(length)))
        result.append(Case(f"deterministic-list-{index:04d}", tuple(values)))
    assert len({case.label for case in result}) == len(result)
    assert all(1 <= len(value) <= 128 and all(byte in ALPHABET for byte in value)
               for case in result for value in case.owners)
    return result

def write_corpus(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    rows = cases()
    owners_path = directory / "owners-input.bin"
    digest = hashlib.sha256()
    with owners_path.open("xb") as output:
        for row in rows:
            raw = pack_blob(pack_case(row))
            output.write(raw)
            digest.update(raw)
    lengths = records(struct.pack("<Q", value) for value in LENGTH_VALUES)
    length_path = directory / "length-prefix-input.bin"
    length_path.write_bytes(lengths)
    labels = [row.label for row in rows]
    return {
        "case_count": len(rows),
        "owner_occurrences": sum(len(row.owners) for row in rows),
        "maximum_owner_count": max(len(row.owners) for row in rows),
        "maximum_id_bytes": max(len(value) for row in rows for value in row.owners),
        "owners_input": str(owners_path),
        "owners_input_bytes": owners_path.stat().st_size,
        "owners_input_sha256": digest.hexdigest(),
        "labels": labels,
        "length_projection_input": str(length_path),
        "length_projection_values": list(LENGTH_VALUES),
        "length_projection_input_sha256": hashlib.sha256(lengths).hexdigest(),
        "length_projection_is_not_full_object_execution": True,
        "python_expected_digests": False,
    }
