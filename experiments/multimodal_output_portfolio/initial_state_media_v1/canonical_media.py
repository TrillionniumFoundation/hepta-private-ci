"""Bounded wire-to-raw conversion for the unchanged NeuralMedia codecs.

This module does not execute a model, pay an Episode account, or issue an ACK.
The caller retains every original wire value, including rejected values.
"""
from dataclasses import dataclass
import hashlib
import struct

CANONICAL_ORDER = ("text", "image", "audio", "video")
OWNER_ORDER = ("text", "audio", "image", "video")
WIRE_CAP = 32768
RAW_LENGTHS = {"image": 3072, "audio": 32000, "video": 12288}
LAYOUTS = {
    "text": (("kind", "Utf8"),),
    "image": (("kind", "Rgb8"), ("width", 32), ("height", 32)),
    "audio": (("kind", "PcmS16Le"), ("rate_hz", 16000),
              ("channels", 1), ("frames", 16000)),
    "video": (("kind", "VideoRgb8"), ("width", 32), ("height", 32),
              ("frames", 4), ("fps_numerator", 4), ("fps_denominator", 1)),
}


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


@dataclass(frozen=True)
class CanonicalRecord:
    modality: str
    wire: bytes
    raw: bytes | None
    status: str
    error: str | None

    def manifest(self):
        return {"modality": self.modality, "status": self.status,
                "error": self.error, "wire": pin(self.wire),
                "raw": None if self.raw is None else pin(self.raw),
                "layout": dict(LAYOUTS[self.modality]),
                "transform": "original-bounded-codec-to-canonical-raw-v1"}


def canonicalize(modality, wire, codec):
    """Convert one bounded original wire, preserving bytes on every parse failure.

    Type/size violations are caller contract errors before decoder entry; the
    original caller must retain its input. Within the admitted wire cap, this
    function returns a rejection record rather than repairing or dropping data.
    """
    if type(modality) is not str or modality not in CANONICAL_ORDER:
        raise ValueError("named canonical modality required")
    if type(wire) is not bytes or len(wire) > WIRE_CAP:
        raise ValueError("caller retains unadmitted wire; bounded bytes required")
    mode = CANONICAL_ORDER.index(modality)
    try:
        valid, values, reason = codec.decode(mode, wire)
        if not valid:
            return CanonicalRecord(modality, wire, None, "REJECTED_CODEC", str(reason))
        if modality == "text":
            raw = bytes(values)
            if raw != wire:
                raise ValueError("text decode changed original wire")
            if not raw:
                return CanonicalRecord(modality, wire, raw,
                                       "REJECTED_EMPTY_UTF8", "owner requires nonempty UTF-8")
            raw.decode("utf-8", "strict")
            if len(raw) > 63:
                raise ValueError("text exceeds declared EOS contract")
        elif modality == "audio":
            if len(values) != 16000 or any(type(x) is not int or not -32768 <= x <= 32767
                                          for x in values):
                raise ValueError("decoded PCM shape or range")
            raw = struct.pack("<16000h", *values)
        else:
            if len(values) != RAW_LENGTHS[modality] or any(type(x) is not int or not 0 <= x <= 255
                                                         for x in values):
                raise ValueError("decoded RGB shape or range")
            raw = bytes(values)
        if modality != "text" and len(raw) != RAW_LENGTHS[modality]:
            raise ValueError("canonical byte extent")
        return CanonicalRecord(modality, wire, raw, "READY", None)
    except Exception as error:
        return CanonicalRecord(modality, wire, None, "REJECTED_PARSE",
                               type(error).__name__ + ": " + str(error))


def canonicalize_batch(wires, codec):
    if type(wires) is not dict or set(wires) != set(CANONICAL_ORDER):
        raise ValueError("exact four named wire slots required")
    # Validate the outer input before any decoder entry. A valid returned batch
    # contains every original wire even when an earlier slot is rejected.
    if any(type(wires[m]) is not bytes or len(wires[m]) > WIRE_CAP for m in CANONICAL_ORDER):
        raise ValueError("caller retains original batch; one slot exceeds contract")
    return tuple(canonicalize(m, wires[m], codec) for m in CANONICAL_ORDER)


def owner_payloads(records):
    if type(records) is not tuple or len(records) != 4:
        raise ValueError("complete retained canonical batch required")
    if tuple(r.modality for r in records) != CANONICAL_ORDER:
        raise ValueError("canonical record order")
    if any(r.status != "READY" or r.raw is None for r in records):
        raise ValueError("rejected batch cannot be admitted to output owner")
    named = {r.modality: r.raw for r in records}
    return tuple(named[m] for m in OWNER_ORDER)
