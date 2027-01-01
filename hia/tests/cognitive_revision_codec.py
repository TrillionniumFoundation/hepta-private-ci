"""Encode original cognitive revision observations without making decisions."""

import struct


SOURCE_BYTES = 512
OUTPUT_BYTES = 64


def word(source, offset, value):
    struct.pack_into("<Q", source, offset, value)


def signed_word(source, offset, value):
    struct.pack_into("<q", source, offset, value)


def encode(value):
    source = bytearray(SOURCE_BYTES)
    word(source, 0, 1)
    operation = value["operation"]
    word(source, 8, operation)
    word(source, 48, int(value["draft_lifecycle"] == "tombstoned"))
    if value["draft_lifecycle"] not in ("active", "tombstoned"):
        raise ValueError("unknown typed draft lifecycle")
    if operation == 0:
        word(source, 16, len(value["content"].encode("utf-8")))
        signed_word(source, 24, value["valid_from"])
        until = value["valid_to"]
        word(source, 32, int(until is not None))
        if until is not None:
            signed_word(source, 40, until)
        if value["draft_lifecycle"] == "tombstoned":
            reason = value["reason"].encode("utf-8")
            word(source, 56, len(reason))
            prefix = reason[:256]
            source[256:256 + len(prefix)] = prefix
    elif operation == 1:
        signed_word(source, 64, value["current_revision"])
        word(source, 72, value["expected_revision"])
        for key, tag_offset, digest_offset in (
            ("current_scope", 80, 112), ("draft_scope", 88, 176)
        ):
            scope = value[key]
            if scope["kind"] == "agent":
                continue
            if scope["kind"] != "workspace":
                raise ValueError("unknown typed cognitive scope")
            word(source, tag_offset, 1)
            digest = scope["digest"].encode("utf-8")
            if key == "current_scope":
                # The real consumer reaches this phase only after decode_scope.
                if len(digest) != 64 or any(c not in b"0123456789abcdef" for c in digest):
                    raise ValueError("current scope has not passed original decode_scope")
            else:
                word(source, 104, len(digest))
            prefix = digest[:64]
            source[digest_offset:digest_offset + len(prefix)] = prefix
        lifecycle = value["current_lifecycle"].encode("utf-8")
        word(source, 96, len(lifecycle))
        prefix = lifecycle[:10]
        source[240:240 + len(prefix)] = prefix
    else:
        raise ValueError("unknown observation phase")
    return bytes(source)


def result(source, data):
    if len(source) != SOURCE_BYTES or len(data) != OUTPUT_BYTES:
        raise ValueError("native reply extent")
    version, operation, status, next_revision, current, expected, content, reason = struct.unpack("<8Q", data)
    request = struct.unpack_from("<14Q", source)
    if version != 1 or operation != request[1]:
        raise ValueError("native reply protocol/operation")
    if (current, expected, content, reason) != (request[8], request[9], request[2], request[7]):
        raise ValueError("native reply observations")
    allowed = {0: {0, 1, 2, 3}, 1: {0, 4, 5, 6, 7, 8}}
    if status not in allowed[operation] or ((operation == 0 or status != 0) and next_revision != 0):
        raise ValueError("native reply status/result")
    if status == 0:
        if operation == 1 and not 1 <= next_revision <= (1 << 63) - 1:
            raise ValueError("native next revision representation")
        return {"status": "accepted", "next_revision": next_revision if operation else None}
    signed_current = struct.unpack_from("<q", source, 64)[0]
    errors = {
        1: ("Invalid", "memory content must contain 1..=65536 bytes"),
        2: ("Invalid", "memory valid_to must be after valid_from"),
        3: ("Invalid", "tombstone reason must contain 1..=256 bytes"),
        4: ("AccessDenied", "memory scope cannot change across revisions"),
        5: ("Invalid", "revision exceeds i64"),
        6: ("Conflict", f"expected memory revision {expected}, found {signed_current}"),
        7: ("Conflict", "a tombstoned memory cannot be resurrected by correction"),
        8: ("Corrupt", "memory revision overflow"),
    }
    kind, message = errors[status]
    return {"status": "error", "class": kind, "message": message}
