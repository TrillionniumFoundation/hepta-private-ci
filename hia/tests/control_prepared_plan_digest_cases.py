"""Whole original PreparedPlanInputV1 inputs; expected digests come only from Rust."""
from dataclasses import dataclass, replace
import hashlib
from itertools import permutations
from pathlib import Path
import struct

ALPHABET = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-:"
MASK = (1 << 64) - 1
ZERO = bytes(32)
DIGEST_FIELDS = (
    "objective_digest", "configuration_digest", "revocation_frontier_digest",
    "snapshot_digest", "evaluation_policy_digest", "resource_profile_digest",
    "source_candidate_set_digest", "candidate_set_digest",
)
LENGTH_VALUES = (
    0, 1, 2, 255, 256, 65535, 65536,
    (1 << 32) - 2, (1 << 32) - 1, 1 << 32, (1 << 32) + 1,
    (1 << 63) - 1, 1 << 63, (1 << 64) - 2, (1 << 64) - 1,
)

@dataclass(frozen=True)
class AxisValue:
    axis: bytes
    value: int

@dataclass(frozen=True)
class Candidate:
    candidate_id: bytes
    operation_id: bytes
    plan_digest: bytes
    required_owner_ids: tuple[bytes, ...]
    final_payload_digests: tuple[bytes, ...]
    resource_costs: tuple[AxisValue, ...]

@dataclass(frozen=True)
class Prepared:
    plan_id: bytes
    objective_digest: bytes
    body_generation: int
    configuration_digest: bytes
    revocation_frontier_digest: bytes
    snapshot_digest: bytes
    evaluation_policy_digest: bytes
    resource_profile_digest: bytes
    source_candidate_set_digest: bytes
    candidate_set_digest: bytes
    feasible_candidates: tuple[Candidate, ...]
    resource_rejected_candidate_ids: tuple[bytes, ...]
    expires_at_micros: int
    prepared_digest: bytes
    authority: int = 0

@dataclass(frozen=True)
class Case:
    label: str
    prepared: Prepared

def digest_input(seed):
    return bytes((seed + index * 13) & 255 for index in range(32))

def candidate(index):
    return Candidate(
        f"candidate:{index}".encode(), f"operation:{index}".encode(),
        digest_input(index + 1), (f"owner:{index}".encode(),),
        (digest_input(index + 2),), (AxisValue(b"compute", 1 << 32),),
    )

def prepared(plan_id=b"plan:A", rejected=(), generation=1, expiry=0):
    return Prepared(
        plan_id=plan_id, objective_digest=digest_input(1),
        body_generation=generation, configuration_digest=digest_input(2),
        revocation_frontier_digest=digest_input(3), snapshot_digest=digest_input(4),
        evaluation_policy_digest=digest_input(5), resource_profile_digest=digest_input(6),
        source_candidate_set_digest=digest_input(7), candidate_set_digest=digest_input(8),
        feasible_candidates=(candidate(1),), resource_rejected_candidate_ids=tuple(rejected),
        expires_at_micros=expiry, prepared_digest=ZERO, authority=0,
    )

def pack_blob(value):
    return struct.pack("<Q", len(value)) + value

def pack_ids(values):
    return struct.pack("<Q", len(values)) + b"".join(pack_blob(value) for value in values)

def pack_candidate(value):
    return (
        pack_blob(value.candidate_id) + pack_blob(value.operation_id) + value.plan_digest
        + pack_ids(value.required_owner_ids)
        + struct.pack("<Q", len(value.final_payload_digests))
        + b"".join(value.final_payload_digests)
        + struct.pack("<Q", len(value.resource_costs))
        + b"".join(pack_blob(axis.axis) + struct.pack("<q", axis.value)
                   for axis in value.resource_costs)
    )

def pack_case(case):
    value = case.prepared
    return (
        pack_blob(value.plan_id) + value.objective_digest
        + struct.pack("<Q", value.body_generation)
        + b"".join(getattr(value, field) for field in DIGEST_FIELDS[1:])
        + pack_ids(value.resource_rejected_candidate_ids)
        + struct.pack("<Q", value.expires_at_micros)
        + value.prepared_digest + bytes([value.authority])
        + struct.pack("<Q", len(value.feasible_candidates))
        + b"".join(pack_candidate(row) for row in value.feasible_candidates)
    )

