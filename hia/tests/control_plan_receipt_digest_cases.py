"""Whole original FeasiblePlanReceiptV1 inputs; expected digests come only from Rust."""
from dataclasses import dataclass, replace
import hashlib
from itertools import permutations, product
from pathlib import Path
import struct

ALPHABET = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-:"
MASK = (1 << 64) - 1
ZERO = bytes(32)
BEGIN_DIGEST_FIELDS = (
    "objective_digest", "configuration_digest", "revocation_frontier_digest",
    "snapshot_digest", "source_candidate_set_digest", "candidate_set_digest",
    "prepared_digest", "resource_profile_digest",
)
FINISH_DIGEST_FIELDS = (
    "evaluation_policy_digest", "ndu_evaluation_digest", "ndu_binding_digest",
    "uncertainty_digest",
)
DIGEST_FIELDS = BEGIN_DIGEST_FIELDS + FINISH_DIGEST_FIELDS
LENGTH_VALUES = (
    0, 1, 2, 255, 256, 65535, 65536,
    (1 << 32) - 2, (1 << 32) - 1, 1 << 32, (1 << 32) + 1,
    (1 << 63) - 1, 1 << 63, (1 << 64) - 2, (1 << 64) - 1,
)

@dataclass(frozen=True)
class Receipt:
    plan_id: bytes
    objective_digest: bytes
    body_generation: int
    configuration_digest: bytes
    revocation_frontier_digest: bytes
    snapshot_digest: bytes
    source_candidate_set_digest: bytes
    candidate_set_digest: bytes
    prepared_digest: bytes
    resource_profile_digest: bytes
    resource_rejected_candidate_ids: tuple[bytes, ...]
    evaluation_policy_digest: bytes
    ndu_evaluation_digest: bytes
    ndu_binding_digest: bytes
    evaluation_disposition: int
    chosen_candidate_id: bytes | None
    chosen_plan_digest: bytes | None
    uncertainty_digest: bytes
    expires_at_micros: int
    search_disclosure: int
    receipt_digest: bytes
    authority: int = 0

@dataclass(frozen=True)
class Case:
    label: str
    receipt: Receipt

def digest_input(seed):
    return bytes((seed + index * 13) & 255 for index in range(32))

def receipt():
    return Receipt(
        plan_id=b"plan:A", body_generation=1,
        **{field: digest_input(index + 1) for index, field in enumerate(DIGEST_FIELDS)},
        resource_rejected_candidate_ids=(b"A", b"a", b"A"),
        evaluation_disposition=0, chosen_candidate_id=None, chosen_plan_digest=None,
        expires_at_micros=0, search_disclosure=0, receipt_digest=ZERO, authority=0,
    )

def pack_blob(value):
    return struct.pack("<Q", len(value)) + value

def pack_ids(values):
    return struct.pack("<Q", len(values)) + b"".join(pack_blob(value) for value in values)

def pack_case(case):
    value = case.receipt
    optional_id = (bytes([0]) if value.chosen_candidate_id is None
                   else bytes([1]) + pack_blob(value.chosen_candidate_id))
    optional_digest = (bytes([0]) if value.chosen_plan_digest is None
                       else bytes([1]) + value.chosen_plan_digest)
    return (
        pack_blob(value.plan_id) + value.objective_digest
        + struct.pack("<Q", value.body_generation)
        + b"".join(getattr(value, field) for field in BEGIN_DIGEST_FIELDS[1:])
        + pack_ids(value.resource_rejected_candidate_ids)
        + b"".join(getattr(value, field) for field in FINISH_DIGEST_FIELDS[:3])
        + bytes([value.evaluation_disposition]) + optional_id + optional_digest
        + value.uncertainty_digest + struct.pack("<Q", value.expires_at_micros)
        + bytes([value.search_disclosure]) + value.receipt_digest + bytes([value.authority])
    )

def records(values):
    return b"".join(pack_blob(value) for value in values)

def canonical_message_size(case):
    # Size observation only: no constructed preimage or Python expected digest.
    value = case.receipt
    size = len(b"hepta.control.feasible-plan-receipt.v1") + 4 + len(value.plan_id)
    size += 12 * 32 + 8 + 4 + 1 + 1 + 1 + 8 + 1
    size += sum(4 + len(identifier) for identifier in value.resource_rejected_candidate_ids)
    if value.chosen_candidate_id is not None:
        size += 4 + len(value.chosen_candidate_id)
    if value.chosen_plan_digest is not None:
        size += 32
    return size

