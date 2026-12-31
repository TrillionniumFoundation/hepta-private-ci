"""Input recipes for execution by the complete frozen Rust anchor implementation."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import struct

MAX = (1 << 64) - 1
ZERO = bytes(32)
PATTERN = bytes(range(1, 33))

def word(value):
    return struct.pack('<Q', value)

def head(sequence=0, digest=ZERO):
    assert 0 <= sequence <= MAX and len(digest) == 32
    return word(sequence) + digest

def recipe(mode, current=None, expected=None, proposed=None, wire=b''):
    assert mode in range(4)
    values = [item if item is not None else head() for item in (current, expected, proposed)]
    assert all(len(item) == 40 for item in values)
    if mode == 0:
        assert values[1] == values[2] == head() and not wire
    elif mode == 1:
        assert values == [head(), head(), head()]
    elif mode == 2:
        assert values[1] == head() and not wire
    else:
        assert not wire
    return word(mode) + b''.join(values) + word(len(wire)) + wire

def anchor_bytes(sequence, digest):
    return b'HCPANC01' + struct.pack('>Q', sequence) + digest

def cases():
    edge = [0, 1, 2, 3, 7, 255, 256, 257, 65535, 65536,
            (1 << 32) - 1, 1 << 32, (1 << 32) + 1,
            (1 << 53) - 1, 1 << 53, (1 << 53) + 1,
            (1 << 63) - 1, 1 << 63, MAX - 1, MAX]
    sequences = set(edge)
    for bit in range(64):
        sequences.update(value for value in ((1 << bit) - 1, 1 << bit, (1 << bit) + 1)
                         if value <= MAX)
    digests = [ZERO, PATTERN, bytes([255]) * 32, bytes(reversed(range(32)))]
    for sequence in sorted(sequences):
        for digest in digests:
            current = head(sequence, digest)
            yield 'sequence-codec', recipe(0, current=current)
            yield 'sequence-codec', recipe(1, wire=anchor_bytes(sequence, digest))
        for proposed_sequence in sorted({max(0, sequence - 1), sequence, min(MAX, sequence + 1)}):
            for digest in (ZERO, PATTERN):
                current = head(sequence, PATTERN)
                proposed = head(proposed_sequence, digest)
                yield 'adjacent-sequence', recipe(2, current=current, proposed=proposed)
                yield 'adjacent-sequence', recipe(3, current=current, expected=current, proposed=proposed)
    for current_sequence in edge:
        for proposed_sequence in edge:
            for current_digest, proposed_digest in [(ZERO, ZERO), (ZERO, PATTERN), (PATTERN, ZERO),
                                                    (PATTERN, PATTERN), (PATTERN, bytes([255]) * 32)]:
                current = head(current_sequence, current_digest)
                proposed = head(proposed_sequence, proposed_digest)
                yield 'sequence-pairs', recipe(2, current=current, proposed=proposed)
                yield 'sequence-pairs', recipe(3, current=current, expected=current, proposed=proposed)
                expected = head(current_sequence ^ (1 << 63), current_digest)
                yield 'conflict-before-advance', recipe(3, current=current, expected=expected, proposed=proposed)
    for index in range(32):
        for value in range(256):
            changed = bytearray(PATTERN)
            changed[index] = value
            changed = bytes(changed)
            current, proposed = head(MAX, PATTERN), head(MAX, changed)
            yield 'every-digest-byte-value', recipe(2, current=current, proposed=proposed)
            yield 'every-digest-byte-value', recipe(3, current=current, expected=current, proposed=proposed)
            yield 'every-conflict-byte-value', recipe(3, current=current, expected=proposed,
                                                     proposed=head(0, ZERO))
    for index in range(32):
        for bit in range(8):
            digest = bytearray(32)
            digest[index] = 1 << bit
            digest = bytes(digest)
            for sequence in (0, 1, 1 << 63, MAX):
                yield 'one-bit-digest-codec', recipe(0, current=head(sequence, digest))
                yield 'one-bit-digest-codec', recipe(1, wire=anchor_bytes(sequence, digest))
    for index in range(8):
        for value in range(256):
            wire = bytearray(anchor_bytes(MAX, PATTERN))
            wire[index] = value
            yield 'every-magic-byte-value', recipe(1, wire=bytes(wire))
    lengths = sorted((set(range(161)) | {255, 256, 257, 4095, 4096, 65535, 65536, 1048575, 1048576}) - {48})
    for length in lengths:
        for fill in (0, 165):
            yield 'actual-wrong-length', recipe(1, wire=bytes([fill]) * length)

def identity(path):
    data = path.read_bytes()
    return dict(path=str(path), bytes=len(data), sha256=hashlib.sha256(data).hexdigest())

def write_corpus(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    source = directory / 'recipes.bin'
    rows_path = directory / 'rows.jsonl'
    counts = Counter()
    count = maximum_length = 0
    with source.open('xb') as binary, rows_path.open('x', encoding='utf-8') as rows:
        for group, value in cases():
            binary.write(word(len(value)))
            binary.write(value)
            rows.write(json.dumps(dict(index=count, group=group, bytes=len(value),
                                      sha256=hashlib.sha256(value).hexdigest()), sort_keys=True) + '\n')
            count += 1
            counts[group] += 1
            maximum_length = max(maximum_length, len(value))
    return dict(schema='hia.control-journal-anchor.original-corpus.v1', case_count=count,
                groups=dict(counts), maximum_recipe_bytes=maximum_length,
                maximum_actual_wire_bytes=1048576, input=identity(source), rows=identity(rows_path),
                expected_values='Produced only by the complete original Rust implementation')