def records(values):
    return b"".join(pack_blob(value) for value in values)

def canonical_message_size(case):
    # Only a size observation, never a constructed preimage or expected digest.
    value = case.prepared
    return 310 + len(value.plan_id) + sum(
        4 + len(identifier) for identifier in value.resource_rejected_candidate_ids
    )

def identifiers(value):
    yield value.plan_id
    yield from value.resource_rejected_candidate_ids
    for row in value.feasible_candidates:
        yield row.candidate_id
        yield row.operation_id
        yield from row.required_owner_ids
        yield from (axis.axis for axis in row.resource_costs)

def cases():
    result = []
    base = prepared()
    patterns = (
        ZERO, bytes([255]) * 32, bytes(range(32)), bytes(reversed(range(32))),
        bytes([85, 170]) * 16, bytes([170, 85]) * 16,
        bytes([128]) + bytes(31), bytes(31) + bytes([128]),
    )
    result.append(Case("zero-digests-empty-rejected", replace(
        base, **{field: ZERO for field in DIGEST_FIELDS}
    )))
    for location in ("plan_id", "rejected_id"):
        for byte in ALPHABET:
            for width in (1, 128):
                value = bytes([byte]) * width
                obj = (replace(base, plan_id=value) if location == "plan_id"
                       else replace(base, resource_rejected_candidate_ids=(value,)))
                result.append(Case(f"{location}-byte-{byte:02x}-width-{width}", obj))
        for length in range(1, 129):
            value = (ALPHABET * 2)[:length]
            obj = (replace(base, plan_id=value) if location == "plan_id"
                   else replace(base, resource_rejected_candidate_ids=(value,)))
            result.append(Case(f"{location}-length-{length}", obj))
    for field in DIGEST_FIELDS:
        values = [(f"pattern-{index}", value) for index, value in enumerate(patterns)]
        for index in range(32):
            value = bytearray(32)
            value[index] = 128
            values.append((f"byte-position-{index}", bytes(value)))
        for label, value in values:
            result.append(Case(f"{field}-{label}", replace(base, **{field: value})))
    generations = (
        1, 2, 255, 256, 65535, 65536, (1 << 32) - 1, 1 << 32,
        (1 << 32) + 1, (1 << 63) - 1, 1 << 63, (1 << 63) + 1, MASK - 1, MASK,
    )
    expiries = (0, *generations)
    for value in generations:
        result.append(Case(f"nonzero-full-u64-generation-{value}",
                           replace(base, body_generation=value)))
    for value in expiries:
        result.append(Case(f"full-u64-expiry-{value}",
                           replace(base, expires_at_micros=value)))
    for generation in generations:
        for index, expiry in enumerate((0, 1, generation, MASK)):
            result.append(Case(f"generation-expiry-independent-{generation}-{index}",
                               replace(base, body_generation=generation,
                                       expires_at_micros=expiry)))
    for index, values in enumerate(permutations((b"A", b"a", b":"))):
        result.append(Case(f"rejected-order-permutation-{index}",
                           replace(base, resource_rejected_candidate_ids=values)))
    for label, values in (
        ("duplicate-rejected-ids", (b"A", b"A")),
        ("interleaved-duplicates", (b"A", b"a", b"A", b"a")),
        ("case-sensitive-rejected", (b"A", b"a")),
        ("length-delimited-left", (b"a", b"bc")),
        ("length-delimited-right", (b"ab", b"c")),
        ("plan-id-also-rejected", (base.plan_id,)),
        ("empty-rejected-list", ()),
    ):
        result.append(Case(label, replace(base, resource_rejected_candidate_ids=values)))
    for count in (0, 1, 2, 3, 7, 8, 15, 16, 31, 32, 33, 63, 64, 65,
                  127, 128, 129, 255, 256, 257, 1023, 1024, 1025):
        for width in (1, 128):
            result.append(Case(f"rejected-count-{count}-width-{width}", replace(
                base, resource_rejected_candidate_ids=(b":" * width,) * count,
                body_generation=MASK, expires_at_micros=MASK,
            )))
    for count in (7940, 7941, 7942, 16384):
        result.append(Case(f"long-stream-rejected-count-{count}", replace(
            base, plan_id=b"P" * 128,
            resource_rejected_candidate_ids=(b"R" * 128,) * count,
            body_generation=MASK, expires_at_micros=0,
        )))
    for digest_index, digest in enumerate(patterns):
        for count in (0, 1, 2, 128):
            # Actual typed fields omitted by the original helper, not a new policy.
            result.append(Case(f"ignored-fields-{digest_index}-candidates-{count}", replace(
                base, prepared_digest=digest,
                feasible_candidates=tuple(candidate(index + 1) for index in range(count)),
            )))
    state = 0xC01D4EFA2E
    def next_word():
        nonlocal state
        state = (state * 6364136223846793005 + 1442695040888963407) & MASK
        return state
    def identifier():
        length = 1 + (next_word() >> 23) % 128
        return bytes(ALPHABET[(next_word() >> 29) % len(ALPHABET)] for _ in range(length))
    for index in range(512):
        rejected = []
        for _ in range((next_word() >> 19) % 65):
            if rejected and next_word() % 5 == 0:
                rejected.append(rejected[next_word() % len(rejected)])
            else:
                rejected.append(identifier())
        obj = prepared(
            plan_id=identifier(), rejected=tuple(rejected),
            generation=next_word() or 1, expiry=next_word(),
        )
        obj = replace(obj, **{field: digest_input(next_word()) for field in DIGEST_FIELDS})
        obj = replace(obj, prepared_digest=digest_input(next_word()),
                      feasible_candidates=tuple(candidate(i + 1) for i in range(index % 4)))
        result.append(Case(f"deterministic-complete-object-{index:04d}", obj))
    assert len({case.label for case in result}) == len(result)
    for case in result:
        value = case.prepared
        assert 1 <= value.body_generation <= MASK
        assert 0 <= value.expires_at_micros <= MASK
        assert value.authority == 0
        assert all(len(getattr(value, field)) == 32 for field in DIGEST_FIELDS)
        assert len(value.prepared_digest) == 32
        assert all(1 <= len(text) <= 128 and all(byte in ALPHABET for byte in text)
                   for text in identifiers(value))
        for row in value.feasible_candidates:
            assert len(row.plan_digest) == 32
            assert all(len(digest) == 32 for digest in row.final_payload_digests)
            assert all(-(1 << 63) <= axis.value < (1 << 63) for axis in row.resource_costs)
    return result

