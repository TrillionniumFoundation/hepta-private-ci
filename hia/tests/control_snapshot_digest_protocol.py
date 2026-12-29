"""Exact raw transport and actual-caller framing; no preimage or digest model."""
import struct

from control_snapshot_digest_cases import VECTOR_FIELDS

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

def selected_case_indices(cases):
    selected = set()
    for count in (0, 1, 2, 32, 33, 128, 129, 1025, 3577, 3578, 3579, 8192):
        selected.add(next(index for index, case in enumerate(cases)
                          if len(case.snapshot.owner_summaries) == count))
    for field in VECTOR_FIELDS:
        for count in (0, 1, 2, 32, 33, 128, 129, 1025, 7941, 7942, 7943, 16384):
            selected.add(next(index for index, case in enumerate(cases)
                              if len(getattr(case.snapshot, field)) == count))
    for count in (1024, 1522, 2048, 4096, 8192):
        selected.add(next(index for index, case in enumerate(cases)
                          if len(case.snapshot.owner_summaries) == count
                          and all(len(getattr(case.snapshot, field)) == count
                                  for field in VECTOR_FIELDS)))
    for readiness in range(3):
        selected.add(next(index for index, case in enumerate(cases)
                          if any(owner.readiness == readiness
                                 for owner in case.snapshot.owner_summaries)))
    selected.add(next(index for index, case in enumerate(cases)
                      if any(len(owner.owner_id) == 128
                             for owner in case.snapshot.owner_summaries)))
    return selected

def frame_metadata(case):
    """Expected transport counts only, derived from the caller's complete object."""
    value = case.snapshot
    owners = value.owner_summaries
    metadata = [(0, len(owners), 0, 234, 0)]
    selected_stages = {0}
    canonical_bytes = 234
    if owners:
        selected_stages.update((1, 1 + len(owners) // 2, len(owners)))
    for position, owner in enumerate(owners):
        canonical_bytes += 165 + len(owner.owner_id)
        metadata.append((1, len(owners), position + 1, canonical_bytes, 0))
    for vector_index, field in enumerate(VECTOR_FIELDS, 1):
        identifiers = getattr(value, field)
        canonical_bytes += 4
        selected_stages.add(len(metadata))
        metadata.append((2, len(identifiers), 0, canonical_bytes, vector_index))
        start = len(metadata)
        if identifiers:
            selected_stages.update((start, start + len(identifiers) // 2,
                                    start + len(identifiers) - 1))
        for position, identifier in enumerate(identifiers):
            canonical_bytes += 4 + len(identifier)
            metadata.append((3, len(identifiers), position + 1, canonical_bytes, vector_index))
    selected_stages.add(len(metadata))
    final_count = len(value.unavailable_owner_ids)
    metadata.append((4, final_count, final_count, canonical_bytes, 3))
    return metadata, selected_stages

def capture_rows(raw, cases, digests):
    lists = split_records(raw)
    assert len(lists) == len(cases) == len(digests)
    frames = []
    selections = selected_case_indices(cases)
    selected = []
    for index, (case, digest, raw_list) in enumerate(zip(cases, digests, lists)):
        metadata, selected_stages = frame_metadata(case)
        assert len(raw_list) >= 8 and word(raw_list, 0) == len(metadata)
        samples = split_records(raw_list[8:])
        assert len(samples) == len(metadata)
        for stage, (wanted, raw_sample) in enumerate(zip(metadata, samples)):
            expected, written, reply, workspace = unpack_sample(raw_sample)
            assert expected == wanted
            operation, total, processed, canonical_bytes, vector_index = expected
            assert written == REPLY_BYTES and len(reply) == REPLY_BYTES
            assert len(workspace) == WORKSPACE_BYTES
            assert struct.unpack_from("<6Q", reply) == (
                1, operation, total, processed, canonical_bytes,
                2 if operation == 4 else 1)
            assert word(reply, 80) == vector_index
            assert reply[48:80] == (digest if operation == 4 else bytes(32))
            frames.append(raw_sample)
            if index in selections and stage in selected_stages:
                selected.append((index, stage, raw_sample))
    assert len(frames) == sum(5 + len(case.snapshot.owner_summaries)
                              + sum(len(getattr(case.snapshot, field)) for field in VECTOR_FIELDS)
                              for case in cases)
    return frames, selected
