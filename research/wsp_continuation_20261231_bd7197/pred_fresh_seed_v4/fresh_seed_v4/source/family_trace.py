"""New family-sized stream envelope; frozen frame codec remains byte-identical."""
import hashlib
import math
import os
from pathlib import Path
import struct

from diagnostic_contract import FAMILY_TRACE_CAP, canonical, loads, require

MAGIC, DONE, VERSION = b"HPTNSD01", b"HNSDDONE", 1
HEADER = struct.Struct("<8sIIQ")
FRAME_HEADER = struct.Struct("<4sBBHIIII")
FOOTER = struct.Struct("<8sIQ32s")
FRAMES, SLOTS, META_CAP = 4160, 10387584, 2016


def method_order(flow, cursor):
    return ("gaussian", "direct") if cursor == 0 or (flow+cursor) % 2 == 0 else ("direct", "gaussian")


class FamilyTraceWriter:
    def __init__(self, path, frame_codec):
        self.path, self.codec = Path(path), frame_codec
        self.stream = self.path.open("xb")
        self.frames = self.slots = self.frame_bytes = 0
        self.finished = False
        header = HEADER.pack(MAGIC, VERSION, FRAMES, SLOTS)
        self.digest = hashlib.sha256(header)
        self.logical_digest = hashlib.sha256(b"hepta.new-seed.raw-state-bits.v1")
        require(self.stream.write(header) == len(header), "short trace header write")

    def append(self, flow, method, state):
        require(not self.finished and self.frames < FRAMES, "unexpected trace frame")
        require(type(flow) is int and 0 <= flow < 64, "flow identity")
        require(method in ("gaussian", "direct"), "trace method")
        require(type(state.cursor) is int and 0 <= state.cursor <= 64, "state cursor")
        metadata = canonical(dict(flow=flow, method=method, cursor=state.cursor,
                                  model_id=state.model_id))
        values = state.masses
        require(type(values) is tuple and all(type(x) is float and math.isfinite(x) for x in values),
                "whole finite frozen state required")
        words = struct.unpack("<"+str(len(values))+"Q",
                              struct.pack("<"+str(len(values))+"d", *values))
        self.logical_digest.update(struct.pack("<II", len(metadata), len(words)))
        self.logical_digest.update(metadata)
        self.logical_digest.update(struct.pack("<"+str(len(words))+"Q", *words))
        frame = self.codec.Frame(words, metadata, method == "direct")
        raw = self.codec.encode_frame(frame)
        require(HEADER.size+self.frame_bytes+len(raw)+FOOTER.size <= FAMILY_TRACE_CAP,
                "family trace cap")
        require(self.stream.write(raw) == len(raw), "short trace frame write")
        self.digest.update(raw)
        self.frames += 1
        self.slots += len(values)
        self.frame_bytes += len(raw)

    def finish(self):
        require((self.frames, self.slots) == (FRAMES, SLOTS), "incomplete whole family")
        require(not self.finished, "duplicate finish")
        footer = FOOTER.pack(DONE, self.frames, self.frame_bytes, self.digest.digest())
        require(self.stream.write(footer) == len(footer), "short footer write")
        self.stream.flush()
        os.fsync(self.stream.fileno())
        self.stream.close()
        self.finished = True
        return dict(frames=self.frames, slots=self.slots, bytes=self.path.stat().st_size,
                    original_state_bits_sha256=self.logical_digest.hexdigest())

    def close_partial(self):
        # No footer is fabricated after failure.
        if not self.stream.closed:
            self.stream.flush()
            os.fsync(self.stream.fileno())
            self.stream.close()


def read_exact(stream, size):
    raw = stream.read(size)
    require(len(raw) == size, "truncated trace")
    return raw


def independent_frames(path):
    """Independent struct reader; does not call the frozen codec's decoder."""
    path = Path(path)
    require(path.is_file() and 76 <= path.stat().st_size <= FAMILY_TRACE_CAP,
            "complete bounded family trace")
    with path.open("rb") as stream:
        raw = read_exact(stream, HEADER.size)
        require(HEADER.unpack(raw) == (MAGIC, VERSION, FRAMES, SLOTS), "stream declaration")
        digest = hashlib.sha256(raw)
        slots = frame_bytes = 0
        for ordinal in range(FRAMES):
            prefix = read_exact(stream, FRAME_HEADER.size)
            magic, version, sparse, reserved, n, kept, meta_n, mask_n = FRAME_HEADER.unpack(prefix)
            require((magic, version, reserved) == (b"HGF1", 1, 0), "frame version")
            require(type(sparse) is int and sparse in (0, 1) and 1 <= n <= 8320,
                    "frame shape")
            require(0 <= kept <= n and meta_n <= META_CAP, "frame bound")
            require(mask_n == ((n+7)//8 if sparse else 0), "mask size")
            require(sparse or kept == n, "dense word count")
            payload = read_exact(stream, meta_n+mask_n+8*kept)
            check = read_exact(stream, 32)
            require(hashlib.sha256(prefix+payload).digest() == check, "frame checksum")
            digest.update(prefix+payload+check)
            metadata = loads(payload[:meta_n])
            mask = payload[meta_n:meta_n+mask_n]
            stored = struct.unpack_from("<"+str(kept)+"Q", payload, meta_n+mask_n)
            if sparse:
                require(sum(x.bit_count() for x in mask) == kept, "mask population")
                require(n % 8 == 0 or mask[-1] >> (n % 8) == 0, "unused mask bits")
                require(all(x != 0 for x in stored), "stored positive zero is not canonical")
                values, pointer = [], 0
                for index in range(n):
                    present = mask[index//8] & (1 << (index % 8))
                    values.append(stored[pointer] if present else 0)
                    pointer += int(bool(present))
                words = tuple(values)
            else:
                words = stored
            masses = struct.unpack("<"+str(n)+"d", struct.pack("<"+str(n)+"Q", *words))
            require(all(math.isfinite(x) and x >= 0 for x in masses), "finite nonnegative mass")
            require(abs(math.fsum(masses)-1) <= 1e-12, "saved normalization")
            slots += n
            frame_bytes += FRAME_HEADER.size+len(payload)+32
            yield ordinal, metadata, masses, bool(sparse), words
        footer = FOOTER.unpack(read_exact(stream, FOOTER.size))
        require(footer == (DONE, FRAMES, frame_bytes, digest.digest()), "complete stream footer")
        require(slots == SLOTS and stream.read(1) == b"", "slot total or trailing bytes")