def identifiers(value):
    yield value.plan_id
    yield from value.resource_rejected_candidate_ids
    if value.chosen_candidate_id is not None:
        yield value.chosen_candidate_id

def cases():
    result = []
    base = receipt()
    patterns = (
        ZERO, bytes([255]) * 32, bytes(range(32)), bytes(reversed(range(32))),
        bytes([85, 170]) * 16, bytes([170, 85]) * 16,
        bytes([128]) + bytes(31), bytes(31) + bytes([128]),
    )
    result.append(Case("zero-digests-empty-rejections-none-options", replace(
        base, **{field: ZERO for field in DIGEST_FIELDS},
        resource_rejected_candidate_ids=(), chosen_candidate_id=None, chosen_plan_digest=None,
    )))
    for location in ("plan_id", "resource_rejected_candidate_ids", "chosen_candidate_id"):
        for byte in ALPHABET:
            for width in (1, 128):
                text = bytes([byte]) * width
                value = (text,) if location == "resource_rejected_candidate_ids" else text
                result.append(Case(
                    f"{location}-byte-{byte:02x}-width-{width}",
                    replace(base, **{location: value}),
                ))
        for length in range(1, 129):
            text = (ALPHABET * 2)[:length]
            value = (text,) if location == "resource_rejected_candidate_ids" else text
            result.append(Case(
                f"{location}-length-{length}", replace(base, **{location: value})
            ))
    for field in (*DIGEST_FIELDS, "chosen_plan_digest", "receipt_digest"):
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
    for generation, disposition, disclosure in product(generations, range(5), range(4)):
        result.append(Case(f"generation-enums-{generation}-{disposition}-{disclosure}",
                           replace(base, body_generation=generation,
                                   evaluation_disposition=disposition,
                                   search_disclosure=disclosure)))
    optional_ids = (("none", None), ("one", b"A"), ("full", b":" * 128))
    optional_digests = (("none", None), ("some-zero", ZERO), ("some-max", bytes([255]) * 32))
    for disposition, disclosure in product(range(5), range(4)):
        for (id_label, identifier), (digest_label, digest) in product(optional_ids, optional_digests):
            result.append(Case(
                f"independent-options-{disposition}-{disclosure}-{id_label}-{digest_label}",
                replace(base, evaluation_disposition=disposition, search_disclosure=disclosure,
                        chosen_candidate_id=identifier, chosen_plan_digest=digest),
            ))
    for index, values in enumerate(permutations((b"A", b"a", b":"))):
        result.append(Case(f"rejections-order-permutation-{index}", replace(
            base, resource_rejected_candidate_ids=values
        )))
    for label, values in (
        ("duplicate-ids", (b"A", b"A")),
        ("interleaved-duplicates", (b"A", b"a", b"A", b"a")),
        ("case-sensitive", (b"A", b"a")),
        ("length-delimited-left", (b"a", b"bc")),
        ("length-delimited-right", (b"ab", b"c")),
        ("empty", ()),
        ("chosen-also-rejected", (b"A", b"a", b"A")),
    ):
        result.append(Case(label, replace(
            base, resource_rejected_candidate_ids=values, chosen_candidate_id=b"A"
        )))
    for count in (0, 1, 2, 3, 7, 8, 15, 16, 31, 32, 33, 63, 64, 65,
                  127, 128, 129, 255, 256, 257, 1023, 1024, 1025):
        for width in (1, 128):
            result.append(Case(f"rejections-count-{count}-width-{width}", replace(
                base, resource_rejected_candidate_ids=(b":" * width,) * count,
                body_generation=MASK,
            )))
    for count in (7941, 7942, 7943, 8192, 16384):
        # The original private helper has no rejection-vector or preimage-size cap.
        result.append(Case(f"long-stream-rejections-{count}", replace(
            base, resource_rejected_candidate_ids=(b"R" * 128,) * count,
            plan_id=b"P" * 128, body_generation=MASK,
            chosen_candidate_id=b"C" * 128, chosen_plan_digest=ZERO,
            expires_at_micros=MASK, evaluation_disposition=4, search_disclosure=3,
        )))
    for value in LENGTH_VALUES:
        result.append(Case(f"expiry-full-u64-{value}", replace(base, expires_at_micros=value)))
    for index in range(8):
        result.append(Case(f"empty-rejections-pattern-{index}", replace(
            base, resource_rejected_candidate_ids=(),
            **{field: patterns[(index + offset) % len(patterns)]
               for offset, field in enumerate(DIGEST_FIELDS)},
            receipt_digest=patterns[index],
            chosen_candidate_id=None if index % 2 == 0 else b"chosen",
            chosen_plan_digest=None if index % 3 == 0 else patterns[index],
            evaluation_disposition=index % 5, search_disclosure=index % 4,
        )))
    state = 0xC01D4EFA6E
    def next_word():
        nonlocal state
        state = (state * 6364136223846793005 + 1442695040888963407) & MASK
        return state
    def identifier():
        length = 1 + (next_word() >> 23) % 128
        return bytes(ALPHABET[(next_word() >> 29) % len(ALPHABET)] for _ in range(length))
    for index in range(512):
        values = []
        for _ in range((next_word() >> 19) % 65):
            if values and next_word() % 5 == 0:
                values.append(values[next_word() % len(values)])
            else:
                values.append(identifier())
        value = replace(
            base, plan_id=identifier(), resource_rejected_candidate_ids=tuple(values),
            body_generation=next_word() or 1, expires_at_micros=next_word(),
            chosen_candidate_id=None if next_word() % 3 == 0 else identifier(),
            chosen_plan_digest=None if next_word() % 3 == 0 else digest_input(next_word()),
            evaluation_disposition=next_word() % 5, search_disclosure=next_word() % 4,
            receipt_digest=digest_input(next_word()),
            **{field: digest_input(next_word()) for field in DIGEST_FIELDS},
        )
        result.append(Case(f"deterministic-complete-object-{index:04d}", value))
    assert len({case.label for case in result}) == len(result)
    for case in result:
        value = case.receipt
        assert 1 <= value.body_generation <= MASK
        assert 0 <= value.expires_at_micros <= MASK
        assert 0 <= value.evaluation_disposition < 5
        assert 0 <= value.search_disclosure < 4 and value.authority == 0
        assert all(len(getattr(value, field)) == 32
                   for field in (*DIGEST_FIELDS, "receipt_digest"))
        assert value.chosen_plan_digest is None or len(value.chosen_plan_digest) == 32
        assert all(1 <= len(text) <= 128 and all(byte in ALPHABET for byte in text)
                   for text in identifiers(value))
    return result

