"""Read complete original-Rust byte streams without computing numeric answers.

This module's record layer does not admit a process, compiler or native result.
The shared execution controller must separately bind actual tool/source inputs,
normal exits and the complete before/after evidence before using these records.
"""

from dataclasses import dataclass
import hashlib
import json
import struct


WIRE_RECORD_LIMIT = 1_048_576
U64 = (1 << 64) - 1
RECORD_COUNTS = {"aggregation": 758, "preference": 396, "aggregation-sequence": 3}
INPUT_LIMITS = {"aggregation": 526240, "preference": 1056, "aggregation-sequence": 32}
STDOUT_LIMITS = {"aggregation": 13437824, "preference": 39365568,
                 "aggregation-sequence": 6291504}
INPUT_PINS = {
    "aggregation": (1592944, "556edbf3547b4fbd789a8dc57ed3047a1eb488a3994b2407757f987761a2c75c"),
    "preference": (90400, "f7473fe98f3e927d6d7d5c3a1055827c3744ad7742e70e76f7e829f63463245c"),
    "aggregation-sequence": (120, "82001f03d50b19b29358c5ebbca53557eea7a60e803f20c799ccd45c5fb160eb"),
}
INPUT_INDEX_SHA256 = {
    "aggregation": "4cb46dd92276c711864ea43cdab4ae2c64f4899683c999e652b140772584f964",
    "preference": "feaf74274716abd39dddeb2707b40117f9367eb4967001d89dd68da5693b5d9e",
}


class OriginalEvidenceError(ValueError):
    """The supplied record bytes do not match the fixed original input contract."""


def require(condition, message):
    if not condition:
        raise OriginalEvidenceError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class OriginalInput:
    ordinal: int
    label: str
    frame_offset: int
    source: bytes
    input_sha256: str


@dataclass(frozen=True)
class OriginalRecord:
    input: OriginalInput
    record_offset: int
    raw_offset: int
    reply: bytes
    witness_offset: int
    witness: bytes
    summary: tuple[tuple[str, object], ...]


def parse_inputs(mode, stream, declared_rows):
    """Verify the complete fixed request stream and its ordered input index."""
    require(mode in RECORD_COUNTS and type(stream) is bytes, "input mode or byte type differs")
    extent, expected = INPUT_PINS[mode]
    require(len(stream) == extent and digest(stream) == expected, "original input stream differs")
    sequence = mode == "aggregation-sequence"
    require((sequence and declared_rows is None)
            or (not sequence and type(declared_rows) is list
                and len(declared_rows) == RECORD_COUNTS[mode]), "input index count/type differs")
    if not sequence:
        for row in declared_rows:
            require(type(row) is dict and set(row) == {
                "ordinal", "label", "frame_offset", "input_bytes", "input_sha256"
            }, "input index fields differ")
            require(type(row["label"]) is str and 0 < len(row["label"]) <= 128
                    and row["label"].isascii(), "input index label extent/type differs")
            require(type(row["input_sha256"]) is str and len(row["input_sha256"]) == 64,
                    "input index digest type differs")
            require(all(type(row[key]) is int and 0 <= row[key] <= extent
                        for key in ("ordinal", "frame_offset", "input_bytes")),
                    "input index integer type or extent differs")
        index_bytes = json.dumps(declared_rows, sort_keys=True, separators=(",", ":")).encode()
        require(digest(index_bytes) == INPUT_INDEX_SHA256[mode], "fixed ordered input index differs")
    position, rows, labels = 0, [], set()
    for ordinal in range(RECORD_COUNTS[mode]):
        start = position
        require(position + 8 <= len(stream), "truncated input length")
        size = struct.unpack_from("<Q", stream, position)[0]
        position += 8
        require(size <= INPUT_LIMITS[mode] and position + size <= len(stream), "input extent differs")
        source = stream[position:position + size]
        position += size
        if sequence:
            require(source == struct.pack("<4Q", 1, ordinal, 0, 0), "sequence descriptor differs")
            label = f"sequence-{ordinal}"
        else:
            row = declared_rows[ordinal]
            require(type(row) is dict and set(row) == {
                "ordinal", "label", "frame_offset", "input_bytes", "input_sha256"
            }, "input index fields differ")
            require(all(type(row[key]) is int for key in ("ordinal", "frame_offset", "input_bytes")),
                    "input index integer type differs")
            require(row["ordinal"] == ordinal and row["frame_offset"] == start
                    and row["input_bytes"] == size and row["input_sha256"] == digest(source),
                    "input index binding differs")
            label = row["label"]
        require(type(label) is str and label and label.isascii() and label not in labels,
                "missing, non-ASCII or duplicate input label")
        labels.add(label)
        rows.append(OriginalInput(ordinal, label, start, source, digest(source)))
    require(position == len(stream), "trailing input frame or bytes")
    return tuple(rows)


