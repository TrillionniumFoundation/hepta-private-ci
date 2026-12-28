"""Strict data reader for the proposed fixed original-Rust sequence mode.

This module never starts an oracle, compiler, native library, or subprocess. It
has no CLI. The execution controller must admit actual O0/O3/native receipts and
their complete source/tool inputs separately. Parsing equal bytes alone never
sets passed, production_admission, or original_Rust_differential_executed.

Expected arithmetic results come only from complete original-Rust output. The
fixed-case generator below constructs INPUTS and computes their identities; it
does not implement sum/min/max/RequireEqual or the preference solver.
"""

from dataclasses import dataclass
import hashlib
import struct


U64_MAX = (1 << 64) - 1
I64_MAX = (1 << 63) - 1
MAX_SLOTS = 80
MAX_UPDATES_PER_FRAME = 32768
MAX_INPUT_BYTES = 526240
MAX_WIRE_RECORD_BYTES = 1_048_576
MAX_COMPLETE_SEQUENCE_STDOUT_BYTES = 3 * (2 * MAX_WIRE_RECORD_BYTES + 16)


class SequenceEvidenceError(ValueError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SequenceEvidenceError(message)


def _plain_int(value: object) -> bool:
    return type(value) is int


@dataclass(frozen=True)
class FixedCase:
    case_id: int
    label: str
    slots: tuple[tuple[int, int, int], ...]
    updates: tuple[tuple[int, int], ...]
    chunk_lengths: tuple[int, ...]
    terminal_status: int
    global_applied: int
    failed_slot: int


@dataclass(frozen=True)
class ChunkExpectation:
    case_id: int
    chunk_index: int
    start: int
    updates: int
    source: bytes
    source_sha256: str
    expected_reply: bytes
    expected_workspace: bytes


@dataclass(frozen=True)
class OriginalSequenceProof:
    case_id: int
    label: str
    updates: int
    whole_input_sha256: str
    whole_reply: bytes
    chunks: tuple[ChunkExpectation, ...]
    witness: bytes
    raw_record: bytes


@dataclass(frozen=True)
class NativeChunkObservation:
    """Data recorded by an admitted caller, after its guard/capacity checks."""

    case_id: int
    chunk_index: int
    symbol: str
    source: bytes
    returned_length: int
    reply: bytes
    workspace_prefix: bytes
    input_unchanged: bool
    input_guards_unchanged: bool
    output_guards_unchanged: bool
    output_tail_unchanged: bool
    workspace_guards_unchanged: bool
    workspace_tail_unchanged: bool


def fixed_case(case_id: int) -> FixedCase:
    require(_plain_int(case_id) and 0 <= case_id <= 2, "unknown sequence case ID")
    if case_id == 0:
        return FixedCase(
            case_id=0,
            label="three-successful-chunks",
            slots=((1, 0, 0), (4, 0, 0)),
            updates=tuple((i % 2, 7 if i % 2 else i % 31 - 15) for i in range(70000)),
            chunk_lengths=(32768, 32768, 4464),
            terminal_status=0,
            global_applied=70000,
            failed_slot=U64_MAX,
        )
    if case_id == 1:
        return FixedCase(
            case_id=1,
            label="overflow-on-second-chunk-first-update",
            slots=((1, 1, I64_MAX),),
            updates=((0, 0),) * MAX_UPDATES_PER_FRAME + ((0, 1),),
            chunk_lengths=(32768, 1),
            terminal_status=1,
            global_applied=32768,
            failed_slot=0,
        )
    return FixedCase(
        case_id=2,
        label="conflict-on-third-chunk-first-update",
        slots=((4, 1, 17),),
        updates=((0, 17),) * (2 * MAX_UPDATES_PER_FRAME) + ((0, 18),),
        chunk_lengths=(32768, 32768, 1),
        terminal_status=2,
        global_applied=65536,
        failed_slot=0,
    )


def descriptor_stream() -> bytes:
    return b"".join(struct.pack("<5Q", 32, 1, case_id, 0, 0) for case_id in range(3))


def _input_bytes(
    slots: tuple[tuple[int, int, int], ...],
    updates: tuple[tuple[int, int], ...],
) -> bytes:
    require(len(slots) <= MAX_SLOTS, "slot extent exceeds original bound")
    body = bytearray(struct.pack("<4Q", 1, len(slots), len(updates), 0))
    for operator, present, value in slots:
        require(operator in (1, 2, 3, 4) and present in (0, 1), "invalid input slot")
        require(present == 1 or value == 0, "absent input slot not canonical")
        body.extend(struct.pack("<QQq", operator, present, value))
    for slot, value in updates:
        require(0 <= slot < len(slots), "input update slot is absent")
        body.extend(struct.pack("<Qq", slot, value))
    return bytes(body)


def _take(data: bytes, offset: int, extent: int, context: str) -> tuple[bytes, int]:
    require(_plain_int(extent) and extent >= 0, context + ": invalid extent")
    end = offset + extent
    require(0 <= offset <= end <= len(data), context + ": truncated bytes")
    return data[offset:end], end


def _words(data: bytes, offset: int, count: int, context: str) -> tuple[tuple[int, ...], int]:
    raw, end = _take(data, offset, count * 8, context)
    return struct.unpack("<" + "Q" * count, raw), end


def _reply(
    raw: bytes,
    slots: tuple[tuple[int, int, int], ...],
    updates: tuple[tuple[int, int], ...],
) -> tuple[int, int, int, tuple[tuple[int, int, int], ...]]:
    require(len(raw) == 48 + 16 * len(slots), "reply extent differs")
    version, n, status, applied, failed_slot, reserved = struct.unpack_from("<6Q", raw)
    require(version == 1 and n == len(slots) and reserved == 0, "reply binding differs")
    if status == 0:
        require(applied == len(updates) and failed_slot == U64_MAX, "success extent differs")
    else:
        require(status in (1, 2) and applied < len(updates), "invalid domain status/extent")
        require(failed_slot == updates[applied][0], "failure slot differs from original ordinal")
        require(slots[failed_slot][0] == (1 if status == 1 else 4), "failure operator differs")
    changed = {slot for slot, _ in updates[:applied]}
    following = []
    for index, (operator, before_present, before_value) in enumerate(slots):
        present, value = struct.unpack_from("<Qq", raw, 48 + 16 * index)
        require(present == int(before_present == 1 or index in changed), "reply presence differs")
        require(present == 1 or value == 0, "absent reply not canonical")
        if index not in changed:
            require(value == before_value, "untouched reply slot changed")
        following.append((operator, present, value))
    return status, applied, failed_slot, tuple(following)


def _proof(raw: bytes, witness: bytes, expected_case_id: int) -> OriginalSequenceProof:
    case = fixed_case(expected_case_id)
    header, position = _words(raw, 0, 6, "sequence header")
    version, case_id, updates, chunks, whole_extent, reserved = header
    require(version == 1 and case_id == case.case_id and reserved == 0, "sequence identity differs")
    require(updates == len(case.updates), "whole update extent differs")
    require(chunks == len(case.chunk_lengths), "complete original chunk count differs")
    require(whole_extent == 48 + 16 * len(case.slots), "whole reply extent differs")
    whole_digest, position = _take(raw, position, 32, "whole input SHA256")
    whole_input = _input_bytes(case.slots, case.updates)
    require(whole_digest == hashlib.sha256(whole_input).digest(), "whole fixed-input identity differs")
    whole_reply, position = _take(raw, position, whole_extent, "whole original reply")
    whole_status, whole_applied, whole_failed_slot, _ = _reply(whole_reply, case.slots, case.updates)
    require((whole_status, whole_applied, whole_failed_slot)
            == (case.terminal_status, case.global_applied, case.failed_slot),
            "original sequence did not cover the fixed success/failure boundary")

    expected = []
    current = case.slots
    start = 0
    global_applied = 0
    for chunk_index, extent in enumerate(case.chunk_lengths):
        record, position = _words(raw, position, 4, "original chunk header")
        actual_start, actual_updates, input_extent, reply_extent = record
        require(actual_start == start and actual_updates == extent, "chunk position/extent differs")
        require(extent <= MAX_UPDATES_PER_FRAME, "chunk enlarges the native frame bound")
        update_rows = case.updates[start:start + extent]
        source = _input_bytes(current, update_rows)
        require(len(source) == input_extent and input_extent <= MAX_INPUT_BYTES, "chunk input extent differs")
        source_digest, position = _take(raw, position, 32, "chunk input SHA256")
        require(source_digest == hashlib.sha256(source).digest(), "chunk input/carry identity differs")
        require(reply_extent == whole_extent, "original chunk reply length differs")
        reply, position = _take(raw, position, reply_extent, "original chunk reply")
        status, applied, failed_slot, following = _reply(reply, current, update_rows)
        expected_status = case.terminal_status if chunk_index == len(case.chunk_lengths) - 1 else 0
        require(status == expected_status, "unexpected failure before/after required boundary")
        if status:
            require(applied == 0 and failed_slot == case.failed_slot, "failure is not first update of its chunk")
        global_applied += applied
        expected.append(ChunkExpectation(
            case_id=case.case_id,
            chunk_index=chunk_index,
            start=start,
            updates=extent,
            source=source,
            source_sha256=source_digest.hex(),
            expected_reply=reply,
            expected_workspace=reply[48:],
        ))
        current = following
        start += extent
    require(position == len(raw) and start == len(case.updates), "extra/missing original proof bytes")
    composed = bytearray(expected[-1].expected_reply)
    struct.pack_into("<Q", composed, 24, global_applied)
    require(bytes(composed) == whole_reply, "original full and bounded prefix results disagree")
    require(witness.startswith(b"original_function=evaluator::aggregate_values\n"), "unexpected original witness kind")
    require(("sequence_label=" + case.label + "\n").encode() in witness, "original witness case differs")
    try:
        witness.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        raise SequenceEvidenceError("non-UTF8 original witness") from error
    return OriginalSequenceProof(
        case_id=case.case_id,
        label=case.label,
        updates=len(case.updates),
        whole_input_sha256=whole_digest.hex(),
        whole_reply=whole_reply,
        chunks=tuple(expected),
        witness=witness,
        raw_record=raw,
    )


def parse_complete_original_stdout(stdout: bytes) -> tuple[OriginalSequenceProof, ...]:
    require(type(stdout) is bytes and 0 < len(stdout) <= MAX_COMPLETE_SEQUENCE_STDOUT_BYTES,
            "original stdout extent/type differs")
    position = 0
    proofs = []
    for case_id in range(3):
        (raw_extent,), position = _words(stdout, position, 1, "oracle raw length")
        require(0 < raw_extent <= MAX_WIRE_RECORD_BYTES, "oracle raw bound differs")
        raw, position = _take(stdout, position, raw_extent, "oracle raw record")
        (witness_extent,), position = _words(stdout, position, 1, "oracle witness length")
        require(0 < witness_extent <= MAX_WIRE_RECORD_BYTES, "oracle witness bound differs")
        witness, position = _take(stdout, position, witness_extent, "oracle witness record")
        proofs.append(_proof(raw, witness, case_id))
    require(position == len(stdout), "extra original record or trailing bytes")
    return tuple(proofs)


def compare_original_profiles(o0_stdout: bytes, o3_stdout: bytes) -> tuple[OriginalSequenceProof, ...]:
    """Compare complete admitted execution output; this is not execution admission."""
    first = parse_complete_original_stdout(o0_stdout)
    second = parse_complete_original_stdout(o3_stdout)
    require(o0_stdout == o3_stdout and first == second, "complete O0/O3 raw or witness differs")
    return first


def compare_native_sequence(
    proof: OriginalSequenceProof,
    observations: tuple[NativeChunkObservation, ...],
    *,
    required_symbol: str,
) -> dict[str, object]:
    """Validate observations from actual bounded calls made by an admitted driver.

    The driver retains its original guard, short-buffer, malformed, concurrency
    and library-input checks. These data assertions neither invoke a native
    function nor authorize a production route.
    """
    require(required_symbol in ("f0", "codex_hia_ndu_aggregation"), "unregistered aggregation symbol")
    require(isinstance(proof, OriginalSequenceProof), "original proof type differs")
    require(type(proof.raw_record) is bytes and type(proof.witness) is bytes, "original proof bytes differ")
    require(proof == _proof(proof.raw_record, proof.witness, proof.case_id), "original proof fields differ from bound record")
    require(type(observations) is tuple, "native observations must be a bounded materialized tuple")
    rows = observations
    require(len(rows) == len(proof.chunks), "native chunk calls missing or continued after failure")
    case = fixed_case(proof.case_id)
    current = case.slots
    global_applied = 0
    for expected, actual in zip(proof.chunks, rows, strict=True):
        require(isinstance(actual, NativeChunkObservation), "native observation type differs")
        require(_plain_int(actual.case_id) and _plain_int(actual.chunk_index), "native index types differ")
        require(actual.case_id == expected.case_id and actual.chunk_index == expected.chunk_index,
                "native observation ordering differs")
        require(actual.symbol == required_symbol, "native observation symbol differs")
        require(type(actual.source) is bytes and actual.source == expected.source, "native input differs from original input")
        update_rows = case.updates[expected.start:expected.start + expected.updates]
        require(actual.source == _input_bytes(current, update_rows), "native state was not carried from previous verified reply")
        require(_plain_int(actual.returned_length) and actual.returned_length == len(expected.expected_reply),
                "native returned length differs")
        require(type(actual.reply) is bytes and actual.reply == expected.expected_reply,
                "complete native reply differs from original Rust")
        require(type(actual.workspace_prefix) is bytes and actual.workspace_prefix == expected.expected_workspace,
                "complete native workspace state differs from original Rust")
        for name in (
            "input_unchanged", "input_guards_unchanged", "output_guards_unchanged",
            "output_tail_unchanged", "workspace_guards_unchanged", "workspace_tail_unchanged",
        ):
            require(getattr(actual, name) is True, "native observation lacks successful " + name)
        _, applied, _, current = _reply(actual.reply, current, update_rows)
        global_applied += applied
    final = bytearray(rows[-1].reply)
    struct.pack_into("<Q", final, 24, global_applied)
    require(bytes(final) == proof.whole_reply, "complete native sequence differs from original whole-vector result")
    return {
        "schema": "hepta.ndu-aggregation-sequence-byte-comparison.v1",
        "scope": "data_comparison_only_actual_execution_admission_is_external",
        "case_id": proof.case_id,
        "label": proof.label,
        "symbol": required_symbol,
        "verified_observation_count": len(rows),
        "global_applied": global_applied,
        "whole_input_sha256": proof.whole_input_sha256,
        "full_reply_sha256": hashlib.sha256(proof.whole_reply).hexdigest(),
        "whole_product_qualified": False,
        "product_caller_proved": False,
    }