def write_corpus(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    rows = cases()
    path = directory / "receipt-input.bin"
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
        "rejected_id_occurrences": sum(len(row.receipt.resource_rejected_candidate_ids) for row in rows),
        "maximum_rejected_id_count": max(len(row.receipt.resource_rejected_candidate_ids) for row in rows),
        "all_stable_id_occurrences": sum(sum(1 for _ in identifiers(row.receipt)) for row in rows),
        "chosen_id_some_cases": sum(row.receipt.chosen_candidate_id is not None for row in rows),
        "chosen_digest_some_cases": sum(row.receipt.chosen_plan_digest is not None for row in rows),
        "maximum_id_bytes": max(len(value) for row in rows for value in identifiers(row.receipt)),
        "maximum_canonical_message_bytes": max(canonical_message_size(row) for row in rows),
        "messages_exceeding_1MiB": [
            {"label": row.label, "rejected_id_count": len(row.receipt.resource_rejected_candidate_ids),
             "canonical_message_bytes": canonical_message_size(row)}
            for row in rows if canonical_message_size(row) > (1 << 20)
        ],
        "receipt_input": str(path),
        "receipt_input_bytes": path.stat().st_size,
        "receipt_input_sha256": digest.hexdigest(),
        "labels": [row.label for row in rows],
        "length_projection_input": str(length_path),
        "length_projection_values": list(LENGTH_VALUES),
        "length_projection_input_sha256": hashlib.sha256(lengths).hexdigest(),
        "length_projection_is_not_full_object_execution": True,
        "generation_zero_executed_as_original_helper": False,
        "authority_is_original_sealed_deny_all": True,
        "public_finalization_admission_claimed": False,
        "python_expected_digests": False,
        "all_twenty_two_fields_present": True,
        "optional_fields_independent": True,
        "some_zero_digest_is_distinct_from_none": True,
        "rejections_sorted_or_deduplicated": False,
    }
