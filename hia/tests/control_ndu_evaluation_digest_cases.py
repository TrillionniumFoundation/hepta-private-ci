"""Whole original NduPlanEvaluationV1 inputs; expected digests come only from Rust."""
from dataclasses import dataclass, replace
import hashlib
from itertools import permutations, product
from pathlib import Path
import struct

ALPHABET = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-:"
MASK = (1 << 64) - 1
ZERO = bytes(32)
DIGEST_FIELDS = (
    "objective_digest", "evaluation_policy_digest", "evaluation_digest",
    "uncertainty_digest",
)
VECTOR_FIELDS = (
    "evaluated_candidate_ids", "rejected_candidate_ids", "pareto_candidate_ids",
)
LENGTH_VALUES = (
    0, 1, 2, 255, 256, 65535, 65536,
    (1 << 32) - 2, (1 << 32) - 1, 1 << 32, (1 << 32) + 1,
    (1 << 63) - 1, 1 << 63, (1 << 64) - 2, (1 << 64) - 1,
)

@dataclass(frozen=True)
class Evaluation:
    objective_digest: bytes
    body_generation: int
    evaluation_policy_digest: bytes
    evaluation_digest: bytes
    evaluated_candidate_ids: tuple[bytes, ...]
    rejected_candidate_ids: tuple[bytes, ...]
    pareto_candidate_ids: tuple[bytes, ...]
    advisory_candidate_id: bytes | None
    uncertainty_digest: bytes
    disposition: int
    binding_digest: bytes
    authority: int = 0

@dataclass(frozen=True)
class Case:
    label: str
    evaluation: Evaluation

def digest_input(seed):
    return bytes((seed + index * 13) & 255 for index in range(32))

def evaluation():
    return Evaluation(
        objective_digest=digest_input(1), body_generation=1,
        evaluation_policy_digest=digest_input(2), evaluation_digest=digest_input(3),
        evaluated_candidate_ids=(b"A", b"a", b"A"),
        rejected_candidate_ids=(b"R", b"R"),
        pareto_candidate_ids=(b"a", b"A"),
        advisory_candidate_id=None, uncertainty_digest=digest_input(4),
        disposition=0, binding_digest=ZERO, authority=0,
    )

def pack_blob(value):
    return struct.pack("<Q", len(value)) + value

def pack_ids(values):
    return struct.pack("<Q", len(values)) + b"".join(pack_blob(value) for value in values)

def pack_case(case):
    value = case.evaluation
    optional = (bytes([0]) if value.advisory_candidate_id is None
                else bytes([1]) + pack_blob(value.advisory_candidate_id))
    return (
        value.objective_digest + struct.pack("<Q", value.body_generation)
        + value.evaluation_policy_digest + value.evaluation_digest
        + b"".join(pack_ids(getattr(value, field)) for field in VECTOR_FIELDS)
        + optional + value.uncertainty_digest + bytes([value.disposition])
        + value.binding_digest + bytes([value.authority])
    )

def records(values):
    return b"".join(pack_blob(value) for value in values)

def canonical_message_size(case):
    # Size observation only: no constructed preimage or Python expected digest.
    value = case.evaluation
    size = len(b"hepta.control.ndu-plan-evaluation-binding.v1") + 4 * 32 + 8 + 3 * 4 + 1 + 1
    size += sum(4 + len(identifier) for field in VECTOR_FIELDS
                for identifier in getattr(value, field))
    if value.advisory_candidate_id is not None:
        size += 4 + len(value.advisory_candidate_id)
    return size

def identifiers(value):
    for field in VECTOR_FIELDS:
        yield from getattr(value, field)
    if value.advisory_candidate_id is not None:
        yield value.advisory_candidate_id