def complete_output(stream, count):
    """Retain all raw and witness bytes, rejecting truncation and extra records."""
    require(type(stream) is bytes and 0 < len(stream) <= max(STDOUT_LIMITS.values())
            and type(count) is int and count in RECORD_COUNTS.values(),
            "original output or count type differs")
    position, records = 0, []
    for ordinal in range(count):
        record_offset = position
        require(position + 8 <= len(stream), "truncated original raw prefix")
        extent = struct.unpack_from("<Q", stream, position)[0]
        position += 8
        require(0 < extent <= WIRE_RECORD_LIMIT and position + extent <= len(stream),
                "invalid original raw extent")
        raw_offset = position
        raw = stream[position:position + extent]
        position += extent
        require(position + 8 <= len(stream), "truncated original witness prefix")
        witness_extent = struct.unpack_from("<Q", stream, position)[0]
        position += 8
        require(0 < witness_extent <= WIRE_RECORD_LIMIT and position + witness_extent <= len(stream),
                "invalid original witness extent")
        witness_offset = position
        witness = stream[position:position + witness_extent]
        position += witness_extent
        require(witness.isascii(), "original witness is not the fixed ASCII Debug format")
        records.append({"ordinal": ordinal, "record_offset": record_offset,
                        "raw_offset": raw_offset, "raw_bytes": extent,
                        "raw_sha256": digest(raw),
                        "witness_offset": witness_offset, "witness_bytes": witness_extent,
                        "witness_sha256": digest(witness), "raw": raw, "witness": witness})
    require(position == len(stream), "extra original record or trailing bytes")
    return tuple(records)


def validate_numeric_reply(mode, incoming, output):
    """Check original wire shape and fixed coverage, never recompute its result."""
    source, raw, witness = incoming.source, output["raw"], output["witness"]
    require(len(source) >= 32, "ordinary input header is absent")
    n = struct.unpack_from("<Q", source, 8)[0]
    if mode == "aggregation":
        require(n <= 80 and len(raw) == 48 + 16 * n and len(witness) <= 16384,
                "aggregation reply extent differs")
        version, slots, status, applied, failed_slot, reserved = struct.unpack_from("<6Q", raw)
        updates = struct.unpack_from("<Q", source, 16)[0]
        require(version == 1 and slots == n and status in (0, 1, 2) and reserved == 0,
                "aggregation reply header differs")
        require((status == 0 and applied == updates and failed_slot == U64)
                or (status != 0 and applied < updates and failed_slot < n),
                "aggregation failure-position contract differs")
        for index in range(n):
            present, value = struct.unpack_from("<Qq", raw, 48 + 16 * index)
            require(present in (0, 1) and (present == 1 or value == 0),
                    "aggregation state representation differs")
        require(witness.startswith(b"original_function=evaluator::aggregate_values\n"),
                "aggregation witness origin differs")
        return (("status", status), ("applied_updates", applied),
                ("failed_slot_u64_decimal", str(failed_slot)))
    require(mode == "preference", "unexpected numeric reply mode")
    require(1 <= n <= 64 and len(raw) >= 64 and len(witness) <= 65536,
            "preference reply extent differs")
    header = struct.unpack_from("<8Q", raw)
    version, dimensions, status, steps = header[:4]
    require(version == 1 and dimensions == n and status in (0, 1, 2),
            "preference reply header differs")
    if status == 0:
        require(steps <= 64 and len(raw) == 64 + steps * (16 + 8 * n),
                "preference success trace extent differs")
    elif status == 1:
        require(len(raw) == 64 and header[3:] == (0, 0, 0, 0, 0),
                "preference arithmetic contract differs")
    else:
        require(len(raw) == 64 and steps == 64, "preference exhaustion contract differs")
    require(witness.startswith(b"original_function=preference::solve_preference_target\n"),
            "preference witness origin differs")
    if incoming.label.startswith("step-64-"):
        revision = struct.unpack_from("<Q", source, 24)[0]
        if revision in (1, U64 - 64):
            require((status, steps) == (0, 64), "original Rust did not confirm step-64 convergence")
        else:
            require(revision == U64 - 63 and (status, steps) == (1, 0),
                    "original Rust did not confirm overflow at the final selected step")
    return (("status", status), ("iterations", steps))


