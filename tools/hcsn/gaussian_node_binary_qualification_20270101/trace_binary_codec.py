"""Versioned, lossless binary trace codec. This module grants no owner authority."""
import hashlib
import io
import struct
from dataclasses import dataclass

MAGIC = b"HPTGTR01"
DONE = b"HGTRDONE"
FRAME_MAGIC = b"HGF1"
VERSION = 1
TRACE_CAP = 26 * 1024**2
MAX_FRAMES = 1560
MAX_SLOTS = 8320
MAX_TOTAL_SLOTS = 3895344
META_CAP = 2016
HEADER = struct.Struct("<8sIIQ")
FRAME_HEADER = struct.Struct("<4sBBHIIII")
FOOTER = struct.Struct("<8sIQ32s")


class CodecError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise CodecError(message)


def integer(value, low, high, label):
    require(type(value) is int and low <= value <= high, label)


@dataclass(frozen=True)
class Frame:
    words: tuple
    metadata: bytes
    sparse: bool


def checked_frame(frame):
    require(type(frame) is Frame, "Frame required")
    require(type(frame.words) is tuple, "owned word tuple required")
    integer(len(frame.words), 1, MAX_SLOTS, "slot count")
    require(type(frame.metadata) is bytes and len(frame.metadata) <= META_CAP, "metadata bound")
    require(type(frame.sparse) is bool, "encoding flag")
    for word in frame.words:
        integer(word, 0, (1 << 64) - 1, "unsigned 64-bit word")