def write_corpus(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    rows = cases()
    path = directory / "prepared-input.bin"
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
        "rejected_id_occurrences": sum(len(row.prepared.resource_rejected_candidate_ids) for row in rows),
        "all_stable_id_occurrences": sum(sum(1 for _ in identifiers(row.prepared)) for row in rows),
        "ignored_candidate_occurrences": sum(len(row.prepared.feasible_candidates) for row in rows),
        "maximum_rejected_id_count": max(len(row.prepared.resource_rejected_candidate_ids) for row in rows),
        "maximum_id_bytes": max(len(value) for row in rows for value in identifiers(row.prepared)),
        "maximum_canonical_message_bytes": max(canonical_message_size(row) for row in rows),
        "messages_exceeding_1MiB": [
            {"label": row.label, "rejected_ids": len(row.prepared.resource_rejected_candidate_ids),
             "canonical_message_bytes": canonical_message_size(row)}
            for row in rows if canonical_message_size(row) > (1 << 20)
        ],
        "prepared_input": str(path),
        "prepared_input_bytes": path.stat().st_size,
        "prepared_input_sha256": digest.hexdigest(),
        "labels": [row.label for row in rows],
        "length_projection_input": str(length_path),
        "length_projection_values": list(LENGTH_VALUES),
        "length_projection_input_sha256": hashlib.sha256(lengths).hexdigest(),
        "length_projection_is_not_full_object_execution": True,
        "generation_zero_executed_as_original_helper": False,
        "authority_is_original_sealed_deny_all": True,
        "public_prepare_admission_claimed": False,
        "python_expected_digests": False,
    }
