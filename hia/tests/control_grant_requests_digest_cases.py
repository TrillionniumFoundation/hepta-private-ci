"""Complete request objects only; all expected digests come from original Rust."""
from dataclasses import dataclass, replace
import hashlib
from itertools import permutations
from pathlib import Path
import struct

ALPHABET = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-:"
MASK = (1 << 64) - 1
ZERO = bytes(32)
DIGEST_FIELDS = ("plan_digest", "final_payload_digest", "objective_digest",
                 "snapshot_digest", "revocation_frontier_digest")
LENGTH_VALUES = (
    0, 1, 2, 255, 256, 65535, 65536,
    (1 << 32) - 2, (1 << 32) - 1, 1 << 32, (1 << 32) + 1,
    (1 << 63) - 1, 1 << 63, (1 << 64) - 2, (1 << 64) - 1,
)

@dataclass(frozen=True)
class Request:
    operation_id: bytes
    candidate_id: bytes
    plan_digest: bytes
    final_payload_digest: bytes
    objective_digest: bytes
    snapshot_digest: bytes
    revocation_frontier_digest: bytes
    expires_at_micros: int

@dataclass(frozen=True)
class Case:
    label: str
    plan_receipt_digest: bytes
    requests: tuple[Request, ...]

def digest_input(seed):
    return bytes((seed + index * 13) & 255 for index in range(32))

def request(operation=b"A", candidate=b"B", seed=1, expiry=0):
    return Request(operation, candidate,
                   *(digest_input(seed + field * 47) for field in range(5)), expiry)

def pack_blob(value):
    return struct.pack("<Q", len(value)) + value

def pack_request(value):
    return (pack_blob(value.operation_id) + pack_blob(value.candidate_id)
            + b"".join(getattr(value, field) for field in DIGEST_FIELDS)
            + struct.pack("<Q", value.expires_at_micros))

def pack_case(case):
    return (case.plan_receipt_digest + struct.pack("<Q", len(case.requests))
            + b"".join(pack_request(value) for value in case.requests))

def records(values):
    return b"".join(pack_blob(value) for value in values)

def canonical_message_size(case):
    # Only a byte-count observation; no canonical preimage or digest is built here.
    return 34 + 32 + 4 + sum(4 + len(row.operation_id) + 4 + len(row.candidate_id)
                            + 5 * 32 + 8 for row in case.requests)