def encode_frame(frame):
    checked_frame(frame)
    n = len(frame.words)
    if frame.sparse:
        mask = bytearray((n + 7) // 8)
        stored = []
        for index, word in enumerate(frame.words):
            # Only the exact positive-zero word is omitted. Negative zero and
            # every NaN payload, infinity, subnormal and other word are retained.
            if word != 0:
                mask[index // 8] |= 1 << (index % 8)
                stored.append(word)
        mask = bytes(mask)
    else:
        mask, stored = b"", frame.words
    header = FRAME_HEADER.pack(FRAME_MAGIC, VERSION, int(frame.sparse), 0,
                               n, len(stored), len(frame.metadata), len(mask))
    payload = frame.metadata + mask + struct.pack("<" + str(len(stored)) + "Q", *stored)
    return header + payload + hashlib.sha256(header + payload).digest()


def decode_frame(raw):
    require(type(raw) is bytes, "frame bytes required")
    require(len(raw) >= FRAME_HEADER.size + 32, "truncated frame")
    magic, version, sparse, reserved, n, stored_n, meta_n, mask_n = FRAME_HEADER.unpack_from(raw)
    require(magic == FRAME_MAGIC and version == VERSION and reserved == 0, "frame header")
    integer(sparse, 0, 1, "encoding")
    integer(n, 1, MAX_SLOTS, "slot count")
    integer(stored_n, 0, n, "stored word count")
    integer(meta_n, 0, META_CAP, "metadata bound")
    require(mask_n == ((n + 7) // 8 if sparse else 0), "mask length")
    require(sparse or stored_n == n, "dense word count")
    total = FRAME_HEADER.size + meta_n + mask_n + 8 * stored_n + 32
    require(len(raw) == total, "truncated or trailing frame bytes")
    require(hashlib.sha256(raw[:-32]).digest() == raw[-32:], "frame digest")
    pos = FRAME_HEADER.size
    metadata = raw[pos:pos + meta_n]
    pos += meta_n
    mask = raw[pos:pos + mask_n]
    pos += mask_n
    stored = struct.unpack_from("<" + str(stored_n) + "Q", raw, pos)
    if sparse:
        if n % 8:
            require(mask[-1] >> (n % 8) == 0, "noncanonical unused mask bits")
        require(sum(byte.bit_count() for byte in mask) == stored_n, "mask population")
        require(all(word != 0 for word in stored), "noncanonical stored positive zero")
        words = []
        iterator = iter(stored)
        for index in range(n):
            words.append(next(iterator) if mask[index // 8] & (1 << (index % 8)) else 0)
        words = tuple(words)
    else:
        words = stored
    return Frame(words, metadata, bool(sparse))


class TraceWriter:
    """One data stream. Caller owns/fsyncs its file; this is not a journal commit."""
    def __init__(self, file, frame_count, total_slots):
        integer(frame_count, 0, MAX_FRAMES, "declared frame count")
        integer(total_slots, 0, MAX_TOTAL_SLOTS, "declared total slots")
        self.file, self.expected_frames, self.expected_slots = file, frame_count, total_slots
        self.frames = self.slots = self.frame_bytes = 0
        self.closed = False
        self.digest = hashlib.sha256()
        header = HEADER.pack(MAGIC, VERSION, frame_count, total_slots)
        self._write(header)
        self.digest.update(header)

    def _write(self, raw):
        require(self.file.write(raw) == len(raw), "short output write")

    def append(self, frame):
        require(not self.closed and self.frames < self.expected_frames, "unexpected extra frame")
        checked_frame(frame)
        require(self.slots + len(frame.words) <= self.expected_slots, "extra slots")
        raw = encode_frame(frame)
        require(HEADER.size + self.frame_bytes + len(raw) + FOOTER.size <= TRACE_CAP, "trace byte cap")
        self._write(raw)
        self.digest.update(raw)
        self.frames += 1
        self.slots += len(frame.words)
        self.frame_bytes += len(raw)

    def finish(self):
        require(not self.closed, "trace already closed")
        require(self.frames == self.expected_frames and self.slots == self.expected_slots,
                "incomplete declared trace")
        footer = FOOTER.pack(DONE, self.frames, self.frame_bytes, self.digest.digest())
        self._write(footer)
        self.closed = True
        return HEADER.size + self.frame_bytes + FOOTER.size


def iter_trace(raw):
    """Fully consume to validate every frame. A digest is an integrity check, not provenance."""
    require(type(raw) is bytes and HEADER.size + FOOTER.size <= len(raw) <= TRACE_CAP,
            "bounded complete trace bytes")
    magic, version, frames, slots = HEADER.unpack_from(raw)
    require(magic == MAGIC and version == VERSION, "trace header")
    integer(frames, 0, MAX_FRAMES, "declared frame count")
    integer(slots, 0, MAX_TOTAL_SLOTS, "declared total slots")
    done, footer_frames, frame_bytes, digest = FOOTER.unpack_from(raw, len(raw) - FOOTER.size)
    require(done == DONE and footer_frames == frames, "complete footer")
    require(frame_bytes == len(raw) - HEADER.size - FOOTER.size, "frame byte total")
    require(hashlib.sha256(raw[:-FOOTER.size]).digest() == digest, "stream digest")
    pos, actual_slots = HEADER.size, 0
    end = len(raw) - FOOTER.size
    for _ in range(frames):
        require(pos + FRAME_HEADER.size + 32 <= end, "truncated frame prefix")
        fields = FRAME_HEADER.unpack_from(raw, pos)
        n, stored_n, meta_n, mask_n = fields[4:]
        integer(n, 1, MAX_SLOTS, "slot count")
        integer(stored_n, 0, n, "stored words")
        integer(meta_n, 0, META_CAP, "metadata bound")
        require(mask_n <= (MAX_SLOTS + 7) // 8, "mask bound")
        length = FRAME_HEADER.size + meta_n + mask_n + 8 * stored_n + 32
        require(pos + length <= end, "truncated frame body")
        frame = decode_frame(raw[pos:pos + length])
        actual_slots += len(frame.words)
        require(actual_slots <= slots, "too many decoded slots")
        pos += length
        yield frame
    require(pos == end and actual_slots == slots, "trailing frames or wrong slot total")


def encode_trace(frames):
    """Convenience for a bounded in-memory tuple; use TraceWriter for long streams."""
    require(type(frames) is tuple, "owned frame tuple required")
    output = io.BytesIO()
    writer = TraceWriter(output, len(frames), sum(len(f.words) for f in frames))
    for frame in frames:
        writer.append(frame)
    writer.finish()
    return output.getvalue()


def fixed_panel_bound():
    cursors = range(65)
    direct_slots = [2 if t == 0 else 2 * t * (t + 1) for t in cursors]
    direct_nonzero = [2 if t == 0 else t * (t - 1) + 2 for t in cursors]
    masks = 12 * sum((n + 7) // 8 for n in direct_slots)
    node_words = 12 * 65 * 2178
    direct_words = 12 * sum(direct_nonzero)
    values = 8 * (node_words + direct_words)
    overhead = 1560 * (META_CAP + FRAME_HEADER.size + 32) + HEADER.size + FOOTER.size
    return {"frames": 1560, "direct_frames": 780, "gaussian_frames": 780,
            "dense_original_slots": node_words + 12 * sum(direct_slots),
            "gaussian_words": node_words, "direct_nonzero_word_bound": direct_words,
            "mask_bytes": masks, "value_bytes": values, "header_and_metadata_bound": overhead,
            "trace_bound_bytes": values + masks + overhead, "trace_cap_bytes": TRACE_CAP}
