"""Generate only the fixed NDU request corpus; no numerical reference implementation.

The six step-64 requests retain the actual sealed input 238898. Their expected
outcomes come from the independently executed original Rust, never this module.
"""
import hashlib
import random
import struct

U64 = (1 << 64) - 1
I64_LOW, I64_HIGH = -(1 << 63), (1 << 63) - 1
MAX_SLOTS, MAX_UPDATES = 80, 32768
PREFERENCE_ONE, ETA_LOW, ETA_HIGH, RESIDUAL_LIMIT = 1 << 32, 1 << 28, 1 << 30, 4096


def require(condition, message):
    if not condition:
        raise ValueError(message)


def aggregation_frame(slots, updates):
    return struct.pack('<4Q', 1, len(slots), len(updates), 0) + b''.join((struct.pack('<QQq', operator, present, value) for operator, present, value in slots)) + b''.join((struct.pack('<Qq', slot, value) for slot, value in updates))


def aggregation_cases():
    rows = [('empty', [], [])]
    values = [I64_LOW, I64_LOW + 1, -1, 0, 1, I64_HIGH - 1, I64_HIGH]
    for operator in range(1, 5):
        for current in values:
            for incoming in values:
                rows.append((f'pair-{operator}-{current}-{incoming}', [(operator, 1, current)], [(0, incoming)]))
        for incoming in values:
            rows.append((f'vacant-{operator}-{incoming}', [(operator, 0, 0)], [(0, incoming)]))
    rows.extend([('positive-prefix-overflow', [(1, 1, I64_HIGH)], [(0, 1), (0, -1)]), ('positive-valid-cancellation-order', [(1, 1, I64_HIGH)], [(0, -1), (0, 1)]), ('negative-prefix-overflow', [(1, 1, I64_LOW)], [(0, -1), (0, 1)]), ('negative-valid-cancellation-order', [(1, 1, I64_LOW)], [(0, 1), (0, -1)]), ('mixed-conflict-first', [(1, 1, I64_HIGH), (4, 1, 17)], [(1, 18), (0, 1)]), ('mixed-overflow-first', [(1, 1, I64_HIGH), (4, 1, 17)], [(0, 1), (1, 18)]), ('complete-accepted-prefix', [(1, 0, 0), (4, 0, 0), (2, 1, I64_LOW), (3, 1, I64_HIGH)], [(0, 1), (1, 17), (2, I64_HIGH), (3, I64_LOW), (1, 17), (0, -1), (1, 18)])])
    for n in (1, 2, 8, 32, 79, 80):
        slots = [(1 + index % 4, 0, 0) for index in range(n)]
        updates = [(index, I64_LOW if index % 2 else I64_HIGH) for index in range(n)]
        rows.append((f'dimensions-{n}', slots, updates))
        rows.append((f'no-updates-{n}', slots, []))
    rng = random.Random(79479464609607)
    for index in range(512):
        n = rng.choice((1, 2, 3, 8, 16, 32, 80))
        slots = []
        for _ in range(n):
            operator, present = (rng.randint(1, 4), rng.randint(0, 1))
            current = rng.choice(values + [rng.randint(I64_LOW, I64_HIGH)]) if present else 0
            slots.append((operator, present, current))
        updates = [(rng.randrange(n), rng.choice(values + [rng.randint(I64_LOW, I64_HIGH)])) for _ in range(rng.choice((0, 1, 2, 7, 32, 128)))]
        rows.append((f'random-{index}', slots, updates))
    slots = [(1 + i % 4, 0, 0) for i in range(MAX_SLOTS)]
    updates = [(i % MAX_SLOTS, 7 if i % 4 == 3 else i % 31 - 15) for i in range(MAX_UPDATES)]
    rows.append(('maximum-extent-and-every-accepted-update', slots, updates))
    rows.append(('maximum-extent-last-update-overflow', [(1, 1, I64_HIGH)], [(0, 0)] * (MAX_UPDATES - 1) + [(0, 1)]))
    require(len({row[0] for row in rows}) == len(rows), 'unique aggregation corpus labels')
    return rows


