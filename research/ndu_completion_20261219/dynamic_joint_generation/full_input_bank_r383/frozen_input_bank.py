"""Immutable normalized-word input bank; SOURCE_ONLY, no decoder or target access.

This preserves already-normalized binary64 words, not arbitrary pre-normalization
file encodings. Storage recovery is an audit operation, never a generated output.
"""
from dataclasses import dataclass
import hashlib
import json
import math
import struct

WIDTH = 32
SHAPES = {"image": (1, 28, 28), "speech": (1, 4096)}
ELEMENTS = {"image": 784, "speech": 4096}
SCHEMA = "hepta.full-input-word-bank.v1"


def digest(data):
    if type(data) is not bytes:
        raise TypeError("exact immutable bytes required")
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("ascii")


def hex_sha(value):
    return (type(value) is str and len(value) == 64 and
            all(c in "0123456789abcdef" for c in value))


@dataclass(frozen=True)
class InputToken:
    ordinal: int
    coordinate_start: int
    valid_coordinates: int
    original_coordinates: int
    words_le: bytes
    input_sha256: str

    def descriptor(self):
        return dict(ordinal=self.ordinal, coordinate_start=self.coordinate_start,
                    valid_coordinates=self.valid_coordinates,
                    original_coordinates=self.original_coordinates,
                    stored_coordinates=WIDTH, payload_bytes=len(self.words_le),
                    input_sha256=self.input_sha256,
                    words_sha256=digest(self.words_le))


@dataclass(frozen=True)
class FrozenInputBank:
    """Trusted single-threaded API; immutability is not a Python security boundary."""
    kind: str
    valid_length: int
    input_sha256: str
    payload_sha256: str
    payload_le: bytes

    @classmethod
    def from_normalized_words(cls, kind, words_le, valid_length,
                              expected_input_sha256):
        if kind not in ELEMENTS or type(words_le) is not bytes:
            raise TypeError("supported modality and exact immutable input bytes")
        count = ELEMENTS[kind]
        if len(words_le) != 8 * count or not hex_sha(expected_input_sha256):
            raise ValueError("fixed complete normalized-input word contract")
        if type(valid_length) is not int or not 1 <= valid_length <= count:
            raise ValueError("one exact positive valid-coordinate length")
        if kind == "image" and valid_length != count:
            raise ValueError("all 784 image coordinates are valid")
        observed = digest(words_le)
        if observed != expected_input_sha256:
            raise ValueError("normalized-input word identity mismatch")
        for i, (value,) in enumerate(struct.iter_unpack("<d", words_le)):
            if not math.isfinite(value):
                raise ValueError("finite normalized binary64 word required")
            if kind == "image":
                if not 0.0 <= value <= 1.0:
                    raise ValueError("original image normalization domain")
            else:
                if not -1.0 <= value < 1.0:
                    raise ValueError("original PCM normalization domain")
                if i >= valid_length and value != 0.0:
                    raise ValueError("speech invalid suffix must already be numeric zero")
        padding = (-count) % WIDTH
        payload = words_le if not padding else words_le + bytes(8 * padding)
        payload_sha = observed if not padding else digest(payload)
        return cls(kind, valid_length, observed, payload_sha, payload)

    @property
    def original_elements(self):
        return ELEMENTS[self.kind]

    @property
    def stored_tokens(self):
        return len(self.payload_le) // (8 * WIDTH)

    @property
    def required_reads(self):
        return (self.valid_length + WIDTH - 1) // WIDTH

    def token(self, ordinal):
        if type(ordinal) is not int or not 0 <= ordinal < self.required_reads:
            raise ValueError("next valid-coordinate token ordinal required")
        start = ordinal * WIDTH
        words = self.payload_le[8 * start:8 * (start + WIDTH)]
        if len(words) != 8 * WIDTH:
            raise AssertionError("complete 32-coordinate storage token")
        return InputToken(ordinal, start, min(WIDTH, self.valid_length - start),
                          min(WIDTH, self.original_elements - start),
                          words, self.input_sha256)

    def covered_coordinates(self, completed_reads):
        if type(completed_reads) is not int or not 0 <= completed_reads <= self.required_reads:
            raise ValueError("completed read prefix")
        return min(WIDTH * completed_reads, self.valid_length)

    def manifest(self):
        return dict(schema=SCHEMA, kind=self.kind, shape=list(SHAPES[self.kind]),
                    source_representation="normalized IEEE binary64 little-endian words",
                    input_sha256=self.input_sha256,
                    payload_sha256=self.payload_sha256,
                    original_elements=self.original_elements,
                    original_bytes=8 * self.original_elements,
                    valid_length=self.valid_length, token_width=WIDTH,
                    stored_tokens=self.stored_tokens,
                    required_reads=self.required_reads,
                    payload_bytes=len(self.payload_le),
                    appended_zero_words=self.stored_tokens * WIDTH - self.original_elements,
                    coordinate_order="row-major input order",
                    image_coordinate_map="flat_index = 28 * row + column",
                    speech_coordinate_map="flat_index = sample_index",
                    stored_speech_suffix_numeric_zero=True if self.kind == "speech" else None)

    def recover_original_words_for_storage_audit(self):
        """Exact stored input bytes; MUST NOT be used as a decoder reconstruction."""
        return self.payload_le[:8 * self.original_elements]

    @staticmethod
    def construction_work(kind):
        if kind not in ELEMENTS:
            raise ValueError("fixed modality")
        count = ELEMENTS[kind]
        padding_bytes = 8 * ((-count) % WIDTH)
        payload_bytes = 8 * count + padding_bytes
        return dict(validated_input_words=count,
                    # Input Tensor -> immutable original bytes is charged by caller.
                    copied_bytes=0 if not padding_bytes else payload_bytes + padding_bytes,
                    integrity_read_bytes=8 * count + (payload_bytes if padding_bytes else 0),
                    retained_payload_bytes=payload_bytes)
