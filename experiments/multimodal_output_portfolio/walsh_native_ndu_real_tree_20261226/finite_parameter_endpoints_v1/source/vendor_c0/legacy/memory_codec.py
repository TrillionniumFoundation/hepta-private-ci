"""Input-only repair geometry and exact visible sample composition.

This finite profile keeps UTF-8 visible bytes, RGB8 samples and PCM16 words.
It does not infer missing positions, output length or vocabulary from a target.
"""
from dataclasses import dataclass
import hashlib
import math
import struct
import zlib

import neural_media_codecs as codec

PROFILE = "natural-input-memory-ascii-rgb8-pcm16-v1"
ASCII = tuple(range(33, 127))


@dataclass(frozen=True)
class Memory:
    mode: int
    raw: bytes
    values: tuple
    missing: tuple
    sha256: str

    @property
    def visible_count(self):
        return len(self.values) - len(self.missing)


def admit(mode, raw):
    """Admit one damaged input; this API deliberately has no target argument."""
    valid, values, _ = codec.decode(mode, raw)
    codec.need(valid, "Valid observed payload required")
    if mode == 0:
        offset, missing = 0, []
        for position, character in enumerate(raw.decode("utf-8", "strict")):
            piece = character.encode("utf-8")
            if position % 2 and not character.isspace():
                codec.need(character == "_", "Odd nonspace damaged character must be underscore")
                missing.append(offset)
            offset += len(piece)
        codec.need(offset == len(raw) <= 63, "Observed byte length, never target length")
    elif mode == 1:
        missing = [96*y + 3*x + channel for y in range(8, 24)
                   for x in range(8, 24) for channel in range(3)]
    elif mode == 2:
        missing = list(range(4000, 12000))
    else:
        missing = list(range(3072, 3*3072))
    if mode:
        filler = 0 if mode == 2 else 128
        codec.need(all(values[i] == filler for i in missing), "Fixed observed damage filler")
    return Memory(mode, raw, tuple(values), tuple(missing), hashlib.sha256(raw).hexdigest())


def serialize_integers(mode, values):
    """Canonical serialization without a lossy PCM integer/float round trip."""
    codec.need(type(values) is tuple and all(type(v) is int for v in values), "Integer samples")
    if mode == 0:
        codec.need(len(values) <= 63 and all(0 <= v <= 255 for v in values), "Text byte range")
        raw = bytes(values)
        raw.decode("utf-8", "strict")
    elif mode == 2:
        codec.need(len(values) == 16000 and all(-32768 <= v <= 32767 for v in values), "PCM16 domain")
        pcm = struct.pack("<16000h", *values)
        fmt = struct.pack("<HHIIHH", 1, 1, 16000, 32000, 2, 16)
        raw = codec.chunk(b"RIFF", b"WAVE" + codec.chunk(b"fmt ", fmt) + codec.chunk(b"data", pcm))
    else:
        codec.need(mode in (1, 3) and len(values) == codec.LENGTHS[mode]
                   and all(0 <= v <= 255 for v in values), "RGB8 domain")
        rgb = bytes(values)
        if mode == 1:
            scan = b"".join(b"\0" + rgb[96*y:96*(y+1)] for y in range(32))
            header = struct.pack(">IIBBBBB", 32, 32, 8, 2, 0, 0, 0)
            raw = (b"\x89PNG\r\n\x1a\n" + codec.png_chunk(b"IHDR", header)
                   + codec.png_chunk(b"IDAT", zlib.compress(scan, 0)) + codec.png_chunk(b"IEND", b""))
        else:
            frames = [rgb[3072*i:3072*(i+1)] for i in range(4)]
            bgr = [bytes(f[(31-y)*96+x*3+c] for y in range(32)
                         for x in range(32) for c in (2, 1, 0)) for f in frames]
            movie = codec.chunk(b"LIST", b"movi" + b"".join(codec.chunk(b"00db", f) for f in bgr))
            raw = codec.chunk(b"RIFF", b"AVI " + codec.avi_header() + movie
                              + codec.chunk(b"idx1", codec.avi_index()))
    codec.need(len(raw) <= codec.PAYLOAD_CAP, "Original payload cap")
    return raw


def compose(memory, head):
    """Use only missing head entries; still charge the complete original head."""
    codec.need(type(memory) is Memory, "Explicit immutable input memory")
    values = list(memory.values)
    if memory.mode == 0:
        codec.need(tuple(head.shape) == (64, 257), "Original text head shape")
        for offset in memory.missing:
            logits = head[offset, 33:127].detach().tolist()
            codec.need(all(math.isfinite(v) for v in logits), "Finite text logits")
            values[offset] = 33 + max(range(94), key=lambda i: logits[i])
    else:
        codec.need(tuple(head.shape) == (codec.LENGTHS[memory.mode],), "Original numeric head shape")
        for offset in memory.missing:
            value = float(head[offset])
            codec.need(math.isfinite(value) and -1 <= value <= 1, "Bounded generated sample")
            values[offset] = int(round(32767*value if memory.mode == 2 else 127.5*(value+1)))
    raw = serialize_integers(memory.mode, tuple(values))
    decoded = codec.decode(memory.mode, raw)
    assert_visible(memory, decoded)
    return raw, decoded


def assert_visible(memory, decoded):
    codec.need(decoded[0] and len(decoded[1]) == len(memory.values), "Complete repaired extent")
    hidden = frozenset(memory.missing)
    codec.need(all(decoded[1][i] == value for i, value in enumerate(memory.values)
                   if i not in hidden), "Visible byte/sample words changed")


def reward_corruption_check(memories, targets):
    """Post-generation reward admission only; never returns a control mask."""
    codec.need(len(memories) == len(targets) == 4 and all(t[0] for t in targets), "Four valid targets")
    original = bytes(targets[0][1]).decode("utf-8", "strict")
    damaged = "".join(c if c.isspace() or i % 2 == 0 else "_" for i, c in enumerate(original))
    codec.need(damaged.encode("utf-8") == memories[0].raw, "Original text corruption contract")
    for memory, target in zip(memories[1:], targets[1:]):
        values = list(target[1])
        codec.need(len(values) == len(memory.values), "Original numeric target extent")
        for i in memory.missing:
            values[i] = 0 if memory.mode == 2 else 128
        codec.need(tuple(values) == memory.values, "Original numeric corruption contract")
