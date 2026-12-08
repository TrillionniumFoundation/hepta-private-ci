"""Immutable full input bytes and consumed-history commitments, never authority."""
from dataclasses import dataclass
import hashlib
import json
import re
import struct

import numpy as np


PERIOD_NS = 25_000_000
MAX_BYTES = 64 * 1024 * 1024
MAGIC = b"HEPTA-EVENTS-V1\0"
CHANNELS = ("payload_a", "write_a", "payload_b", "write_b", "query_zero")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(value):
    return hashlib.sha256(value).hexdigest()


def hash_value(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


@dataclass(frozen=True)
class EventStreamV1:
    episode: str
    members: tuple
    frames: int
    payload: bytes

    def __post_init__(self):
        if (not hash_value(self.episode) or type(self.members) is not tuple or
                not 1 <= len(self.members) <= 1024 or len(set(self.members)) != len(self.members) or
                any(not isinstance(m, str) or re.fullmatch("[A-Za-z0-9_.:-]{1,128}", m) is None
                    for m in self.members)):
            raise ValueError("event_episode_or_members")
        if type(self.frames) is not int or not 0 < self.frames <= 1_000_000:
            raise ValueError("event_frame_extent")
        expected = self.frames * len(self.members) * len(CHANNELS) * 8
        if type(self.payload) is not bytes or len(self.payload) != expected or expected > MAX_BYTES:
            raise ValueError("event_full_payload_extent")
        x = self.raw()
        if (not np.isfinite(x).all() or np.any(abs(x[:, :, (0, 2)]) > 1) or
                np.any((x[:, :, (1, 3)] != 0) & (x[:, :, (1, 3)] != 1)) or
                np.any(x[:, :, 4] != 0)):
            raise ValueError("event_payload_domain")

    def identity(self):
        return {"schema": "hepta.population-event-stream.fp64.v1", "episode": self.episode,
                "members": list(self.members), "period_ns": PERIOD_NS, "channels": list(CHANNELS),
                "layout": "time,batch,channel", "dtype": "<f8"}

    def raw(self):
        return np.frombuffer(self.payload, dtype="<f8").reshape(self.frames, len(self.members), 5).transpose(1, 0, 2)

    @classmethod
    def from_array(cls, episode, members, raw):
        if raw.ndim != 3 or raw.dtype != np.dtype("<f8") or raw.shape[0] != len(members) or raw.shape[2] != 5:
            raise ValueError("event_original_array_shape_dtype")
        return cls(episode, tuple(members), raw.shape[1],
                   np.ascontiguousarray(raw.transpose(1, 0, 2), dtype="<f8").tobytes())

    def prefix(self, frames):
        if type(frames) is not int or not 0 <= frames <= self.frames:
            raise ValueError("event_prefix_extent")
        value = hashlib.sha256(b"hepta.event-history.start.v1\0" + canonical(self.identity())).digest()
        width = len(self.members) * 5 * 8
        for index in range(frames):
            value = hashlib.sha256(b"hepta.event-history.frame.v1\0" + value +
                                   struct.pack(">Q", index) + self.payload[index * width:(index + 1) * width]).digest()
        return value.hex()

    def to_bytes(self):
        header = canonical({**self.identity(), "frames": self.frames})
        if len(header) > 256 * 1024:
            raise ValueError("event_header_extent")
        return MAGIC + struct.pack(">Q", len(header)) + header + self.payload

    @classmethod
    def from_bytes(cls, payload, expected_sha256):
        if (type(payload) is not bytes or len(payload) < len(MAGIC) + 8 or
                len(payload) > MAX_BYTES + 256 * 1024 + len(MAGIC) + 8 or
                not payload.startswith(MAGIC) or sha(payload) != expected_sha256):
            raise ValueError("event_file_integrity_or_extent")
        width = struct.unpack(">Q", payload[len(MAGIC):len(MAGIC) + 8])[0]
        start = len(MAGIC) + 8
        if not 0 < width <= 256 * 1024 or start + width > len(payload):
            raise ValueError("event_header_extent")
        header = json.loads(payload[start:start + width])
        if payload[start:start + width] != canonical(header):
            raise ValueError("event_noncanonical_header")
        stream = cls(header["episode"], tuple(header["members"]), header["frames"], payload[start + width:])
        if header != {**stream.identity(), "frames": stream.frames}:
            raise ValueError("event_schema_identity")
        return stream


@dataclass(frozen=True)
class EventHistoryV1:
    checkpoint_sha256: str
    stream_identity_sha256: str
    prefix_sha256: str
    consumed_frames: int

    def __post_init__(self):
        if not all(hash_value(x) for x in (self.checkpoint_sha256, self.stream_identity_sha256, self.prefix_sha256)):
            raise ValueError("history_digest_encoding")
        if type(self.consumed_frames) is not int or not 0 <= self.consumed_frames <= (2 ** 64 - 1) // PERIOD_NS:
            raise ValueError("history_physical_clock_overflow")

    @classmethod
    def bind(cls, checkpoint_sha256, stream, time_ns):
        if type(time_ns) is not int or time_ns < 0 or time_ns % PERIOD_NS:
            raise ValueError("history_clock_boundary")
        frames = time_ns // PERIOD_NS
        return cls(checkpoint_sha256, sha(canonical(stream.identity())), stream.prefix(frames), frames)

    def admit(self, checkpoint_sha256, stream, from_ns, to_ns):
        if self.checkpoint_sha256 != checkpoint_sha256:
            raise ValueError("history_checkpoint_binding")
        if type(from_ns) is not int or from_ns != self.consumed_frames * PERIOD_NS:
            raise ValueError("history_start_clock")
        if type(to_ns) is not int or not from_ns < to_ns <= (2 ** 64 - 1) or to_ns % PERIOD_NS:
            raise ValueError("history_target_clock")
        if to_ns // PERIOD_NS > stream.frames:
            raise ValueError("history_target_extent")
        if self.stream_identity_sha256 != sha(canonical(stream.identity())):
            raise ValueError("history_episode_or_schema_changed")
        if self.prefix_sha256 != stream.prefix(self.consumed_frames):
            raise ValueError("consumed_event_history_changed")

    def record(self):
        return {"schema": "hepta.population-event-history.v1", **self.__dict__}

    @classmethod
    def from_record(cls, record):
        if set(record) != {"schema", "checkpoint_sha256", "stream_identity_sha256", "prefix_sha256", "consumed_frames"} or record["schema"] != "hepta.population-event-history.v1":
            raise ValueError("history_schema")
        return cls(**{k: v for k, v in record.items() if k != "schema"})
