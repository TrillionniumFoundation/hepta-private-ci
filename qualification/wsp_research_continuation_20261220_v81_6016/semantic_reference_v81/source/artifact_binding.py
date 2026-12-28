"""Byte-bound parent inputs and one narrow F32 sidecar format. No publication."""
from dataclasses import dataclass, field
import hashlib
import json
import os
import stat
import struct
import zlib
from exact_words import decode_word, need
from semantic_taps import parse_json

PARENT_MODEL = (162023, "90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff")
PARENT_SOURCES = {
    "joint_deploy.py": (4445, "c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26"),
    "joint_task.py": (12845, "51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5"),
    "legacy_task.py": (12163, "d8e88364932bb344e4df811f40163550e9c198b8e34778b5664c72367f4bde06"),
}

def digest(raw):
    need(type(raw) is bytes, "immutable byte input")
    return hashlib.sha256(raw).hexdigest()

@dataclass(frozen=True)
class Pin:
    size: int
    sha256: str

    def __post_init__(self):
        need(type(self.size) is int and 0 <= self.size <= 64 << 20, "finite pinned extent")
        need(type(self.sha256) is str and len(self.sha256) == 64
             and set(self.sha256) <= set("0123456789abcdef"), "canonical SHA identity")

    def verify(self, raw):
        need(type(raw) is bytes and len(raw) == self.size and digest(raw) == self.sha256,
             "whole input identity mismatch")
        return raw

def pin(raw):
    return Pin(len(raw), digest(raw))

def read_pinned(path, expected, cap):
    need(type(path) is str and os.path.isabs(path) and type(expected) is Pin
         and type(cap) is int and expected.size <= cap <= 64 << 20, "bounded absolute input")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size == expected.size, "ordinary exact-size input")
        pieces, remaining = [], expected.size
        while remaining:
            part = os.read(fd, min(remaining, 65536))
            need(bool(part), "complete input read")
            pieces.append(part); remaining -= len(part)
        need(not os.read(fd, 1), "input did not grow")
        after = os.fstat(fd)
        need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "stable input inode")
        return expected.verify(b"".join(pieces))
    finally:
        os.close(fd)

def read_current_source(path):
    """A bounded source read, subsequently bound by the aggregate program SHA."""
    need(type(path) is str and os.path.isabs(path), "absolute reference source")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= 1 << 16,
             "ordinary bounded reference source")
        remaining, parts = before.st_size, []
        while remaining:
            value = os.read(fd, min(remaining, 65536))
            need(bool(value), "complete source bytes")
            parts.append(value); remaining -= len(value)
        need(not os.read(fd, 1), "reference source did not grow")
        after = os.fstat(fd)
        need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "stable source read")
        return b"".join(parts)
    finally:
        os.close(fd)

def one_gzip(raw, cap):
    need(type(raw) is bytes and raw[:3] == b"\x1f\x8b\x08" and len(raw) >= 18,
         "gzip original")
    dec = zlib.decompressobj(16+zlib.MAX_WBITS)
    body = dec.decompress(raw, cap+1)
    need(len(body) <= cap and dec.eof and not dec.unused_data and not dec.unconsumed_tail,
         "one bounded complete gzip stream")
    need(len(body) == struct.unpack("<I", raw[-4:])[0], "complete original gzip extent")
    return body

def parent_source_digest(sources):
    description = [{"name": name, "bytes": len(raw), "sha256": digest(raw)}
                   for name, raw in sorted(sources)]
    return digest(json.dumps(description, sort_keys=True, separators=(",", ":")).encode())

@dataclass(frozen=True)
class ParentBundle:
    model_gzip: bytes
    sources: tuple

    def __post_init__(self):
        Pin(*PARENT_MODEL).verify(self.model_gzip)
        need(type(self.sources) is tuple and len(self.sources) == 3,
             "three exact parent source originals")
        need([x[0] for x in self.sources] == sorted(PARENT_SOURCES), "canonical source order")
        for name, raw in self.sources:
            Pin(*PARENT_SOURCES[name]).verify(raw)

    @property
    def source_sha256(self):
        return parent_source_digest(self.sources)

def load_parent(spec):
    need(type(spec) is dict and set(spec) == {"model", "sources"}, "parent source specification")
    need(set(spec["sources"]) == set(PARENT_SOURCES), "complete parent source paths")
    model = read_pinned(spec["model"], Pin(*PARENT_MODEL), 1 << 20)
    sources = tuple((name, read_pinned(spec["sources"][name], Pin(*PARENT_SOURCES[name]), 1 << 16))
                    for name in sorted(PARENT_SOURCES))
    return ParentBundle(model, sources)

@dataclass(frozen=True)
class SidecarBinding:
    parent_sha256: str
    parent_source_sha256: str
    reference_program_sha256: str

    def metadata(self):
        for value in (self.parent_sha256, self.parent_source_sha256, self.reference_program_sha256):
            Pin(0, value)
        return {"schema": "q147-semantic-q12-sidecar-v1", "parent_encoding": "gzip-json",
                "parent_sha256": self.parent_sha256,
                "parent_source_sha256": self.parent_source_sha256,
                "reference_program_sha256": self.reference_program_sha256}

@dataclass(frozen=True)
class Sidecar:
    raw: bytes
    artifact_pin: Pin
    binding: SidecarBinding
    words: tuple = field(init=False)

    def __post_init__(self):
        need(type(self.artifact_pin) is Pin and type(self.binding) is SidecarBinding,
             "sidecar identities")
        words = _decode_sidecar(self.raw, self.artifact_pin, self.binding)
        for word in words:
            decode_word(word, 32)
        need(words[7] == words[8] == 0, "structurally zero slots must be positive zero")
        object.__setattr__(self, "words", words)

    def coefficients(self):
        return tuple(decode_word(word, 32) for word in self.words)

def _decode_sidecar(raw, expected, binding):
    need(type(expected) is Pin and type(binding) is SidecarBinding, "explicit frozen identities")
    expected.verify(raw)
    need(8+2+40 <= len(raw) <= 8+4096+40, "bounded narrow safetensors-compatible sidecar")
    size = struct.unpack_from("<Q", raw)[0]
    need(2 <= size <= 4096 and len(raw) == 8+size+40, "exact header and payload extent")
    header = parse_json(raw[8:8+size])
    need(type(header) is dict and set(header) == {"__metadata__", "semantic.q12"},
         "one tensor and explicit metadata")
    need(header["__metadata__"] == binding.metadata(), "parent/source/program binding")
    tensor = header["semantic.q12"]
    need(type(tensor) is dict and set(tensor) == {"dtype", "shape", "data_offsets"}
         and tensor["dtype"] == "F32", "fixed tensor schema")
    need(type(tensor["shape"]) is list and len(tensor["shape"]) == 2
         and all(type(x) is int for x in tensor["shape"]) and tensor["shape"] == [2, 5],
         "fixed two-by-five tensor")
    need(type(tensor["data_offsets"]) is list and len(tensor["data_offsets"]) == 2
         and all(type(x) is int for x in tensor["data_offsets"])
         and tensor["data_offsets"] == [0, 40], "fixed complete payload")
    return struct.unpack("<10I", raw[8+size:])

def load_sidecar(raw, expected, binding):
    return Sidecar(raw, expected, binding)
