"""Whole original GlobalStateSnapshotV1 inputs; expected digests come only from Rust."""
from dataclasses import dataclass, replace
import hashlib
from itertools import permutations, product
from pathlib import Path
import struct

ALPHABET = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-:"
MASK = (1 << 64) - 1
ZERO = bytes(32)
DIGEST_FIELDS = (
    "objective_digest", "configuration_digest", "revocation_frontier_digest",
    "snapshot_policy_digest", "required_owner_set_digest",
)
OWNER_DIGEST_FIELDS = (
    "objective_digest", "configuration_digest", "source_frontier_digest", "support_digest",
)
VECTOR_FIELDS = ("missing_owner_ids", "stale_owner_ids", "unavailable_owner_ids")
LENGTH_VALUES = (
    0, 1, 2, 255, 256, 65535, 65536,
    (1 << 32) - 2, (1 << 32) - 1, 1 << 32, (1 << 32) + 1,
    (1 << 63) - 1, 1 << 63, (1 << 64) - 2, (1 << 64) - 1,
)
NONZERO_VALUES = (
    1, 2, 255, 256, 65535, 65536, (1 << 32) - 1, 1 << 32,
    (1 << 32) + 1, (1 << 63) - 1, 1 << 63, (1 << 63) + 1, MASK - 1, MASK,
)

@dataclass(frozen=True)
class OwnerSummary:
    owner_id: bytes
    revision: int
    objective_digest: bytes
    body_generation: int
    configuration_digest: bytes
    observed_at_micros: int
    expires_at_micros: int
    readiness: int
    source_frontier_digest: bytes
    support_digest: bytes

@dataclass(frozen=True)
class Snapshot:
    objective_digest: bytes
    body_generation: int
    configuration_digest: bytes
    revocation_frontier_digest: bytes
    snapshot_policy_digest: bytes
    maximum_owner_age_micros: int
    required_owner_set_digest: bytes
    collected_at_micros: int
    expires_at_micros: int
    owner_summaries: tuple[OwnerSummary, ...]
    missing_owner_ids: tuple[bytes, ...]
    stale_owner_ids: tuple[bytes, ...]
    unavailable_owner_ids: tuple[bytes, ...]
    snapshot_digest: bytes

@dataclass(frozen=True)
class Case:
    label: str
    snapshot: Snapshot

def digest_input(seed):
    return bytes((seed + index * 13) & 255 for index in range(32))

def owner(index, owner_id=b"owner:A"):
    return OwnerSummary(
        owner_id=owner_id, revision=index, objective_digest=digest_input(index),
        body_generation=index, configuration_digest=digest_input(index + 1),
        observed_at_micros=0, expires_at_micros=MASK, readiness=(index - 1) % 3,
        source_frontier_digest=digest_input(index + 2), support_digest=digest_input(index + 3),
    )

def snapshot():
    return Snapshot(
        objective_digest=digest_input(1), body_generation=1,
        configuration_digest=digest_input(2), revocation_frontier_digest=digest_input(3),
        snapshot_policy_digest=digest_input(4), maximum_owner_age_micros=0,
        required_owner_set_digest=digest_input(5), collected_at_micros=0,
        expires_at_micros=0,
        owner_summaries=(owner(1), owner(2), owner(3, b"owner:a")),
        missing_owner_ids=(b"A", b"a", b"A"), stale_owner_ids=(b"R", b"R"),
        unavailable_owner_ids=(b"a", b"A"), snapshot_digest=ZERO,
    )

def pack_blob(value):
    return struct.pack("<Q", len(value)) + value

def pack_ids(values):
    return struct.pack("<Q", len(values)) + b"".join(pack_blob(value) for value in values)

def pack_owner(value):
    return (
        pack_blob(value.owner_id) + struct.pack("<Q", value.revision)
        + value.objective_digest + struct.pack("<Q", value.body_generation)
        + value.configuration_digest
        + struct.pack("<QQ", value.observed_at_micros, value.expires_at_micros)
        + bytes([value.readiness]) + value.source_frontier_digest + value.support_digest
    )

