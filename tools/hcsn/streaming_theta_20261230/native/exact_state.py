"""Version 1 immutable Q48 state and bounded, exact little-endian codec.

The SHA-256 trailer detects byte corruption; it is not authentication or an
owner/admission credential. Profile equality binds numerical execution identity.
This module requires only Python's standard library.
"""

from dataclasses import dataclass
import hashlib
import math
import struct

SCALE, MAX_STATE = 1 << 48, 1 << 60
MAX_MODES, MAX_WORDS = 4096, 1_000_000
PROFILE_HEADER = struct.Struct("<8sIHHd32s32s")
MODE_RECORD = struct.Struct("<QddQQ")
STATE_HEADER = struct.Struct("<8sHHIIIIQ")
PROFILE_MAGIC, STATE_MAGIC = b"HQ48PR01", b"HQ48STAT"
MAX_PROFILE_BYTES = PROFILE_HEADER.size + MAX_MODES * MODE_RECORD.size


def coefficient_words(rate, duration):
    if not math.isfinite(rate * duration):
        raise ValueError("nonfinite rate-duration product")
    values = (math.exp(-rate * duration), -math.expm1(-rate * duration) / rate)
    if not all(math.isfinite(v) and 0 <= v <= 1 for v in values):
        raise ValueError("coefficients outside the positive Q48 profile")
    return tuple(round(value * SCALE) for value in values)


def digest_bytes(value):
    if type(value) is not str or len(value) != 64 or value != value.lower():
        raise ValueError("identity must be a canonical SHA-256 hex string")
    try:
        result = bytes.fromhex(value)
    except ValueError as error:
        raise ValueError("invalid identity encoding") from error
    if len(result) != 32:
        raise ValueError("invalid identity length")
    return result


@dataclass(frozen=True, slots=True)
class Q48Profile:
    mode_ids: tuple
    rates: tuple
    weights: tuple
    decay_words: tuple
    gain_words: tuple
    dt: float
    image_sha256: str
    source_sha256: str

    def __post_init__(self):
        arrays = (self.mode_ids, self.rates, self.weights, self.decay_words, self.gain_words)
        if any(type(a) is not tuple for a in arrays):
            raise TypeError("profile arrays must be immutable tuples")
        modes = len(self.mode_ids)
        if not 1 <= modes <= MAX_MODES or any(len(a) != modes for a in arrays):
            raise ValueError("invalid profile mode counts")
        if any(type(v) is not int or not 0 <= v < 1 << 64 for v in self.mode_ids) or len(set(self.mode_ids)) != modes:
            raise ValueError("mode identities must be unique u64 integers")
        if type(self.dt) is not float or not math.isfinite(self.dt) or self.dt <= 0:
            raise ValueError("duration must be finite positive F64")
        if any(type(v) is not float or not math.isfinite(v) for v in (*self.rates, *self.weights)):
            raise ValueError("rates and weights must be finite F64 values")
        if any(v <= 0 for v in self.rates):
            raise ValueError("rates must be positive")
        if any(type(v) is not int or not 0 <= v <= SCALE for v in (*self.decay_words, *self.gain_words)):
            raise ValueError("coefficient words outside Q48 domain")
        if tuple(zip(self.decay_words, self.gain_words)) != tuple(coefficient_words(r, self.dt) for r in self.rates):
            raise ValueError("coefficient/rate/duration identity mismatch")
        digest_bytes(self.image_sha256)
        digest_bytes(self.source_sha256)

    @classmethod
    def create(cls, rates, weights, dt, image_sha256, source_sha256, mode_ids=None):
        if isinstance(dt, bool) or type(dt) not in (int, float):
            raise TypeError("duration must be a Python real scalar")
        if type(rates) not in (tuple, list) or type(weights) not in (tuple, list):
            raise TypeError("bounded rate and weight sequences required")
        if not 1 <= len(rates) <= MAX_MODES or len(weights) != len(rates):
            raise ValueError("profile mode counts outside limits")
        if mode_ids is not None and (type(mode_ids) not in (tuple, list) or len(mode_ids) != len(rates)):
            raise ValueError("mode identity count mismatch")
        rates, weights = tuple(rates), tuple(weights)
        if any(isinstance(v, bool) or type(v) not in (int, float) for v in (*rates, *weights)):
            raise TypeError("rates and weights must contain real scalars")
        rates, weights, dt = tuple(map(float, rates)), tuple(map(float, weights)), float(dt)
        if not math.isfinite(dt) or dt <= 0 or any(not math.isfinite(r) or r <= 0 for r in rates):
            raise ValueError("finite positive rates and duration required")
        pairs = tuple(coefficient_words(r, dt) for r in rates)
        return cls(tuple(range(len(rates))) if mode_ids is None else tuple(mode_ids), rates, weights,
                   tuple(a for a, _ in pairs), tuple(g for _, g in pairs), dt, image_sha256, source_sha256)

    def to_bytes(self):
        result = bytearray(PROFILE_HEADER.pack(PROFILE_MAGIC, len(self.mode_ids), 48, 60, self.dt,
                           digest_bytes(self.image_sha256), digest_bytes(self.source_sha256)))
        for values in zip(self.mode_ids, self.rates, self.weights, self.decay_words, self.gain_words):
            result.extend(MODE_RECORD.pack(*values))
        return bytes(result)

    @property
    def fingerprint(self):
        return hashlib.sha256(self.to_bytes()).hexdigest()


