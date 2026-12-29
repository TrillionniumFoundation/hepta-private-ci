"""Corrupt complete replies emitted by the actual HIA export; no result oracle."""
import struct

from control_state_apply_protocol import REQUEST_BYTES, REPLY_BYTES

INVALID = (1 << 32) - 1
SHORT = INVALID - 1

def word(data, offset):
    return struct.unpack_from("<Q", data, offset)[0]

def put(data, offset, value):
    struct.pack_into("<Q", data, offset, value)

def admission_records(cases, sources, replies):
    assert len(cases) == len(sources) == len(replies)
    rows = []
    metadata = []

    def add(index, label, reply, written=REPLY_BYTES, admitted=False):
        source = sources[index]
        assert len(source) == REQUEST_BYTES
        rows.append(source + struct.pack("<II", written, len(reply)) + bytes(reply))
        metadata.append(dict(index=len(metadata), whole_case=index, label=label,
                             expected_admitted=admitted))

    for index, (case, reply) in enumerate(zip(cases, replies)):
        status = word(reply, 8)
        assert status in range(8) and len(reply) == REPLY_BYTES
        add(index, case["label"] + "/actual-native", reply, admitted=True)
        for forged in range(8):
            if forged == status:
                continue
            changed = bytearray(reply)
            put(changed, 8, forged)
            if forged:
                changed[16:288] = bytes(272)
            add(index, case["label"] + "/forged-first-error-" + str(forged), changed)

    success = next(i for i, reply in enumerate(replies) if word(reply, 8) == 0)
    reply = replies[success]
    for offset in range(REPLY_BYTES):
        changed = bytearray(reply)
        changed[offset] ^= 1
        add(success, "reply-byte-" + str(offset), changed)
    for status in (8, 1 << 32, (1 << 32) + 1, 1 << 63, (1 << 64) - 1):
        changed = bytearray(reply)
        put(changed, 8, status)
        add(success, "unknown-status-" + str(status), changed)
    for written in (0, 1, REPLY_BYTES - 1, REPLY_BYTES + 1, SHORT, INVALID):
        add(success, "written-" + str(written), reply, written=written)
    for length in (0, 1, REPLY_BYTES - 1, REPLY_BYTES + 1):
        changed = (reply + bytes(max(0, length - len(reply))))[:length]
        add(success, "reply-extent-" + str(length), changed)

    for offset in (16, 24):
        changed = bytearray(reply)
        put(changed, offset, (word(changed, offset) + 1) & ((1 << 64) - 1))
        if offset == 16:
            put(changed, 48, word(changed, offset))
        add(success, "coordinated-nextstate-" + str(offset), changed)
    transitions = {}
    for index, current in enumerate(replies):
        if word(current, 8) == 0:
            transitions.setdefault((word(sources[index], 24), word(sources[index], 48)), index)
    assert len(transitions) == 5
    for index in transitions.values():
        original = replies[index]
        other = next(replies[i] for i in transitions.values()
                     if word(replies[i], 32) != word(original, 32))
        changed = bytearray(original)
        for start, end in ((32, 40), (56, 64), (80, 112)):
            changed[start:end] = other[start:end]
        add(index, "coordinated-other-mode-and-native-digest", changed)

    errors = {}
    for index, current in enumerate(replies):
        status = word(current, 8)
        if status:
            errors.setdefault(status, index)
    assert set(errors) == set(range(1, 8))
    for status, index in errors.items():
        for offset in range(16, 288):
            changed = bytearray(replies[index])
            changed[offset] ^= 1
            add(index, "error-payload-" + str(status) + "-" + str(offset), changed)
    assert sum(row["expected_admitted"] for row in metadata) == len(cases)
    return b"".join(rows), metadata