def pack_case(case):
    value = case.snapshot
    return (
        value.objective_digest + struct.pack("<Q", value.body_generation)
        + value.configuration_digest + value.revocation_frontier_digest
        + value.snapshot_policy_digest + struct.pack("<Q", value.maximum_owner_age_micros)
        + value.required_owner_set_digest
        + struct.pack("<QQ", value.collected_at_micros, value.expires_at_micros)
        + struct.pack("<Q", len(value.owner_summaries))
        + b"".join(pack_owner(row) for row in value.owner_summaries)
        + b"".join(pack_ids(getattr(value, field)) for field in VECTOR_FIELDS)
        + value.snapshot_digest
    )

def records(values):
    return b"".join(pack_blob(value) for value in values)

def canonical_message_size(case):
    # Size observation only: no constructed preimage or Python expected digest.
    value = case.snapshot
    return (
        len(b"hepta.control.global-state-snapshot.v1") + 5 * 32 + 4 * 8 + 4 * 4
        + sum(165 + len(row.owner_id) for row in value.owner_summaries)
        + sum(4 + len(identifier) for field in VECTOR_FIELDS
              for identifier in getattr(value, field))
    )

def identifiers(value):
    yield from (row.owner_id for row in value.owner_summaries)
    for field in VECTOR_FIELDS:
        yield from getattr(value, field)