def compare_profile_records(mode, inputs, o0_stdout, o3_stdout):
    """Return raw expectations only after complete O0/O3 bytes agree.

    This admits no execution. A controller must first admit the corresponding
    real process receipts, exact source/compiler inputs and their postchecks.
    """
    require(mode in RECORD_COUNTS and type(inputs) is tuple and len(inputs) == RECORD_COUNTS[mode],
            "original input record scope differs")
    require(type(o0_stdout) is bytes and type(o3_stdout) is bytes
            and 0 < len(o0_stdout) <= STDOUT_LIMITS[mode]
            and 0 < len(o3_stdout) <= STDOUT_LIMITS[mode], "original stdout extent/type differs")
    require(all(type(row) is OriginalInput and type(row.source) is bytes for row in inputs),
            "original input record type differs")
    require(all(len(row.source) <= INPUT_LIMITS[mode] for row in inputs)
            and sum(8 + len(row.source) for row in inputs) == INPUT_PINS[mode][0],
            "original input records exceed the exact stream budget")
    reconstructed = b"".join(struct.pack("<Q", len(row.source)) + row.source for row in inputs)
    declared = None if mode == "aggregation-sequence" else [
        {"ordinal": row.ordinal, "label": row.label, "frame_offset": row.frame_offset,
         "input_bytes": len(row.source), "input_sha256": row.input_sha256}
        for row in inputs
    ]
    require(inputs == parse_inputs(mode, reconstructed, declared), "original input records were replaced")
    require(o0_stdout == o3_stdout, "complete original O0/O3 raw or witness differs")
    outputs = complete_output(o0_stdout, RECORD_COUNTS[mode])
    complete_output(o3_stdout, RECORD_COUNTS[mode])
    rows = []
    for ordinal, (incoming, output) in enumerate(zip(inputs, outputs, strict=True)):
        require(type(incoming) is OriginalInput and incoming.ordinal == ordinal
                and digest(incoming.source) == incoming.input_sha256,
                "original input record fields/order differ")
        summary = () if mode == "aggregation-sequence" else validate_numeric_reply(mode, incoming, output)
        rows.append(OriginalRecord(incoming, output["record_offset"], output["raw_offset"],
                                   output["raw"], output["witness_offset"], output["witness"], summary))
    return tuple(rows)


def reference_index(records, sequence_proofs, corpus_streams, stdout_identities):
    """Index parsed actual bytes; this function never predicts numeric output."""
    require(type(records) is dict and set(records) == set(RECORD_COUNTS), 'reference index modes differ')
    modes = {}
    for mode, expected_count in RECORD_COUNTS.items():
        values = records[mode]
        require(type(values) is tuple and len(values) == expected_count, 'reference index count differs')
        rows = []
        for ordinal, row in enumerate(values):
            require(type(row) is OriginalRecord and row.input.ordinal == ordinal, 'reference index order differs')
            rows.append({'ordinal': ordinal, 'label': row.input.label,
                         'input_frame_offset': row.input.frame_offset,
                         'input_bytes': len(row.input.source), 'input_sha256': row.input.input_sha256,
                         'record_offset': row.record_offset, 'raw_offset': row.raw_offset,
                         'raw_bytes': len(row.reply), 'raw_sha256': digest(row.reply),
                         'witness_offset': row.witness_offset, 'witness_bytes': len(row.witness),
                         'witness_sha256': digest(row.witness), 'wire_summary': dict(row.summary)})
        streams = {profile: {key: stdout_identities[profile + '-' + mode][key]
                             for key in ('bytes', 'sha256')} for profile in ('O0', 'O3')}
        require(streams['O0'] == streams['O3'], 'indexed complete original profile streams differ')
        modes[mode] = {'count': expected_count, 'input_sha256': corpus_streams[mode]['identity']['sha256'],
                       'stdout': streams, 'records': rows}
    require(type(sequence_proofs) is tuple and [proof.case_id for proof in sequence_proofs] == [0, 1, 2],
            'whole sequence index is incomplete')
    sequences = [{'case_id': proof.case_id, 'label': proof.label, 'updates': proof.updates,
                  'whole_input_sha256': proof.whole_input_sha256,
                  'whole_reply_sha256': digest(proof.whole_reply),
                  'chunk_count': len(proof.chunks),
                  'chunks': [{'index': chunk.chunk_index, 'start': chunk.start, 'updates': chunk.updates,
                              'source_sha256': chunk.source_sha256,
                              'reply_sha256': digest(chunk.expected_reply),
                              'workspace_sha256': digest(chunk.expected_workspace)} for chunk in proof.chunks]}
                 for proof in sequence_proofs]
    return {'schema': 'codex.hia.ndu-original-reference-index.v1',
            'mode_order': list(RECORD_COUNTS), 'modes': modes, 'whole_sequences': sequences,
            'complete_original_frames_per_profile': 1157,
            'numeric_expectations_computed_in_Python': False,
            'native_qualification_transferred': False, 'whole_product_qualified': False}