def aggregation_malformed():
    sample = aggregation_frame([(1, 0, 0), (4, 1, 17)], [(0, 1), (1, 17)])
    rows = [(f'truncated-{i}', sample[:i]) for i in range(len(sample))]
    rows += [('trailing-byte', sample + b'\x00'), ('trailing-word', sample + b'\x00' * 8)]
    for offset, values in ((0, (0, 2, U64)), (8, (MAX_SLOTS + 1, U64)), (16, (MAX_UPDATES + 1, U64)), (24, (1, U64)), (32, (0, 5, U64)), (40, (2, U64)), (48, (1, 1 << 63, U64)), (80, (2, U64))):
        for value in values:
            data = bytearray(sample)
            struct.pack_into('<Q', data, offset, value)
            rows.append((f'bad-word-{offset}-{value}', bytes(data)))
    rows.append(('empty-slots-with-update', aggregation_frame([], [(0, 1)])))
    return rows


def preference_frame(current, target, eta, revision=1):
    require(len(current) == len(target), 'reference axis dimensions differ')
    return struct.pack('<4Q', 1, len(current), eta, revision) + b''.join((struct.pack('<qq', x, y) for x, y in zip(current, target, strict=True)))


def preference_sizes(dimensions):
    stride = 16 + 8 * dimensions
    return (64 + 64 * stride, 8 * dimensions + 64 * stride)


