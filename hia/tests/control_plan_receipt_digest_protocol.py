"""Exact receipt transport observations; no canonical encoding or digest model."""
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

def selected_case_indices(cases):
    selections = set()
    for count in (0, 1, 2, 32, 33, 128, 129, 1025, 7941, 7942, 7943, 8192, 16384):
        selections.add(next(index for index, case in enumerate(cases)
                            if len(case.receipt.resource_rejected_candidate_ids) == count))
    for disposition in range(5):
        selections.add(next(index for index, case in enumerate(cases)
                            if case.receipt.evaluation_disposition == disposition))
    for disclosure in range(4):
        selections.add(next(index for index, case in enumerate(cases)
                            if case.receipt.search_disclosure == disclosure))
    for identifier in (None, b"A", b":" * 128):
        for digest in (None, bytes(32), bytes([255]) * 32):
            selections.add(next(index for index, case in enumerate(cases)
                                if case.receipt.chosen_candidate_id == identifier
                                and case.receipt.chosen_plan_digest == digest))
    selections.add(next(index for index, case in enumerate(cases)
                        if len(case.receipt.plan_id) == 128))
    return selections

def selected_stages(identifier_count):
    result = {0, identifier_count + 1}
    if identifier_count:
        result.update((1, 1 + identifier_count // 2, identifier_count))
    return result

def capture_rows(raw, cases, digests):
    lists = split_records(raw)
    assert len(lists) == len(cases) == len(digests)
    selections = selected_case_indices(cases)
    frames = []
    selected = []
    for index, (case, digest, raw_list) in enumerate(zip(cases, digests, lists)):
        value = case.receipt
        identifiers = value.resource_rejected_candidate_ids
        total_frames = len(identifiers) + 2
        assert len(raw_list) >= 8 and word(raw_list, 0) == total_frames
        samples = split_records(raw_list[8:])
        assert len(samples) == total_frames
        total_bytes = 310 + len(value.plan_id)
        metadata = [(0, len(identifiers), 0, total_bytes)]
        for position, identifier in enumerate(identifiers):
            total_bytes += 4 + len(identifier)
            metadata.append((1, len(identifiers), position + 1, total_bytes))
        total_bytes += 140 + (0 if value.chosen_candidate_id is None
                              else 4 + len(value.chosen_candidate_id))
        total_bytes += 0 if value.chosen_plan_digest is None else 32
        metadata.append((2, len(identifiers), len(identifiers), total_bytes))
        assert len(metadata) == len(samples)
        chosen_stages = selected_stages(len(identifiers))
        for stage, (wanted, raw_sample) in enumerate(zip(metadata, samples)):
            expected, written, reply, workspace = unpack_sample(raw_sample)
            assert expected == wanted
            operation, total, processed, canonical_bytes = expected
            assert written == REPLY_BYTES and len(reply) == REPLY_BYTES
            assert len(workspace) == WORKSPACE_BYTES
            assert struct.unpack_from("<6Q", reply) == (
                1, operation, total, processed, canonical_bytes,
                2 if operation == 2 else 1)
            assert reply[80:88] == bytes(8)
            assert reply[48:80] == (digest if operation == 2 else bytes(32))
            frames.append(raw_sample)
            if index in selections and stage in chosen_stages:
                selected.append((index, stage, raw_sample))
    assert len(frames) == sum(2 + len(case.receipt.resource_rejected_candidate_ids)
                             for case in cases)
    return frames, selected
