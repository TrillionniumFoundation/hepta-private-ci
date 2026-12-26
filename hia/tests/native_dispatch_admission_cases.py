"""Full UTF-8 Dispatch inputs; expected semantics come from frozen Rust."""
import struct

MAX = (1 << 64) - 1
STRINGS = ("thread_id", "model_provider", "context_digest", "owner_context_digest",
           "codex_payload_digest", "codex_request_digest", "app_server_version", "protocol_id",
           "codex_source_admission_digest", "codex_home_digest", "codex_session_id",
           "codex_revocation_head_sha256", "codex_authority_witness_sha256")
NUMBERS = ("codex_connection_id", "codex_deadline_ms", "codex_authority_epoch", "codex_revocation_revision")
OPTIONAL = STRINGS[3:] + NUMBERS
IDENTITIES = ("thread_id", "model_provider", "protocol_id", "codex_session_id")
DIGESTS = tuple(field for field in STRINGS if field not in IDENTITIES + ("app_server_version",))


def valid():
    value = {field: "a" * 64 for field in DIGESTS}
    value.update({field: "AZaz09._:-" for field in IDENTITIES})
    value["app_server_version"] = "1.0 (test)"
    value.update({field: 1 for field in NUMBERS})
    return value


def legacy():
    return dict(valid(), **{field: None for field in OPTIONAL})


def frame(value):
    result = bytearray(struct.pack("<QQ", 1, 0))
    for field in STRINGS:
        text = value[field]
        raw = b"" if text is None else text.encode()
        result += struct.pack("<QQ", int(text is not None), len(raw))
        result += raw[:128].ljust(128, b"\0")
    for field in NUMBERS:
        number = value[field]
        result += struct.pack("<QQ", int(number is not None), 0 if number is None else number)
    assert len(result) == 1952
    return bytes(result)


def original_inputs(values):
    result = bytearray()
    for value in values:
        result += struct.pack("<QQ", 1, 0)
        for field in STRINGS:
            text = value[field]
            raw = b"" if text is None else text.encode()
            result += struct.pack("<QQ", int(text is not None), len(raw)) + raw
        for field in NUMBERS:
            number = value[field]
            result += struct.pack("<QQ", int(number is not None), 0 if number is None else number)
    return bytes(result)


def rejections():
    return [dict(thread_id=""), dict(model_provider=""), dict(context_digest="0" * 64),
            dict(owner_context_digest="0" * 64), dict(protocol_id=None), dict(codex_session_id=None),
            dict(codex_authority_epoch=None), dict(codex_payload_digest="0" * 64),
            dict(codex_request_digest="0" * 64), dict(app_server_version=""), dict(protocol_id=""),
            dict(codex_source_admission_digest="0" * 64), dict(codex_home_digest="0" * 64),
            dict(codex_connection_id=0), dict(codex_session_id=""), dict(codex_deadline_ms=0),
            dict(codex_authority_epoch=0), dict(codex_revocation_revision=0),
            dict(codex_revocation_head_sha256="0" * 64), dict(codex_authority_witness_sha256="0" * 64)]


def cases():
    values = [valid(), legacy()]

    def add(**fields):
        values.append(dict(valid(), **fields))

    for mask in range(1 << len(OPTIONAL)):
        value = valid()
        for bit, field in enumerate(OPTIONAL):
            if not (mask & (1 << bit)):
                value[field] = None
        values.append(value)
    for field in IDENTITIES:
        for text in ["", "x", "x" * 127, "x" * 128, "x" * 129, "x" * 4096,
                     "._:-", "AZaz09", "é" * 64, "é" * 64 + "x", "中", "x\0y"]:
            add(**{field: text})
        for byte in range(128):
            add(**{field: chr(byte)})
            add(**{field: "x" * 127 + chr(byte)})
    for field in DIGESTS:
        for text in ["", "a" * 63, "a" * 64, "a" * 65, "a" * 4096, "0" * 64,
                     "0" * 63 + "1", "0123456789abcdef" * 4, "A" * 64, "g" * 64,
                     "a" * 63 + "\0", "a" * 62 + "é"]:
            add(**{field: text})
        for position in range(64):
            for text in ("0", "f", "A", "g", "\0"):
                add(**{field: "a" * position + text + "a" * (63 - position)})
    for text in ["", "v", "x" * 127, "x" * 128, "x" * 129, "x" * 4096,
                 "é" * 64, "é" * 64 + "x", "中", "\u0085", "\u2028", "x\0y"]:
        add(app_server_version=text)
    for byte in range(128):
        add(app_server_version=chr(byte))
        add(app_server_version="v" * 127 + chr(byte))
    for field in NUMBERS:
        for number in [None, 0, 1, (1 << 63) - 1, 1 << 63, MAX]:
            add(**{field: number})
    failures = rejections()
    for first in range(len(failures)):
        for second in range(first, len(failures)):
            value = dict(valid(), **failures[first])
            value.update(failures[second])
            values.append(value)
    unique = {}
    for value in values:
        unique.setdefault(tuple(value[field] for field in STRINGS + NUMBERS), value)
    return list(unique.values())


def malformed(valid_frame):
    for size in [0, 1, 7, 8, 15, 16, 159, 160, 1887, 1888, 1935, 1936, 1951]:
        yield f"source-short-{size}", valid_frame[:size]
    yield "source-long", valid_frame + b"x"
    offsets = [(0, [0, 2, MAX]), (8, [1, MAX])]
    offsets += [(16 + 144 * index, [0, 2, MAX] if index < 3 else [2, MAX])
                for index in range(13)]
    offsets += [(1888 + 16 * index, [2, MAX]) for index in range(4)]
    for offset, values in offsets:
        for value in values:
            bad = bytearray(valid_frame)
            struct.pack_into("<Q", bad, offset, value)
            yield f"word-{offset}-{value}", bytes(bad)


def numeric_domain(valid_frame):
    # Raw full-width lengths supplement the allocated UTF-8 oracle domain.
    statuses = [1, 2, 3, 4, 8, 9, 10, 11, 12, 13, 15, 19, 20]
    for index, status in enumerate(statuses):
        data = bytearray(valid_frame)
        struct.pack_into("<Q", data, 24 + 144 * index, MAX)
        yield f"u64-max-length-{index}", bytes(data), status
    for index in range(13):
        data = bytearray(valid_frame)
        data[159 + 144 * index] = 255
        yield f"unused-padding-{index}", bytes(data), 0
    data = bytearray(frame(legacy()))
    for index in range(3, 13):
        start = 16 + 144 * index
        data[start + 8:start + 144] = b"\xff" * 136
    for index in range(4):
        struct.pack_into("<Q", data, 1896 + 16 * index, MAX)
    yield "absent-metadata-ignored", bytes(data), 0