def decode_profile(data):
    if len(data) < PROFILE_HEADER.size:
        raise ValueError("truncated profile")
    magic, modes, fractional, state_bits, dt, image, source = PROFILE_HEADER.unpack_from(data)
    if magic != PROFILE_MAGIC or fractional != 48 or state_bits != 60:
        raise ValueError("unsupported numerical profile")
    if not 1 <= modes <= MAX_MODES or len(data) != PROFILE_HEADER.size + modes * MODE_RECORD.size:
        raise ValueError("profile mode count or length mismatch")
    columns = tuple(zip(*MODE_RECORD.iter_unpack(memoryview(data)[PROFILE_HEADER.size:])))
    return Q48Profile(*columns, dt, image.hex(), source.hex())


@dataclass(frozen=True, slots=True)
class ExactQ48State:
    profile: Q48Profile
    batch: int
    width: int
    words: tuple

    def __post_init__(self):
        if type(self.profile) is not Q48Profile:
            raise TypeError("validated immutable Q48Profile required")
        if any(type(v) is not int or not 1 <= v < 1 << 32 for v in (self.batch, self.width)):
            raise ValueError("positive u32 batch and width required")
        count = self.batch * self.width * len(self.profile.mode_ids)
        if count > MAX_WORDS or type(self.words) is not tuple or len(self.words) != count:
            raise ValueError("state shape, count or immutable-word contract mismatch")
        if any(type(v) is not int or not 0 <= v <= MAX_STATE for v in self.words):
            raise ValueError("state word outside positive Q48 domain")

    @property
    def shape(self):
        return self.batch, self.width, len(self.profile.mode_ids)

    def encode(self):
        profile = self.profile.to_bytes()
        payload = bytearray(STATE_HEADER.pack(STATE_MAGIC, 1, 0, *self.shape, len(profile), len(self.words)))
        payload.extend(profile)
        for word in self.words:
            payload.extend(struct.pack("<Q", word))
        payload.extend(hashlib.sha256(payload).digest())
        return bytes(payload)

    @classmethod
    def decode(cls, data, *, expected_profile=None, expected_shape=None):
        if type(data) is not bytes:
            raise TypeError("immutable checkpoint bytes required")
        if not STATE_HEADER.size + PROFILE_HEADER.size + 32 <= len(data) <= STATE_HEADER.size + MAX_PROFILE_BYTES + 8 * MAX_WORDS + 32:
            raise ValueError("checkpoint byte length outside codec limits")
        magic, version, flags, batch, width, modes, profile_bytes, count = STATE_HEADER.unpack_from(data)
        if magic != STATE_MAGIC or version != 1 or flags != 0:
            raise ValueError("unsupported state codec version or flags")
        if not (batch > 0 and width > 0 and 1 <= modes <= MAX_MODES and 1 <= count <= MAX_WORDS):
            raise ValueError("invalid checkpoint shape or count")
        if count != batch * width * modes or profile_bytes != PROFILE_HEADER.size + modes * MODE_RECORD.size:
            raise ValueError("checkpoint shape/profile/count mismatch")
        if len(data) != STATE_HEADER.size + profile_bytes + 8 * count + 32:
            raise ValueError("checkpoint exact byte length mismatch")
        if hashlib.sha256(memoryview(data)[:-32]).digest() != data[-32:]:
            raise ValueError("checkpoint integrity digest mismatch")
        profile = decode_profile(data[STATE_HEADER.size:STATE_HEADER.size + profile_bytes])
        if expected_profile is not None and (type(expected_profile) is not Q48Profile or
                profile.to_bytes() != expected_profile.to_bytes()):
            raise ValueError("checkpoint profile identity mismatch")
        if expected_shape is not None and (type(expected_shape) is not tuple or
                any(type(v) is not int for v in expected_shape) or expected_shape != (batch, width, modes)):
            raise ValueError("checkpoint expected shape mismatch")
        words = []
        for (word,) in struct.iter_unpack("<Q", memoryview(data)[STATE_HEADER.size + profile_bytes:-32]):
            if word > MAX_STATE:
                raise ValueError("checkpoint word outside positive Q48 domain")
            words.append(word)
        return cls(profile, batch, width, tuple(words))