def cases():
    result = []
    patterns = (ZERO, bytes([255]) * 32, bytes(range(32)),
                bytes(reversed(range(32))), bytes([85, 170]) * 16,
                bytes([170, 85]) * 16, bytes([128]) + bytes(31),
                bytes(31) + bytes([128]))
    for index, digest in enumerate(patterns[:4]):
        result.append(Case(f"empty-receipt-{index}", digest, ()))
    base = request()
    result.append(Case("all-zero-digests-and-expiry", ZERO,
                       (Request(b"A", b"A", ZERO, ZERO, ZERO, ZERO, ZERO, 0),)))
    for field in ("operation_id", "candidate_id"):
        for value in ALPHABET:
            for width in (1, 128):
                row = replace(base, **{field: bytes([value]) * width})
                result.append(Case(f"{field}-byte-{value:02x}-width-{width}", ZERO, (row,)))
        for length in range(1, 129):
            row = replace(base, **{field: (ALPHABET * 2)[:length]})
            result.append(Case(f"{field}-length-{length}", ZERO, (row,)))
    for field in ("plan_receipt_digest", *DIGEST_FIELDS):
        values = [(f"pattern-{index}", value) for index, value in enumerate(patterns)]
        for index in range(32):
            value = bytearray(32)
            value[index] = 128
            values.append((f"byte-position-{index}", bytes(value)))
        for label, value in values:
            row = base if field == "plan_receipt_digest" else replace(base, **{field: value})
            receipt = value if field == "plan_receipt_digest" else ZERO
            result.append(Case(f"{field}-{label}", receipt, (row,)))
    times = (0, 1, 2, 255, 256, 65535, 65536, (1 << 32) - 1,
             1 << 32, (1 << 32) + 1, (1 << 63) - 1, 1 << 63,
             (1 << 63) + 1, MASK - 1, MASK)
    for value in times:
        result.append(Case(f"full-u64-expiry-{value}", ZERO,
                           (replace(base, expires_at_micros=value),)))
    three = (request(b"A", b":", 1, 0), request(b"a", b":", 2, MASK),
             request(b"A", b"A", 3, 1))
    for index, rows in enumerate(permutations(three)):
        result.append(Case(f"row-order-permutation-{index}", digest_input(5), rows))
    for label, rows in (
        ("duplicate-complete-request", (three[0], three[0])),
        ("interleaved-duplicate-requests", (three[0], three[1], three[0], three[1])),
        ("same-id-different-fields", tuple(request(b"same", b"same", i, i) for i in range(4))),
        ("case-sensitive-id", (request(b"A", b"B"), request(b"a", b"B"))),
        ("length-delimited-left", (request(b"a", b"bc"),)),
        ("length-delimited-right", (request(b"ab", b"c"),)),
        ("digest-fields-swapped", (base, replace(base, plan_digest=base.objective_digest,
                                                objective_digest=base.plan_digest))),
    ):
        result.append(Case(label, ZERO, rows))
    for count in (0, 1, 2, 3, 7, 8, 15, 16, 31, 32, 33, 63, 64, 65,
                  127, 128, 129, 255, 256, 257, 1023, 1024, 1025):
        for width in (1, 128):
            row = request(b"Q" * width, b":" * width, seed=255, expiry=MASK)
            result.append(Case(f"count-{count}-width-{width}", ZERO, (row,) * count))
    for count in (2427, 2428, 2429, 8192):
        row = request(b"G" * 128, b"r" * 128, seed=128, expiry=MASK)
        result.append(Case(f"long-stream-count-{count}", digest_input(31), (row,) * count))
    state = 0xC01D6A11E1D
    def next_word():
        nonlocal state
        state = (state * 6364136223846793005 + 1442695040888963407) & MASK
        return state
    def identifier():
        size = 1 + (next_word() >> 23) % 128
        return bytes(ALPHABET[(next_word() >> 29) % len(ALPHABET)] for _ in range(size))
    for index in range(512):
        rows = []
        for _ in range((next_word() >> 19) % 65):
            if rows and next_word() % 5 == 0:
                rows.append(rows[next_word() % len(rows)])
            else:
                rows.append(Request(identifier(), identifier(),
                                    *(digest_input(next_word()) for _ in range(5)),
                                    next_word()))
        result.append(Case(f"deterministic-requests-{index:04d}",
                           digest_input(next_word()), tuple(rows)))
    assert len({case.label for case in result}) == len(result)
    assert all(len(case.plan_receipt_digest) == 32 for case in result)
    for case in result:
        for row in case.requests:
            assert all(1 <= len(value) <= 128 and all(byte in ALPHABET for byte in value)
                       for value in (row.operation_id, row.candidate_id))
            assert all(len(getattr(row, field)) == 32 for field in DIGEST_FIELDS)
            assert 0 <= row.expires_at_micros <= MASK
    return result

def write_corpus(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    rows = cases()
    path = directory / "requests-input.bin"
    digest = hashlib.sha256()
    with path.open("xb") as output:
        for row in rows:
            raw = pack_blob(pack_case(row))
            output.write(raw)
            digest.update(raw)
    lengths = records(struct.pack("<Q", value) for value in LENGTH_VALUES)
    length_path = directory / "length-prefix-input.bin"
    length_path.write_bytes(lengths)
    return {
        "case_count": len(rows),
        "request_occurrences": sum(len(row.requests) for row in rows),
        "maximum_request_count": max(len(row.requests) for row in rows),
        "maximum_id_bytes": max(len(value) for row in rows for request in row.requests
                                for value in (request.operation_id, request.candidate_id)),
        "maximum_canonical_message_bytes": max(canonical_message_size(row) for row in rows),
        "messages_exceeding_1MiB": [
            {"label": row.label, "requests": len(row.requests),
             "canonical_message_bytes": canonical_message_size(row)}
            for row in rows if canonical_message_size(row) > (1 << 20)
        ],
        "requests_input": str(path),
        "requests_input_bytes": path.stat().st_size,
        "requests_input_sha256": digest.hexdigest(),
        "labels": [row.label for row in rows],
        "length_projection_input": str(length_path),
        "length_projection_values": list(LENGTH_VALUES),
        "length_projection_input_sha256": hashlib.sha256(lengths).hexdigest(),
        "length_projection_is_not_full_object_execution": True,
        "python_expected_digests": False,
    }
