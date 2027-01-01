"""Exact raw transport and framed actual-caller records; no digest model."""
import struct

CAP = 1_048_576
REQUEST_HEADER_BYTES = 32
REPLY_BYTES = 88
WORKSPACE_BYTES = 640
SAMPLE_HEADER_BYTES = 56
INVALID = (1 << 32) - 1
SHORT = INVALID - 1
MASK64 = (1 << 64) - 1

def word(raw, offset):
    return struct.unpack_from("<Q", raw, offset)[0]

def put(raw, offset, value):
    struct.pack_into("<Q", raw, offset, value)

def altered(raw, offset, value):
    result = bytearray(raw)
    put(result, offset, value)
    return bytes(result)

def record(raw):
    return len(raw).to_bytes(8, "little") + raw

def split_records(raw):
    rows = []
    position = 0
    while position < len(raw):
        assert position + 8 <= len(raw), "truncated record header"
        length = word(raw, position)
        position += 8
        assert length <= len(raw) - position, "truncated record payload"
        rows.append(raw[position:position + length])
        position += length
    assert position == len(raw)
    return rows

def unpack_sample(raw):
    assert len(raw) >= SAMPLE_HEADER_BYTES, "truncated sample header"
    words = struct.unpack_from("<7Q", raw)
    reply_end = SAMPLE_HEADER_BYTES + words[5]
    assert reply_end + words[6] == len(raw), "sample extent differs"
    return words[:4], words[4], raw[SAMPLE_HEADER_BYTES:reply_end], raw[reply_end:]

def sample(expected, written, reply, workspace):
    assert len(expected) == 4
    return struct.pack("<7Q", *expected, written, len(reply), len(workspace)) + reply + workspace

def capture_rows(raw, cases, digests):
    lists = split_records(raw)
    assert len(lists) == len(cases) == len(digests)
    frames = []
    selections = set()
    for count in (0, 1, 2, 32, 33, 128, 129, 1025, 7940, 7941, 7942, 16384):
        selections.add(next(index for index, case in enumerate(cases)
                            if len(case.prepared.resource_rejected_candidate_ids) == count))
    selections.add(next(index for index, case in enumerate(cases)
                        if len(case.prepared.plan_id) == 128))
    selected = []
    for index, (case, digest, raw_list) in enumerate(zip(cases, digests, lists)):
        value = case.prepared
        identifiers = value.resource_rejected_candidate_ids
        assert len(raw_list) >= 8 and word(raw_list, 0) == len(identifiers) + 2
        samples = split_records(raw_list[8:])
        assert len(samples) == len(identifiers) + 2
        total_bytes = 302 + len(value.plan_id)
        selected_stages = {0, len(samples) - 1}
        if identifiers:
            selected_stages.update((1, 1 + len(identifiers) // 2, len(identifiers)))
        for stage, raw_sample in enumerate(samples):
            expected, written, reply, workspace = unpack_sample(raw_sample)
            operation = 0 if stage == 0 else 2 if stage == len(samples) - 1 else 1
            processed = min(stage, len(identifiers))
            if operation == 1:
                total_bytes += 4 + len(identifiers[stage - 1])
            elif operation == 2:
                total_bytes += 8
            assert expected == (operation, len(identifiers), processed, total_bytes)
            assert written == REPLY_BYTES and len(reply) == REPLY_BYTES
            assert len(workspace) == WORKSPACE_BYTES
            assert struct.unpack_from("<6Q", reply) == (
                1, operation, len(identifiers), processed, total_bytes,
                2 if operation == 2 else 1)
            assert reply[80:88] == bytes(8)
            assert reply[48:80] == (digest if operation == 2 else bytes(32))
            frames.append(raw_sample)
            if index in selections and stage in selected_stages:
                selected.append((index, stage, raw_sample))
    assert len(frames) == sum(len(case.prepared.resource_rejected_candidate_ids) + 2
                              for case in cases)
    return frames, selected