def cases():
    result = []
    base = evaluation()
    patterns = (
        ZERO, bytes([255]) * 32, bytes(range(32)), bytes(reversed(range(32))),
        bytes([85, 170]) * 16, bytes([170, 85]) * 16,
        bytes([128]) + bytes(31), bytes(31) + bytes([128]),
    )
    result.append(Case("zero-digests-empty-vectors-none", replace(
        base, **{field: ZERO for field in DIGEST_FIELDS},
        **{field: () for field in VECTOR_FIELDS}
    )))
    for location in (*VECTOR_FIELDS, "advisory_candidate_id"):
        for byte in ALPHABET:
            for width in (1, 128):
                text = bytes([byte]) * width
                value = text if location == "advisory_candidate_id" else (text,)
                result.append(Case(
                    f"{location}-byte-{byte:02x}-width-{width}",
                    replace(base, **{location: value}),
                ))
        for length in range(1, 129):
            text = (ALPHABET * 2)[:length]
            value = text if location == "advisory_candidate_id" else (text,)
            result.append(Case(
                f"{location}-length-{length}", replace(base, **{location: value})
            ))
    for field in (*DIGEST_FIELDS, "binding_digest"):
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
    for generation, disposition in product(generations, range(5)):
        result.append(Case(f"generation-disposition-{generation}-{disposition}",
                           replace(base, body_generation=generation,
                                   disposition=disposition)))
    for disposition in range(5):
        for label, advisory in (("none", None), ("some-first", b"A"),
                                ("some-last", b"a"), ("some-unlisted", b"outside")):
            result.append(Case(f"disposition-{disposition}-{label}",
                               replace(base, disposition=disposition,
                                       advisory_candidate_id=advisory)))
    orders = tuple(permutations((b"A", b"a", b":")))
    for field in VECTOR_FIELDS:
        for index, values in enumerate(orders):
            result.append(Case(f"{field}-order-permutation-{index}",
                               replace(base, **{field: values})))
        for label, values in (
            ("duplicate-ids", (b"A", b"A")),
            ("interleaved-duplicates", (b"A", b"a", b"A", b"a")),
            ("case-sensitive", (b"A", b"a")),
            ("length-delimited-left", (b"a", b"bc")),
            ("length-delimited-right", (b"ab", b"c")),
            ("empty", ()),
            ("advisory-also-present", (b"A", b"a", b"A")),
        ):
            result.append(Case(f"{field}-{label}", replace(
                base, **{field: values}, advisory_candidate_id=b"A"
            )))
    for index, values in enumerate(product(orders, repeat=3)):
        result.append(Case(f"three-vector-independent-order-{index:03d}", replace(
            base, **dict(zip(VECTOR_FIELDS, values, strict=True)),
            advisory_candidate_id=None if index % 2 == 0 else b":",
            disposition=index % 5,
        )))
    for field in VECTOR_FIELDS:
        for count in (0, 1, 2, 3, 7, 8, 15, 16, 31, 32, 33, 63, 64, 65,
                      127, 128, 129, 255, 256, 257, 1023, 1024, 1025):
            for width in (1, 128):
                result.append(Case(f"{field}-count-{count}-width-{width}", replace(
                    base, **{field: (b":" * width,) * count}, body_generation=MASK
                )))
        for count in (7941, 7942, 7943, 16384):
            # The original helper imposes no vector or preimage-size cap.
            result.append(Case(f"long-stream-{field}-count-{count}", replace(
                base, **{field: (b"R" * 128,) * count},
                body_generation=MASK, advisory_candidate_id=b":" * 128,
            )))
    for count in (2646, 2647, 2648, 4096, 8192):
        result.append(Case(f"aggregate-long-stream-all-three-{count}", replace(
            base, **{field: (bytes([65 + index]) * 128,) * count
                     for index, field in enumerate(VECTOR_FIELDS)},
            advisory_candidate_id=b"all" * 42, disposition=4,
        )))
    for index in range(8):
        result.append(Case(f"all-three-empty-pattern-{index}", replace(
            base, **{field: () for field in VECTOR_FIELDS},
            **{field: patterns[(index + offset) % len(patterns)]
               for offset, field in enumerate(DIGEST_FIELDS)},
            binding_digest=patterns[index],
            advisory_candidate_id=None if index % 2 == 0 else b"advisory",
            disposition=index % 5,
        )))
    state = 0xC01D4EFA5E
    def next_word():
        nonlocal state
        state = (state * 6364136223846793005 + 1442695040888963407) & MASK
        return state
    def identifier():
        length = 1 + (next_word() >> 23) % 128
        return bytes(ALPHABET[(next_word() >> 29) % len(ALPHABET)] for _ in range(length))
    for index in range(512):
        vectors = {}
        for field in VECTOR_FIELDS:
            values = []
            for _ in range((next_word() >> 19) % 65):
                if values and next_word() % 5 == 0:
                    values.append(values[next_word() % len(values)])
                else:
                    values.append(identifier())
            vectors[field] = tuple(values)
        obj = replace(
            base, **vectors, body_generation=next_word() or 1,
            advisory_candidate_id=None if next_word() % 3 == 0 else identifier(),
            disposition=next_word() % 5, binding_digest=digest_input(next_word()),
            **{field: digest_input(next_word()) for field in DIGEST_FIELDS},
        )
        result.append(Case(f"deterministic-complete-object-{index:04d}", obj))
    assert len({case.label for case in result}) == len(result)
    for case in result:
        value = case.evaluation
        assert 1 <= value.body_generation <= MASK
        assert 0 <= value.disposition < 5 and value.authority == 0
        assert all(len(getattr(value, field)) == 32
                   for field in (*DIGEST_FIELDS, "binding_digest"))
        assert all(1 <= len(text) <= 128 and all(byte in ALPHABET for byte in text)
                   for text in identifiers(value))
    return result

def write_corpus(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    rows = cases()
    path = directory / "evaluation-input.bin"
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
        "vector_id_occurrences": {
            field: sum(len(getattr(row.evaluation, field)) for row in rows)
            for field in VECTOR_FIELDS
        },
        "maximum_vector_id_counts": {
            field: max(len(getattr(row.evaluation, field)) for row in rows)
            for field in VECTOR_FIELDS
        },
        "all_stable_id_occurrences": sum(sum(1 for _ in identifiers(row.evaluation)) for row in rows),
        "maximum_id_bytes": max(len(value) for row in rows for value in identifiers(row.evaluation)),
        "maximum_canonical_message_bytes": max(canonical_message_size(row) for row in rows),
        "messages_exceeding_1MiB": [
            {"label": row.label, "vector_counts": {
                field: len(getattr(row.evaluation, field)) for field in VECTOR_FIELDS
            }, "canonical_message_bytes": canonical_message_size(row)}
            for row in rows if canonical_message_size(row) > (1 << 20)
        ],
        "evaluation_input": str(path),
        "evaluation_input_bytes": path.stat().st_size,
        "evaluation_input_sha256": digest.hexdigest(),
        "labels": [row.label for row in rows],
        "length_projection_input": str(length_path),
        "length_projection_values": list(LENGTH_VALUES),
        "length_projection_input_sha256": hashlib.sha256(lengths).hexdigest(),
        "length_projection_is_not_full_object_execution": True,
        "generation_zero_executed_as_original_helper": False,
        "authority_is_original_sealed_deny_all": True,
        "public_ndu_binding_admission_claimed": False,
        "python_expected_digests": False,
        "all_twelve_fields_present": True,
        "vectors_sorted_or_deduplicated": False,
    }