def cases():
    result = []
    base = snapshot()
    first = base.owner_summaries[0]
    patterns = (
        ZERO, bytes([255]) * 32, bytes(range(32)), bytes(reversed(range(32))),
        bytes([85, 170]) * 16, bytes([170, 85]) * 16,
        bytes([128]) + bytes(31), bytes(31) + bytes([128]),
    )
    result.append(Case("zero-digests-empty-four-collections", replace(
        base, **{field: ZERO for field in DIGEST_FIELDS},
        **{field: () for field in VECTOR_FIELDS}, owner_summaries=()
    )))
    result.append(Case("zero-owner-digests", replace(base, owner_summaries=(
        replace(first, **{field: ZERO for field in OWNER_DIGEST_FIELDS}),
    ))))
    for location in ("owner_id", *VECTOR_FIELDS):
        def with_identifier(text):
            if location == "owner_id":
                return replace(base, owner_summaries=(replace(first, owner_id=text),))
            return replace(base, **{location: (text,)})
        for byte in ALPHABET:
            for width in (1, 128):
                result.append(Case(f"{location}-byte-{byte:02x}-width-{width}",
                                   with_identifier(bytes([byte]) * width)))
        for length in range(1, 129):
            result.append(Case(f"{location}-length-{length}",
                               with_identifier((ALPHABET * 2)[:length])))
    for field in (*DIGEST_FIELDS, "snapshot_digest"):
        values = [(f"pattern-{index}", value) for index, value in enumerate(patterns)]
        for index in range(32):
            value = bytearray(32)
            value[index] = 128
            values.append((f"byte-position-{index}", bytes(value)))
        for label, value in values:
            result.append(Case(f"snapshot-{field}-{label}", replace(base, **{field: value})))
    for field in OWNER_DIGEST_FIELDS:
        values = [(f"pattern-{index}", value) for index, value in enumerate(patterns)]
        for index in range(32):
            value = bytearray(32)
            value[index] = 128
            values.append((f"byte-position-{index}", bytes(value)))
        for label, value in values:
            result.append(Case(f"owner-{field}-{label}", replace(
                base, owner_summaries=(replace(first, **{field: value}),)
            )))
    for generation in NONZERO_VALUES:
        result.append(Case(f"snapshot-generation-{generation}",
                           replace(base, body_generation=generation)))
        result.append(Case(f"owner-generation-{generation}", replace(
            base, owner_summaries=(replace(first, body_generation=generation),)
        )))
        result.append(Case(f"owner-revision-{generation}", replace(
            base, owner_summaries=(replace(first, revision=generation),)
        )))
    for revision, generation in product(NONZERO_VALUES, repeat=2):
        result.append(Case(f"owner-revision-generation-independent-{revision}-{generation}", replace(
            base, owner_summaries=(replace(first, revision=revision, body_generation=generation),)
        )))
    for field in ("maximum_owner_age_micros", "collected_at_micros", "expires_at_micros"):
        for value in (0, *NONZERO_VALUES):
            result.append(Case(f"snapshot-{field}-{value}", replace(base, **{field: value})))
    for field in ("observed_at_micros", "expires_at_micros"):
        for value in (0, *NONZERO_VALUES):
            result.append(Case(f"owner-{field}-{value}", replace(
                base, owner_summaries=(replace(first, **{field: value}),)
            )))
    for index, (observed, collected, owner_expiry, snapshot_expiry, age) in enumerate((
        (0, 0, 0, 0, 0), (MASK, 0, 0, 0, 0), (0, MASK, 0, 0, 0),
        (MASK, MASK, 0, MASK, MASK), (MASK, 1, 1, 0, MASK),
        (1, MASK, MASK, 1, 0), (0, 1, MASK, MASK, MASK),
    )):
        result.append(Case(f"unconstrained-helper-time-order-{index}", replace(
            base, collected_at_micros=collected, expires_at_micros=snapshot_expiry,
            maximum_owner_age_micros=age, owner_summaries=(
                replace(first, observed_at_micros=observed, expires_at_micros=owner_expiry),
            ),
        )))
    for readiness in range(3):
        result.append(Case(f"readiness-{readiness}", replace(
            base, owner_summaries=(replace(first, readiness=readiness),)
        )))
    orders = tuple(permutations((b"A", b"a", b":")))
    owner_orders = tuple(permutations((owner(1), owner(2), owner(3, b"owner:a"))))
    for index, values in enumerate(owner_orders):
        result.append(Case(f"owner-summary-order-{index}", replace(base, owner_summaries=values)))
    for field in VECTOR_FIELDS:
        for index, values in enumerate(orders):
            result.append(Case(f"{field}-order-{index}", replace(base, **{field: values})))
        for label, values in (
            ("duplicate-ids", (b"A", b"A")),
            ("interleaved-duplicates", (b"A", b"a", b"A", b"a")),
            ("case-sensitive", (b"A", b"a")),
            ("length-delimited-left", (b"a", b"bc")),
            ("length-delimited-right", (b"ab", b"c")),
            ("empty", ()),
            ("owner-also-listed", (first.owner_id,)),
        ):
            result.append(Case(f"{field}-{label}", replace(base, **{field: values})))
    for label, owners in (
        ("exact-duplicate-summary", (first, first)),
        ("same-id-distinct-fields", (owner(1), owner(2))),
        ("interleaved-summary-duplicates", (owner(1), owner(2), owner(1), owner(2))),
        ("empty-summaries", ()),
    ):
        result.append(Case(label, replace(base, owner_summaries=owners)))
    for index, (owners, missing, stale, unavailable) in enumerate(product(owner_orders, orders, orders, orders)):
        result.append(Case(f"four-collection-independent-order-{index:04d}", replace(
            base, owner_summaries=owners, missing_owner_ids=missing,
            stale_owner_ids=stale, unavailable_owner_ids=unavailable,
        )))
    counts = (0, 1, 2, 3, 7, 8, 15, 16, 31, 32, 33, 63, 64, 65,
              127, 128, 129, 255, 256, 257, 1023, 1024, 1025)
    for count in counts:
        for width in (1, 128):
            result.append(Case(f"owner-summaries-count-{count}-width-{width}", replace(
                base, owner_summaries=(replace(first, owner_id=b":" * width),) * count,
                body_generation=MASK,
            )))
    for field in VECTOR_FIELDS:
        for count in counts:
            for width in (1, 128):
                result.append(Case(f"{field}-count-{count}-width-{width}", replace(
                    base, **{field: (b":" * width,) * count}, body_generation=MASK
                )))
        for count in (7941, 7942, 7943, 16384):
            result.append(Case(f"long-stream-{field}-count-{count}", replace(
                base, **{field: (b"R" * 128,) * count}, body_generation=MASK
            )))
    for count in (3577, 3578, 3579, 8192):
        result.append(Case(f"long-stream-owner-summaries-count-{count}", replace(
            base, owner_summaries=(replace(first, owner_id=b"O" * 128),) * count,
            body_generation=MASK,
        )))
    for count in (1024, 1522, 2048, 4096, 8192):
        result.append(Case(f"aggregate-long-stream-four-collections-{count}", replace(
            base, owner_summaries=(replace(first, owner_id=b"O" * 128),) * count,
            **{field: (bytes([65 + index]) * 128,) * count
               for index, field in enumerate(VECTOR_FIELDS)},
        )))
    state = 0xC01D4EFA2A
    def next_word():
        nonlocal state
        state = (state * 6364136223846793005 + 1442695040888963407) & MASK
        return state
    def identifier():
        length = 1 + (next_word() >> 23) % 128
        return bytes(ALPHABET[(next_word() >> 29) % len(ALPHABET)] for _ in range(length))
    for index in range(512):
        owners = []
        for _ in range((next_word() >> 19) % 9):
            if owners and next_word() % 5 == 0:
                owners.append(owners[next_word() % len(owners)])
            else:
                owners.append(OwnerSummary(
                    owner_id=identifier(), revision=next_word() or 1,
                    objective_digest=digest_input(next_word()), body_generation=next_word() or 1,
                    configuration_digest=digest_input(next_word()), observed_at_micros=next_word(),
                    expires_at_micros=next_word(), readiness=next_word() % 3,
                    source_frontier_digest=digest_input(next_word()), support_digest=digest_input(next_word()),
                ))
        vectors = {}
        for field in VECTOR_FIELDS:
            values = []
            for _ in range((next_word() >> 19) % 65):
                if values and next_word() % 5 == 0:
                    values.append(values[next_word() % len(values)])
                else:
                    values.append(identifier())
            vectors[field] = tuple(values)
        result.append(Case(f"deterministic-complete-object-{index:04d}", replace(
            base, **vectors, owner_summaries=tuple(owners), body_generation=next_word() or 1,
            maximum_owner_age_micros=next_word(), collected_at_micros=next_word(),
            expires_at_micros=next_word(), snapshot_digest=digest_input(next_word()),
            **{field: digest_input(next_word()) for field in DIGEST_FIELDS},
        )))
    assert len({case.label for case in result}) == len(result)
    for case in result:
        value = case.snapshot
        assert 1 <= value.body_generation <= MASK
        assert all(0 <= getattr(value, field) <= MASK for field in (
            "maximum_owner_age_micros", "collected_at_micros", "expires_at_micros"
        ))
        assert all(len(getattr(value, field)) == 32 for field in (*DIGEST_FIELDS, "snapshot_digest"))
        assert all(1 <= len(text) <= 128 and all(byte in ALPHABET for byte in text)
                   for text in identifiers(value))
        for row in value.owner_summaries:
            assert 1 <= row.revision <= MASK and 1 <= row.body_generation <= MASK
            assert 0 <= row.observed_at_micros <= MASK and 0 <= row.expires_at_micros <= MASK
            assert row.readiness in (0, 1, 2)
            assert all(len(getattr(row, field)) == 32 for field in OWNER_DIGEST_FIELDS)
    return result

