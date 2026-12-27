"""Exact represented-F32 admission and a local immutable-state transaction.

The candidate norm is checked in integer units of 2**-149, including every
normal and subnormal F32 word. No approximate norm, projection or repair is
used. The ByteModel below is a bounded local qualification adapter; it neither
loads Qwen nor claims HeptaRuntime native publication or production adoption.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math
import struct
import threading


LABELS = ("gate", "up", "down")
WIDTH = 896
WORDS = 3 * WIDTH
BYTE_LENGTH = WORDS * 4
NORM_DENOMINATOR = 1 << 298
COORDINATE_UNITS_LIMIT = 1 << 147  # (1/4) / 2**-149
SQUARED_UNITS_LIMIT = 1 << 300     # 4 / 2**-298
LOCAL_STATE_BYTES_MAX = 64 * 1024 * 1024


class CandidateRejected(ValueError):
    def __init__(self, code, detail):
        super().__init__(f"{code}: {detail}")
        self.code, self.detail = code, detail


def need(condition, code, detail):
    if not condition:
        raise CandidateRejected(code, detail)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def units(word: int) -> int:
    """Return the exact signed integer value of a finite F32 divided by 2^-149."""
    exponent = (word >> 23) & 255
    fraction = word & 0x7FFFFF
    need(exponent != 255, "NONFINITE_F32", f"0x{word:08x}")
    value = fraction if exponent == 0 else ((1 << 23) | fraction) << (exponent - 1)
    return -value if word >> 31 else value


def validate_candidate(original: bytes, candidate: bytes, expected_original_sha256: str):
    need(type(original) is bytes and type(candidate) is bytes,
         "IMMUTABLE_WORDS", "bytes required")
    need(len(original) == len(candidate) == BYTE_LENGTH, "SUPPORT_LENGTH", str(BYTE_LENGTH))
    need(digest(original) == expected_original_sha256, "ORIGINAL_IDENTITY", "support bytes")
    square_units = largest = changed_words = numerical_changes = 0
    per_slice = []
    old = tuple(v[0] for v in struct.iter_unpack("<I", original))
    new = tuple(v[0] for v in struct.iter_unpack("<I", candidate))
    for section, label in enumerate(LABELS):
        subtotal = slice_changed = slice_numeric = 0
        for offset in range(section * WIDTH, (section + 1) * WIDTH):
            delta = units(new[offset]) - units(old[offset])
            need(abs(delta) <= COORDINATE_UNITS_LIMIT,
                 "COORDINATE_BUDGET", f"{label}[{offset % WIDTH}]")
            subtotal += delta * delta
            largest = max(largest, abs(delta))
            slice_changed += int(new[offset] != old[offset])
            slice_numeric += int(delta != 0)
        per_slice.append({"label": label, "sum_squared_units": str(subtotal),
                          "word_changes": slice_changed, "numerical_changes": slice_numeric})
        square_units += subtotal
        changed_words += slice_changed
        numerical_changes += slice_numeric
    need(square_units <= SQUARED_UNITS_LIMIT, "GLOBAL_L2_BUDGET", str(square_units))
    rational = Fraction(square_units, NORM_DENOMINATOR)
    max_rational = Fraction(largest, 1 << 149)
    return {
        "schema": "wsp-f32-candidate-budget-proof-v1", "admitted": True,
        "original_sha256": digest(original), "candidate_sha256": digest(candidate),
        "words": WORDS, "bytes": BYTE_LENGTH,
        "word_changes": changed_words, "numerical_changes": numerical_changes,
        "signed_zero_only_changes_counted_as_words": changed_words - numerical_changes,
        "sum_squared_units": str(square_units), "squared_units_limit": str(SQUARED_UNITS_LIMIT),
        "squared_units_denominator": str(NORM_DENOMINATOR),
        "l2_squared_exact": {"numerator": str(rational.numerator),
                             "denominator": str(rational.denominator)},
        "max_abs_delta_exact": {"numerator": str(max_rational.numerator),
                                "denominator": str(max_rational.denominator)},
        "l2_approx_for_display_only": math.sqrt(float(rational)),
        "coordinate_limit": "1/4", "global_l2_squared_limit": "4",
        "per_slice": per_slice, "projection_or_repair": False,
    }


@dataclass(frozen=True)
class TensorImage:
    name: str
    shape: tuple[int, int]
    f32le: bytes

    def __post_init__(self):
        need(type(self.name) is str and 0 < len(self.name) <= 200,
             "TENSOR_NAME", "bounded nonempty string")
        need(type(self.shape) is tuple and len(self.shape) == 2 and
             all(type(d) is int and d > 0 for d in self.shape), "TENSOR_SHAPE", self.name)
        need(type(self.f32le) is bytes and len(self.f32le) == math.prod(self.shape) * 4,
             "TENSOR_BYTES", self.name)


@dataclass(frozen=True)
class Slice:
    label: str
    tensor: str
    axis: int
    index: int

    def offsets(self, image: TensorImage):
        need(self.label in LABELS and self.tensor == image.name, "SLICE_IDENTITY", self.label)
        need(type(self.axis) is int and self.axis in (0, 1) and
             type(self.index) is int and 0 <= self.index < image.shape[self.axis],
             "SLICE_INDEX", self.label)
        rows, columns = image.shape
        if self.axis == 0:
            need(columns == WIDTH, "SLICE_WIDTH", self.label)
            return tuple(self.index * columns + j for j in range(columns))
        need(rows == WIDTH, "SLICE_WIDTH", self.label)
        return tuple(i * columns + self.index for i in range(rows))


def _images(images):
    need(type(images) is tuple and 1 <= len(images) <= 32, "IMAGE_SET", "tuple required")
    need(all(type(x) is TensorImage for x in images), "IMAGE_TYPE", "TensorImage required")
    ordered = tuple(sorted(images, key=lambda x: x.name))
    need(len({x.name for x in ordered}) == len(ordered), "DUPLICATE_TENSOR", "names")
    need(sum(len(x.f32le) for x in ordered) <= LOCAL_STATE_BYTES_MAX,
         "LOCAL_ADAPTER_CAP", "this adapter is limited to 64 MiB")
    return ordered


def manifest(images):
    return {"schema": "wsp-local-byte-state-v1", "tensors": [
        {"name": x.name, "shape": list(x.shape), "dtype": "f32le",
         "bytes": len(x.f32le), "sha256": digest(x.f32le)} for x in _images(images)]}


def fingerprint(images):
    return digest(canonical(manifest(images)))


def _support(images, slices):
    need(type(slices) is tuple and len(slices) == 3 and
         all(type(s) is Slice for s in slices) and
         tuple(s.label for s in slices) == LABELS, "SUPPORT_ORDER", "gate/up/down")
    lookup = {x.name: x for x in _images(images)}
    used = set()
    collected, offset_map = [], {}
    for section in slices:
        need(section.tensor in lookup, "MISSING_TENSOR", section.tensor)
        image = lookup[section.tensor]
        offsets = section.offsets(image)
        for index in offsets:
            identity = (section.tensor, index)
            need(identity not in used, "OVERLAPPING_SUPPORT", str(identity))
            used.add(identity)
            collected.append(image.f32le[index * 4:index * 4 + 4])
        offset_map.setdefault(section.tensor, set()).update(offsets)
    return b"".join(collected), offset_map


def outside_digest(images, slices):
    _, offsets = _support(images, slices)
    hasher = hashlib.sha256()
    for image in _images(images):
        header = canonical({"name": image.name, "shape": image.shape, "dtype": "f32le"})
        hasher.update(struct.pack("<Q", len(header))); hasher.update(header)
        start = 0
        for index in sorted(offsets.get(image.name, ())):
            hasher.update(image.f32le[start:index * 4])
            start = index * 4 + 4
        hasher.update(image.f32le[start:])
    return hasher.hexdigest()


def _replace(images, slices, words):
    need(type(words) is bytes and len(words) == BYTE_LENGTH, "PATCH_BYTES", "support")
    _support(images, slices)  # Validates the complete support before allocating edits.
    lookup = {x.name: x for x in images}
    edited = {}
    for k, section in enumerate(slices):
        image = lookup[section.tensor]
        raw = edited.setdefault(section.tensor, bytearray(image.f32le))
        for j, index in enumerate(section.offsets(image)):
            raw[index * 4:index * 4 + 4] = words[(k * WIDTH + j) * 4:(k * WIDTH + j + 1) * 4]
    return _images(tuple(TensorImage(x.name, x.shape,
                                    bytes(edited[x.name]) if x.name in edited else x.f32le)
                         for x in images))


@dataclass(frozen=True)
class PreparedCandidate:
    parent_generation: int
    parent_fingerprint: str
    candidate_fingerprint: str
    outside_sha256: str
    parent_images: tuple[TensorImage, ...]
    candidate_images: tuple[TensorImage, ...]
    slices: tuple[Slice, ...]
    original_words: bytes
    replacement_words: bytes
    budget_proof_json: bytes
    source_binding_json: bytes


def prepare(images, slices, candidate, expected_original_sha256, source_binding_json,
            parent_generation=0):
    need(type(parent_generation) is int and 0 <= parent_generation < (1 << 63),
         "PARENT_GENERATION", "explicit local generation")
    need(type(source_binding_json) is bytes and 0 < len(source_binding_json) <= 16_384,
         "SOURCE_BINDING", "explicit immutable caller provenance is required")
    # The binding is retained as caller provenance. It is not an attestation that
    # the tiny local test state was loaded from that real model checkpoint.
    images = _images(images)
    original, _ = _support(images, slices)
    proof = validate_candidate(original, candidate, expected_original_sha256)
    edited = _replace(images, slices, candidate)
    before_outside = outside_digest(images, slices)
    need(before_outside == outside_digest(edited, slices), "OUTSIDE_SUPPORT_CHANGED", "prepare")
    actual_candidate, _ = _support(edited, slices)
    need(actual_candidate == candidate, "CANDIDATE_READBACK", "exact words")
    return PreparedCandidate(parent_generation, fingerprint(images), fingerprint(edited), before_outside,
                             images, edited, slices, original, candidate,
                             canonical(proof), source_binding_json)


class ByteModel:
    """Lock-protected local immutable tensor images, never a live model owner."""
    def __init__(self, images):
        self._images = _images(images)
        self._generation = 0
        self._lock = threading.RLock()

    def snapshot(self):
        with self._lock:
            return self._generation, self._images, fingerprint(self._images)

    def compare_exchange(self, expected_generation, expected_fingerprint, proposed):
        proposed = _images(proposed)
        with self._lock:
            need(type(expected_generation) is int and self._generation == expected_generation and
                 fingerprint(self._images) == expected_fingerprint,
                 "STALE_STATE", "generation and complete image identity must both match")
            self._images = proposed
            self._generation += 1
            return self._generation, fingerprint(self._images)


class CandidateTransaction:
    """Apply once and restore once, with expected-generation/identity checks.

    A restore conflict leaves the actually current state untouched and raises;
    it is never recorded as successful rollback. This local adapter provides
    no GPU graph, optimizer, I/O, live-trading, or native artifact transaction.
    """
    def __init__(self, model: ByteModel, plan: PreparedCandidate):
        need(type(model) is ByteModel and type(plan) is PreparedCandidate,
             "TRANSACTION_TYPES", "trusted local adapter types required")
        self.model, self.plan = model, plan
        self.state, self.events = "PREPARED", []
        self._applied_generation = None

    def apply(self):
        need(self.state == "PREPARED", "TRANSACTION_STATE", self.state)
        # Re-derive the complete prepared candidate rather than trusting mutable
        # descriptions or caller-supplied hashes as authorization.
        expected = prepare(self.plan.parent_images, self.plan.slices,
                           self.plan.replacement_words, digest(self.plan.original_words),
                           self.plan.source_binding_json, self.plan.parent_generation)
        need(expected == self.plan, "PLAN_CHANGED", "exact prepared value")
        generation, _, current = self.model.snapshot()
        need(current == self.plan.parent_fingerprint, "PARENT_CHANGED", "no write")
        need(generation == self.plan.parent_generation, "STALE_STATE", "prepared parent generation")
        new_generation, actual = self.model.compare_exchange(
            self.plan.parent_generation, self.plan.parent_fingerprint, self.plan.candidate_images)
        need(actual == self.plan.candidate_fingerprint, "APPLY_READBACK", "local state")
        self._applied_generation = new_generation
        self.state = "APPLIED"
        self.events.append({"event": "APPLIED", "generation": new_generation,
                            "complete_fingerprint": actual,
                            "outside_support_sha256": self.plan.outside_sha256,
                            "candidate_words_sha256": digest(self.plan.replacement_words)})
        return self.events[-1]

    def restore(self):
        need(self.state == "APPLIED", "TRANSACTION_STATE", self.state)
        restored = _replace(self.plan.candidate_images, self.plan.slices, self.plan.original_words)
        need(fingerprint(restored) == self.plan.parent_fingerprint and
             outside_digest(restored, self.plan.slices) == self.plan.outside_sha256,
             "REVERSE_PATCH_IDENTITY", "no write")
        try:
            new_generation, actual = self.model.compare_exchange(
                self._applied_generation, self.plan.candidate_fingerprint, restored)
        except CandidateRejected as error:
            self.state = "RESTORE_CONFLICT"
            self.events.append({"event": "RESTORE_REFUSED", "code": error.code,
                                "restored": False, "current_state_overwritten": False})
            raise
        need(actual == self.plan.parent_fingerprint, "RESTORE_READBACK", "local state")
        self.state = "RESTORED"
        self.events.append({"event": "RESTORED", "generation": new_generation,
                            "complete_fingerprint": actual,
                            "original_words_sha256": digest(self.plan.original_words),
                            "outside_support_sha256": self.plan.outside_sha256})
        return self.events[-1]

    def __enter__(self):
        self.apply()
        return self

    def __exit__(self, exception_type, exception, traceback):
        if self.state == "APPLIED":
            self.restore()
        return False