def preference_cases():
    rows = []

    def add(label, current, target, eta, revision=1):
        rows.append((label, current, target, eta, revision))
    for eta in (ETA_LOW, ETA_LOW + 1, (ETA_LOW + ETA_HIGH) // 2, ETA_HIGH - 1, ETA_HIGH):
        for difference in (0, 1, 4095, 4096, 4097, 8192, PREFERENCE_ONE, 2 * PREFERENCE_ONE):
            for sign in (-1, 1):
                current, target = (0, sign * difference) if difference <= PREFERENCE_ONE else (-sign * PREFERENCE_ONE, sign * PREFERENCE_ONE)
                add(f'boundary-{eta}-{difference}-{sign}', [current], [target], eta)
    add('positive-negative-half-even-quarter', [0] * 5, [4097, 2, 6, -2, -6], ETA_HIGH)
    add('positive-negative-half-even-sixteenth', [0] * 5, [PREFERENCE_ONE, 8, 24, -8, -24], ETA_LOW)
    for revision in (U64, U64 - 1, U64 - 2, U64 - 63, U64 - 64):
        for delta in (0, 4096, 4097, PREFERENCE_ONE):
            for eta in (ETA_LOW, ETA_HIGH):
                add(f'revision-{revision}-{delta}-{eta}', [0], [delta], eta, revision)
    for dimensions in (1, 2, 3, 16, 63, 64):
        current = [-PREFERENCE_ONE if axis % 2 == 0 else PREFERENCE_ONE for axis in range(dimensions)]
        target = [-value for value in current]
        add(f'extreme-dimensions-{dimensions}', current, target, ETA_HIGH)
        add(f'exhaust-dimensions-{dimensions}', current, target, ETA_LOW)
    boundary = 238898
    for sign in (-1, 1):
        for revision in (1, U64 - 64, U64 - 63):
            add(f'step-64-{sign}-{revision}', [0], [sign * boundary], ETA_LOW, revision)
    rng = random.Random(20346743192438086)
    for index in range(256):
        dimensions = rng.choice((1, 2, 3, 8, 16, 32, 64))
        current = [rng.randint(-PREFERENCE_ONE, PREFERENCE_ONE) for _ in range(dimensions)]
        target = [rng.randint(-PREFERENCE_ONE, PREFERENCE_ONE) for _ in range(dimensions)]
        eta = rng.choice((ETA_LOW, ETA_HIGH, rng.randint(ETA_LOW, ETA_HIGH)))
        revision = rng.choice((1, 17, U64 - rng.randint(0, 64)))
        add(f'random-{index}', current, target, eta, revision)
    require(len({row[0] for row in rows}) == len(rows), 'duplicate rational corpus label')
    return rows


def preference_malformed():
    sample = preference_frame([0], [4097], ETA_HIGH)
    rows = [(f'truncated-{length}', sample[:length]) for length in range(len(sample))]
    rows.append(('trailing-input-byte', sample + b'\x00'))
    rows.append(('trailing-input-word', sample + b'\x00' * 8))
    for offset, values in ((0, (0, 2, U64)), (8, (0, 65, U64)), (16, (0, ETA_LOW - 1, ETA_HIGH + 1, U64)), (24, (0,)), (32, (PREFERENCE_ONE + 1, -PREFERENCE_ONE - 1 & U64, 1 << 63)), (40, (PREFERENCE_ONE + 1, -PREFERENCE_ONE - 1 & U64, (1 << 63) - 1))):
        for value in values:
            raw = bytearray(sample)
            struct.pack_into('<Q', raw, offset, value)
            rows.append((f'invalid-{offset}-{value}', bytes(raw)))
    sample = preference_frame([0] * 64, [4097] * 64, ETA_HIGH)
    for offset in (32 + 63 * 16, 40 + 63 * 16):
        raw = bytearray(sample)
        struct.pack_into('<q', raw, offset, -PREFERENCE_ONE - 1)
        rows.append((f'invalid-final-axis-{offset}', bytes(raw)))
    return rows


STREAM_PINS = {'aggregation-malformed.bin': (134, 9697, '1ded2199ed77f67c26cc330d4eb320224475de6c280e5eb0f7fd3ad76c96307a'), 'aggregation-sequence.bin': (3, 120, '82001f03d50b19b29358c5ebbca53557eea7a60e803f20c799ccd45c5fb160eb'), 'aggregation-valid.bin': (758, 1592944, '556edbf3547b4fbd789a8dc57ed3047a1eb488a3994b2407757f987761a2c75c'), 'preference-malformed.bin': (69, 4713, 'be36e00c07832b458338aae17c6d4841ca82a31244e6fc232a838d4ce8d45f87'), 'preference-valid.bin': (396, 90400, 'f7473fe98f3e927d6d7d5c3a1055827c3744ad7742e70e76f7e829f63463245c')}


def descriptor_stream():
    return b"".join(struct.pack("<5Q", 32, 1, case_id, 0, 0) for case_id in range(3))


def build_input_streams():
    """Return fixed byte inputs and labels; there are no expected outputs."""
    values = {
        "aggregation-valid.bin": [(label, aggregation_frame(slots, updates))
                                  for label, slots, updates in aggregation_cases()],
        "preference-valid.bin": [(label, preference_frame(current, target, eta, revision))
                                 for label, current, target, eta, revision in preference_cases()],
        "aggregation-malformed.bin": aggregation_malformed(),
        "preference-malformed.bin": preference_malformed(),
    }
    streams, indexes = {}, {}
    for name, records in values.items():
        raw = bytearray()
        index = []
        for ordinal, (label, source) in enumerate(records):
            index.append({"ordinal": ordinal, "label": label, "frame_offset": len(raw),
                          "input_bytes": len(source),
                          "input_sha256": hashlib.sha256(source).hexdigest()})
            raw.extend(struct.pack("<Q", len(source)))
            raw.extend(source)
        require(len({row["label"] for row in index}) == len(index), "duplicate input label")
        streams[name], indexes[name] = bytes(raw), index
    streams["aggregation-sequence.bin"] = descriptor_stream()
    for name, raw in streams.items():
        count, extent, digest = STREAM_PINS[name]
        require(len(raw) == extent and hashlib.sha256(raw).hexdigest() == digest,
                "fixed corpus input bytes differ: " + name)
        actual_count = len(indexes[name]) if name in indexes else 3
        require(actual_count == count, "fixed corpus input count differs: " + name)
    require(set(streams) == set(STREAM_PINS), "fixed corpus inventory differs")
    return streams, indexes
