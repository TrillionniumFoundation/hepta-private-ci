"""Preserved original inputs and independently reconstructed malformed v2 frames."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import struct
import zlib

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixtures/intuition_distribution"
CORPUS = FIXTURE / "corpus.json"
INPUTS = FIXTURE / "original_inputs.bin.zlib"
ONE = 1 << 32
U64 = (1 << 64) - 1
RAW_BYTES = 21_862_440
RAW_SHA256 = "d6709db45917e5893d3436358d774563215409cb0ef43bb67133df843a7e5ee1"
OUTPUT_BYTES = 21_274_272
OUTPUT_SHA256 = "4aa4ecb4ec69bd4b7b40b18baf295eb06cd5cd92ac3c7b65c66ea9e859346e7f"
COMPRESSED_BYTES = 282_097
COMPRESSED_SHA256 = "3fe1dbf1a68691692e19a1bc98e3c5da5cab97ded8eb7bf42817cdb02fba57ee"
ALLOWED = frozenset(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._:-")
GOLDENS = {row["index"]: row for row in json.loads(CORPUS.read_bytes())["goldens"]}


def word(source, offset):
    return struct.unpack_from("<Q", source, offset)[0]


def canonical(source):
    if len(source) < 192:
        return False
    schema, mode, count, tag, reason, abstain, selected_len, reserved = struct.unpack_from("<8Q", source)
    if schema != 1 or mode not in (0, 1) or not 1 <= count <= 128:
        return False
    if len(source) != 192 + 144 * count or reserved != 0 or abstain > ONE:
        return False
    if mode == 0 and abstain != 0:
        return False
    if tag == 0:
        if reason != 0 or not 1 <= selected_len <= 128:
            return False
        if any(value not in ALLOWED for value in source[64:64 + selected_len]):
            return False
    elif tag in (1, 2):
        if selected_len != 0 or reason > (3 if tag == 1 else 1):
            return False
    else:
        return False
    if any(source[64 + selected_len:192]):
        return False
    for offset in range(192, len(source), 144):
        length, probability = struct.unpack_from("<2Q", source, offset)
        if not 1 <= length <= 128 or probability > ONE:
            return False
        if any(value not in ALLOWED for value in source[offset + 16:offset + 16 + length]):
            return False
        if any(source[offset + 16 + length:offset + 144]):
            return False
    return True


@dataclass(frozen=True)
class Case:
    frame: bytes

    @property
    def mode(self):
        return word(self.frame, 8)

    @property
    def tag(self):
        return word(self.frame, 24)

    @property
    def rows(self):
        return tuple(self.frame[offset:offset + 144] for offset in range(192, len(self.frame), 144))

    def source(self):
        return self.frame


def cases():
    manifest = json.loads(CORPUS.read_bytes())
    assert manifest["schema"] == "codex.hia.distribution-original-io-capture.v1"
    encoded = INPUTS.read_bytes()
    assert len(encoded) == COMPRESSED_BYTES and hashlib.sha256(encoded).hexdigest() == COMPRESSED_SHA256
    decoder = zlib.decompressobj()
    raw = decoder.decompress(encoded, RAW_BYTES + 1)
    assert decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
    assert len(raw) == RAW_BYTES and hashlib.sha256(raw).hexdigest() == RAW_SHA256
    values = []
    offset = 0
    while offset < len(raw):
        assert offset + 8 <= len(raw)
        length = word(raw, offset)
        offset += 8
        assert 336 <= length <= 18624 and offset + length <= len(raw)
        frame = raw[offset:offset + length]
        assert canonical(frame)
        values.append((f"preserved-original/{len(values)}", Case(frame)))
        offset += length
    assert len(values) == 3501 and len({value.frame for _, value in values}) == 3501
    assert {len(value.rows) for _, value in values} == set(manifest["candidate_counts"])
    assert len(GOLDENS) == 12
    for index, row in GOLDENS.items():
        assert hashlib.sha256(values[index][1].frame).hexdigest() == row["source_sha256"]
        assert len(values[index][1].rows) == row["candidate_count"]
    return values


def malformed_sources():
    """New v2 negatives are derived from the grammar, not claimed as recovered v1 bytes."""
    values = []
    seen = set()

    def add(label, frame):
        frame = bytes(frame)
        assert not canonical(frame), label
        if frame not in seen:
            values.append((label, frame))
            seen.add(frame)

    def set_word(source, offset, value):
        frame = bytearray(source)
        struct.pack_into("<Q", frame, offset, value)
        return frame

    def frame(mode=0, tag=0, reason=0, count=1, length=1):
        selected_len = length if tag == 0 else 0
        header = struct.pack("<8Q", 1, mode, count, tag, reason, 0, selected_len, 0)
        selected = b"a" * selected_len + bytes(128 - selected_len)
        row = struct.pack("<2Q", length, 0) + b"a" * length + bytes(128 - length)
        result = header + selected + row * count
        assert canonical(result)
        return result

    base = frame()
    for length in range(192):
        add(f"truncated-header/{length}", base[:length])
    for length in (192, 193, 199, 200, 207, 208, 209, 255, 256, 327, 328, 335):
        add(f"truncated-row/{length}", base[:length])
    for suffix in (b"\0", bytes(8), bytes(144)):
        add(f"trailing/{len(suffix)}", base + suffix)
    invalid_words = {
        0: (0, 2, U64), 8: (2, ONE, U64), 16: (0, 2, 129, U64),
        24: (3, ONE, U64), 32: (1, 2, U64), 40: (1, ONE, ONE + 1, U64),
        48: (0, 129, U64), 56: (1, ONE, U64),
        192: (0, 129, U64), 200: (ONE + 1, U64),
    }
    for offset, words in invalid_words.items():
        for value in words:
            add(f"word/{offset}/{value}", set_word(base, offset, value))
    for mode in (0, 1):
        for tag, reasons in ((1, (4, U64)), (2, (2, U64))):
            source = frame(mode=mode, tag=tag)
            for reason in reasons:
                add(f"reason/{mode}/{tag}/{reason}", set_word(source, 32, reason))
            add(f"nonselected-length/{mode}/{tag}", set_word(source, 48, 1))
            for position in (64, 191):
                bad = bytearray(source)
                bad[position] = 1
                add(f"nonselected-padding/{mode}/{tag}/{position}", bad)
    counter = frame(mode=1)
    for value in (ONE + 1, U64):
        add(f"counter-abstain/{value}", set_word(counter, 40, value))
    for slot_start, label in ((64, "selected"), (208, "candidate")):
        for value in (0, 9, 10, 32, 47, 64, 91, 96, 123, 127, 128, 255):
            bad = bytearray(base)
            bad[slot_start] = value
            add(f"{label}-grammar/{value}", bad)
        for position in range(1, 128):
            bad = bytearray(base)
            bad[slot_start + position] = 1
            add(f"{label}-padding/{position}", bad)
    maximum = frame(mode=1, count=128, length=128)
    for offset in (192, 192 + 63 * 144, 192 + 127 * 144):
        for value in (0, 129, U64):
            add(f"max-id-length/{offset}/{value}", set_word(maximum, offset, value))
        for value in (ONE + 1, U64):
            add(f"max-probability/{offset}/{value}", set_word(maximum, offset + 8, value))
        for position in (16, 79, 143):
            bad = bytearray(maximum)
            bad[offset + position] = 0
            add(f"max-id-grammar/{offset}/{position}", bad)
    assert len(values) <= 585, "new negatives exceed the original fixed native-call budget"
    return values