def write_corpus(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    rows = cases()
    path = directory / "snapshot-input.bin"
    digest = hashlib.sha256()
    with path.open("xb") as output:
        for row in rows:
            raw = pack_blob(pack_case(row))
            output.write(raw)
            digest.update(raw)
    lengths = records(struct.pack("<Q", value) for value in LENGTH_VALUES)
    length_path = directory / "length-prefix-input.bin"
    length_path.write_bytes(lengths)
    collections = ("owner_summaries", *VECTOR_FIELDS)
    return {
        "case_count": len(rows),
        "maximum_collection_counts": {
            field: max(len(getattr(row.snapshot, field)) for row in rows)
            for field in collections
        },
        "all_stable_id_occurrences": sum(sum(1 for _ in identifiers(row.snapshot)) for row in rows),
        "maximum_id_bytes": max(len(value) for row in rows for value in identifiers(row.snapshot)),
        "maximum_canonical_message_bytes": max(canonical_message_size(row) for row in rows),
        "messages_exceeding_1MiB": [
            {"label": row.label, "collection_counts": {
                field: len(getattr(row.snapshot, field)) for field in collections
            }, "canonical_message_bytes": canonical_message_size(row)}
            for row in rows if canonical_message_size(row) > (1 << 20)
        ],
        "snapshot_input": str(path), "snapshot_input_bytes": path.stat().st_size,
        "snapshot_input_sha256": digest.hexdigest(), "labels": [row.label for row in rows],
        "length_projection_input": str(length_path),
        "length_projection_values": list(LENGTH_VALUES),
        "length_projection_input_sha256": hashlib.sha256(lengths).hexdigest(),
        "length_projection_is_not_full_object_execution": True,
        "generation_or_revision_zero_executed_as_original_helper": False,
        "public_collect_admission_claimed": False,
        "python_expected_digests": False,
        "all_fourteen_snapshot_fields_present": True,
        "all_ten_owner_fields_present": True,
        "collections_sorted_or_deduplicated": False,
    }
