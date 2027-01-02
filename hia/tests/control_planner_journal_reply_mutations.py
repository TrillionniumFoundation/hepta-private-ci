"""Mutate actual replies while rebuilding unchanged requests in the real caller."""
from collections import Counter
import hashlib
from control_planner_journal_protocol import q, word, record

MAX = (1 << 64) - 1

def encode_operation(operation):
    code, *values = operation
    if code in (0, 1):
        offset, mask = values
        return q(code) + q(offset) + bytes([mask])
    if code in (2, 3, 4):
        return q(code) + q(values[0])
    if code in (5, 6):
        return q(code) + record(values[0])
    if code in (7, 8):
        return q(code) + q(values[0]) + record(values[1])
    raise ValueError('unknown mutation operation')

def mutations(frame, exhaustive):
    output = frame.output
    result, seen = [('positive', b'')], {b''}
    def add(label, *operations):
        value = b''.join(encode_operation(op) for op in operations)
        program = q(len(operations)) + value
        if program not in seen:
            result.append((label, program))
            seen.add(program)
    # Every original frame is admitted, then exercises all six independent failures.
    add('all/written', (2, 0))
    add('all/output-extent', (3, frame.capacity - 1))
    add('all/workspace-extent', (4, 607))
    add('all/echo', (0, 160, 1))
    add('all/workspace-guard', (1, 192, 1))
    add('all/version', (0, 0, 1))
    if not exhaustive:
        return [(name, q(0) if not program else program) for name, program in result]
    for offset in range(160, 320):
        add('selected/echo-byte', (0, offset, 1))
    for offset in range(192, 320):
        add('selected/workspace-guard-byte', (1, offset, 1))
    for offset in [*range(0, 8), *range(16, 80), *range(136, 144)]:
        add('selected/metadata-byte', (0, offset, 1))
    add('selected/status-enum', (7, 8, q(16)))
    for offset in (80, 120, 128):
        add('selected/nonboolean', (7, offset, q(2)))
    add('selected/error-index', (7, 144, q(0 if word(output, 144) == MAX else MAX)))
    add('selected/error-detail', (7, 152, q(0 if word(output, 152) else 1)))
    for value in (0, 319, frame.written - 1, frame.written + 1, frame.capacity + 1, 0xFFFFFFFF):
        if value != frame.written:
            add('selected/written-extent', (2, value))
    for value in (0, 1, frame.capacity - 1):
        add('selected/output-truncate', (3, value))
    for value in (0, 1, 607):
        add('selected/workspace-truncate', (4, value))
    add('selected/output-append', (5, b'\0'))
    add('selected/workspace-append', (6, b'\0'))
    if frame.capacity > frame.written:
        for offset in sorted({frame.written, frame.capacity - 1}):
            add('selected/output-tail', (0, offset, 1))
    if frame.status == 0:
        selected = word(output, 80)
        add('selected/selection-flag', (7, 80, q(1 - selected)))
        if selected:
            add('selected/selection-empty', (7, 88, bytes(32)))
        else:
            add('selected/selection-hidden', (0, 88, 1))
        add('selected/appended-flag', (7, 128, q(1 - word(output, 128))))
        if frame.mode != 3:
            add('selected/query-only-flag', (7, 120, q(1)))
        count = word(output, 32)
        if frame.mode == 1:
            offsets = range(320, 464)
        elif frame.mode == 0 and count:
            indices = sorted({0, count // 2, count - 1})
            offsets = [320 + 144 * index + byte for index in indices for byte in range(144)]
        elif frame.mode == 2:
            indices = sorted({0, count // 2, count - 1}) if count else []
            offsets = list(range(320, 332)) + [332 + 137 * index + byte
                for index in indices for byte in range(137)]
        else:
            offsets = []
        for offset in offsets:
            add('selected/complete-entry-field', (0, offset, 1))
        hashed = (frame.mode == 1 and word(output, 128) == 1) or (frame.mode == 0 and count > 0)
        if hashed:
            for offset in range(320, 352):
                add('selected/workspace-digest-byte', (1, offset, 1))
            last = 432 if frame.mode == 1 else 320 + 144 * (count - 1) + 112
            add('selected/head-and-entry', (0, 48, 1), (0, last, 1))
            add('selected/head-and-workspace', (0, 48, 1), (1, 327, 1))
            add('selected/entry-and-workspace', (0, last, 1), (1, 327, 1))
            if frame.mode == 0:
                add('selected/head-entry-workspace-vs-wire', (0, 48, 1), (0, last, 1), (1, 327, 1))
    unhashed = frame.mode in (2, 3) or (frame.mode == 1 and (frame.status or not word(output, 128)))
    if frame.mode == 0:
        unhashed |= frame.status in (2, 5, 6)
        unhashed |= frame.status in (7, 8, 10) and word(output, 144) == 0
        unhashed |= frame.status == 0 and word(output, 32) == 0
    if unhashed:
        assert frame.workspace == bytes(608)
        for offset in range(608):
            add('selected/nonhash-workspace-byte', (1, offset, 1))
    return [(name, q(0) if not program else program) for name, program in result]

def write_admission(path, recipes, frames, selected):
    assert len(recipes) == len(frames) == 3478
    selected_set = set(selected)
    expected, labels, rows = [], Counter(), []
    positives = negatives = 0
    with path.open('xb') as stream:
        for index, (recipe, frame) in enumerate(zip(recipes, frames, strict=True)):
            programs = mutations(frame, index in selected_set)
            assert programs[0] == ('positive', q(0))
            payload = record(frame.raw) + q(len(programs)) + b''.join(value for _, value in programs)
            stream.write(record(record(recipe) + record(payload)))
            accepted = b'\1' + bytes(len(programs) - 1)
            expected.append(accepted)
            positives += 1
            negatives += len(programs) - 1
            labels.update(name for name, _ in programs)
            rows.append(dict(case=index, programs=len(programs), selected=index in selected_set,
                capture_sha256=hashlib.sha256(frame.raw).hexdigest()))
    metadata = dict(positive=positives, negative=negatives, selected_actual_frames=selected,
        cases=rows, groups=dict(labels), input_bytes=path.stat().st_size,
        input_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        caller_request_and_metadata_mutated=False,
        expected_semantics_source='Both complete original Rust executions',
        jointly_forged_all_digest_copies_authenticated=False,
        unused_hash_temporaries_authenticated=False)
    return expected, metadata
