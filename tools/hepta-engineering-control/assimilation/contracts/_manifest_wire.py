"""Private sequential BEGIN/FEED/FINISH transport for the HIA manifest encoder.

One call owns its entire state chain. No caller can provide, reset or resume a
state. The host copies native-requested text and checks results; HIA determines
field ordering and canonical JSON escaping.
"""

from dataclasses import dataclass
import struct

from ._manifest_encoding_checks import (
    FIELDS,
    NativeManifestError,
    capture_rows,
    validate_complete,
)

MAX_WORD = (1 << 64) - 1
PACKET_CODEPOINTS = 4096
STATE_BYTES = 256
REPLY_PREFIX_BYTES = 64 + STATE_BYTES
OUTPUT_CAPACITY = 65_536


@dataclass(frozen=True)
class _Reply:
    state: bytes
    phase: int
    ordinal: int
    row: int
    offset: int
    fragment: bytes


def _require(condition, description):
    if not condition:
        raise NativeManifestError(description)


def _decode_reply(data, operation, rows, previous=None, consumed=0):
    _require(type(data) is bytes and len(data) >= REPLY_PREFIX_BYTES,
             "short native manifest reply")
    version, echoed, phase, row, offset, used, emitted, reserved = struct.unpack(
        "<8Q", data[:64]
    )
    _require((version, echoed, used, reserved) == (1, operation, consumed, 0),
             "native manifest reply header")
    _require(emitted == len(data) - REPLY_PREFIX_BYTES,
             "native manifest emitted length")
    state = data[64:REPLY_PREFIX_BYTES]
    words = struct.unpack("<32Q", state)
    variant = 0 if len(rows) == 12 else 1
    _require(words[:4] == (1, phase, variant, len(rows))
             and words[6:8] == (0, 0),
             "native manifest state header")
    ordinal, state_offset = words[4:6]
    indices, lengths = words[8:20], words[20:32]
    _require(tuple(sorted(indices[:len(rows)])) == tuple(range(len(rows)))
             and indices[len(rows):] == (MAX_WORD,) * (12 - len(rows))
             and lengths[len(rows):] == (0,) * (12 - len(rows)),
             "native manifest state permutation")
    fields = FIELDS if variant == 0 else tuple(
        key for key in FIELDS if key != "serviceGraphDigest"
    )
    _require(tuple(rows[index][0] for index in indices[:len(rows)]) == fields,
             "native manifest state key order")
    _require(tuple(len(rows[index][1]) for index in indices[:len(rows)])
             == lengths[:len(rows)],
             "native manifest state lengths")
    _require(phase in (0, 1, 2), "native manifest state phase")
    if phase == 0:
        _require(ordinal < len(rows), "native manifest active ordinal")
        length = lengths[ordinal]
        _require(state_offset < length or (length == 0 and state_offset == 0),
                 "native manifest active offset")
        _require(row == indices[ordinal], "native manifest requested row")
    else:
        _require(ordinal == len(rows) and state_offset == 0 and row == MAX_WORD,
                 "native manifest terminal cursor")
    _require(offset == state_offset, "native manifest requested offset")
    fragment = data[REPLY_PREFIX_BYTES:]
    if operation == 0:
        _require(previous is None and (phase, ordinal, offset) == (0, 0, 0)
                 and fragment == b"{",
                 "native manifest BEGIN result")
    else:
        _require(previous is not None, "native manifest absent prior state")
        old = struct.unpack("<32Q", previous.state)
        _require(words[0] == old[0] and words[2:4] == old[2:4]
                 and words[6:] == old[6:],
                 "native manifest immutable state")
        if operation == 1:
            _require(previous.phase == 0, "native manifest FEED order")
            remaining = len(rows[previous.row][1]) - previous.offset
            _require(0 <= consumed <= remaining
                     and (consumed > 0 or remaining == 0),
                     "native manifest FEED progress")
            complete = consumed == remaining
            want_ordinal = previous.ordinal + int(complete)
            want_offset = 0 if complete else previous.offset + consumed
            want_phase = int(want_ordinal == len(rows))
            _require((phase, ordinal, offset)
                     == (want_phase, want_ordinal, want_offset),
                     "native manifest FEED transition")
        else:
            _require(operation == 2 and previous.phase == 1
                     and (phase, ordinal, offset) == (2, len(rows), 0)
                     and fragment == b"}",
                     "native manifest FINISH transition")
    return _Reply(state, phase, ordinal, row, offset, fragment)


def encode_manifest(value, invoke):
    """Encode one complete internal manifest using a private native state chain."""
    rows = capture_rows(value)
    variant = 0 if len(rows) == 12 else 1
    records = []
    for key, text in rows:
        raw_key = key.encode("ascii")
        records.append(struct.pack("<2Q", len(raw_key), len(text)) + raw_key)
    begin = struct.pack("<4Q", 1, 0, variant, len(rows)) + b"".join(records)
    reply = _decode_reply(invoke(begin), 0, rows)
    fragments = [reply.fragment]
    while reply.phase == 0:
        text = rows[reply.row][1]
        # capture_rows produced an exact base str; neither overridden iteration
        # nor an overridden __getitem__, __len__ or encode is consulted.
        chunk = str.__getitem__(
            text, slice(reply.offset, reply.offset + PACKET_CODEPOINTS)
        )
        scalars = tuple(ord(item) for item in str.__iter__(chunk))
        feed = (struct.pack("<4Q", 1, 1, len(scalars), 0) + reply.state
                + struct.pack("<" + "I" * len(scalars), *scalars))
        reply = _decode_reply(invoke(feed), 1, rows, reply, len(scalars))
        fragments.append(reply.fragment)
    finish = struct.pack("<4Q", 1, 2, 0, 0) + reply.state
    reply = _decode_reply(invoke(finish), 2, rows, reply)
    fragments.append(reply.fragment)
    complete = b"".join(fragments)
    validate_complete(complete, rows)
    return complete

