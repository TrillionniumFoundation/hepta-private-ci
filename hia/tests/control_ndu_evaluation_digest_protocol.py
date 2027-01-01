"""Exact raw transport and framed actual-caller records; no digest model."""
import struct

CAP = 1_048_576
REQUEST_HEADER_BYTES = 32
REPLY_BYTES = 88
WORKSPACE_BYTES = 640
SAMPLE_HEADER_BYTES = 64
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
    words = struct.unpack_from("<8Q", raw)
    reply_end = SAMPLE_HEADER_BYTES + words[6]
    assert reply_end + words[7] == len(raw), "sample extent differs"
    return words[:5], words[5], raw[SAMPLE_HEADER_BYTES:reply_end], raw[reply_end:]

def sample(expected, written, reply, workspace):
    assert len(expected) == 5
    return struct.pack("<8Q", *expected, written, len(reply), len(workspace)) + reply + workspace

VECTOR_FIELDS = (
    "evaluated_candidate_ids", "rejected_candidate_ids", "pareto_candidate_ids",
)

def capture_rows(raw, cases, digests):
    lists = split_records(raw)
    assert len(lists) == len(cases) == len(digests)
    frames = []
    selections = set()
    for field in VECTOR_FIELDS:
        for count in (0, 1, 2, 32, 33, 128, 129, 1025, 7941, 7942, 7943, 16384):
            selections.add(next(index for index, case in enumerate(cases)
                                if len(getattr(case.evaluation, field)) == count))
    for count in (2646, 2647, 2648, 4096, 8192):
        selections.add(next(index for index, case in enumerate(cases)
                            if all(len(getattr(case.evaluation, field)) == count
                                   for field in VECTOR_FIELDS)))
    for disposition in range(5):
        selections.add(next(index for index, case in enumerate(cases)
                            if case.evaluation.disposition == disposition))
    selections.add(next(index for index, case in enumerate(cases)
                        if case.evaluation.advisory_candidate_id is not None
                        and len(case.evaluation.advisory_candidate_id) == 128))
    selected = []
    for index, (case, digest, raw_list) in enumerate(zip(cases, digests, lists)):
        value = case.evaluation
        vectors = [getattr(value, field) for field in VECTOR_FIELDS]
        total_frames = 4 + sum(len(vector) for vector in vectors)
        assert len(raw_list) >= 8 and word(raw_list, 0) == total_frames
        samples = split_records(raw_list[8:])
        assert len(samples) == total_frames
        metadata = [(0, len(vectors[0]), 0, 152, 0)]
        selected_stages = {0}
        total_bytes = 152
        for vector_index, identifiers in enumerate(vectors):
            if vector_index:
                total_bytes += 4
                selected_stages.add(len(metadata))
                metadata.append((2, len(identifiers), 0, total_bytes, vector_index))
            start = len(metadata)
            if identifiers:
                selected_stages.update((start, start + len(identifiers) // 2,
                                        start + len(identifiers) - 1))
            for position, identifier in enumerate(identifiers):
                total_bytes += 4 + len(identifier)
                metadata.append((1, len(identifiers), position + 1, total_bytes, vector_index))
        total_bytes += 34 + (0 if value.advisory_candidate_id is None
                             else 4 + len(value.advisory_candidate_id))
        selected_stages.add(len(metadata))
        metadata.append((3, len(vectors[2]), len(vectors[2]), total_bytes, 2))
        assert len(metadata) == len(samples)
        for stage, (wanted, raw_sample) in enumerate(zip(metadata, samples)):
            expected, written, reply, workspace = unpack_sample(raw_sample)
            assert expected == wanted
            operation, total, processed, canonical_bytes, vector_index = expected
            assert written == REPLY_BYTES and len(reply) == REPLY_BYTES
            assert len(workspace) == WORKSPACE_BYTES
            assert struct.unpack_from("<6Q", reply) == (
                1, operation, total, processed, canonical_bytes,
                2 if operation == 3 else 1)
            assert word(reply, 80) == vector_index
            assert reply[48:80] == (digest if operation == 3 else bytes(32))
            frames.append(raw_sample)
            if index in selections and stage in selected_stages:
                selected.append((index, stage, raw_sample))
    assert len(frames) == sum(4 + sum(len(getattr(case.evaluation, field))
                                     for field in VECTOR_FIELDS) for case in cases)
    return frames, selected
