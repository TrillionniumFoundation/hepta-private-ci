"""Owned, guarded research access to the phase-memory HIA kernel.

The loader's sealed primary-image primitive is reused without changing its three
readout factories. This profile grants no source, CURRENT, or FinalUse authority.
"""
import base64
import ctypes as ct
from dataclasses import dataclass
from hashlib import sha256
import struct
import threading

from adapter import GUARD, Q, _guarded, pack_words
import pinned_image as loader
from mem_phase_reference import CAPACITY, MAGIC, MAX_WORD


@dataclass(frozen=True)
class PhaseCall:
    wrapper_status: int
    core_status: int
    state: bytes
    output: bytes

    @property
    def ok(self):
        return self.wrapper_status == self.core_status == 0


def checked_configuration(features, period):
    if type(features) is not int or not 1 <= features <= 64:
        raise ValueError("features outside 1..64")
    if type(period) is not int or not 1 <= period <= MAX_WORD:
        raise ValueError("period must be a positive u64")


def validate_snapshot_state(raw, features, period):
    checked_configuration(features, period)
    if len(raw) != 8 * (8 + CAPACITY * features):
        raise ValueError("snapshot extent differs from profile")
    words = struct.unpack("<" + "Q" * (len(raw) // 8), raw)
    if words[0] == 0:
        if any(words):
            raise ValueError("noncanonical initial snapshot")
        return
    magic, width, stride, _, count, head, _, reserved = words[:8]
    if (magic != MAGIC or width != features or stride != period or reserved != 0
            or not 1 <= count <= CAPACITY or not 0 <= head < CAPACITY
            or (count < CAPACITY and head != count) or any(v > 2 * Q for v in words[8:])):
        raise ValueError("invalid phase snapshot state")


class PhaseKernel:
    def __init__(self, path, *, selected_image_sha256, selected_process_image_sha256):
        image_pin = loader._digest_selection(selected_image_sha256)
        process_pin = loader._digest_selection(selected_process_image_sha256)
        if loader.observed_process_image_sha256() != process_pin:
            raise ValueError("process image differs from host selection")
        raw = loader._snapshot(path, image_pin)
        with loader._LOAD_LOCK:
            owner = loader._LOADED_IMAGES.get(image_pin)
            if owner is None:
                owner = loader._load_snapshot(raw, image_pin)
                loader._LOADED_IMAGES[image_pin] = owner
            function = getattr(owner.library, "mem_phase_step")
            offset = loader._export_mapping(owner, function)
            function.argtypes = [ct.c_size_t] * 3 + [ct.c_void_p, ct.c_size_t] * 3
            function.restype = ct.c_uint64
        self._owner, self._call = owner, function
        self.image_sha256 = owner.image_sha256
        self.calls = 0
        self.image_observation = {
            "schema": "hepta.mem-phase-held-primary.v1",
            "primary_image_sha256": owner.image_sha256,
            "process_image_sha256": process_pin,
            "export": "mem_phase_step", "export_file_offset": offset,
            "primary_image_loaded_from_owned_sealed_fd": True,
            "selected_export_mapping_matches_owned_image": True,
            "whole_runtime_attested": False,
            "ordinary_source_or_final_use_granted": False,
        }

    def call_raw(self, tick, features, period, state, current, output):
        if any(type(v) is not int or not 0 <= v <= MAX_WORD for v in (tick, features, period)):
            raise ValueError("scalars must be u64 integers")
        if any(type(v) is not bytes for v in (state, current, output)):
            raise TypeError("raw buffers must be bytes")
        buffers = [_guarded(raw) for raw in (state, current, output)]
        before = [bytes(b) for b in buffers]
        packed = self._call(tick, features, period,
                            ct.byref(buffers[0], GUARD), len(state),
                            ct.byref(buffers[1], GUARD), len(current),
                            ct.byref(buffers[2], GUARD), len(output))
        self.calls += 1
        after = [bytes(b) for b in buffers]
        if after[1] != before[1]:
            raise RuntimeError("native memory step changed its read-only input")
        for index in (0, 2):
            if (after[index][:GUARD], after[index][-GUARD:]) != (before[index][:GUARD], before[index][-GUARD:]):
                raise RuntimeError("native memory step changed a buffer guard")
        result = PhaseCall(packed >> 32, packed & 0xffffffff,
                           after[0][GUARD:-GUARD], after[2][GUARD:-GUARD])
        if not result.ok and (after[0] != before[0] or after[2] != before[2]):
            raise RuntimeError("rejected memory step modified state or output")
        if result.ok:
            checked_configuration(features, period)
            if len(state) != 8 * (8 + CAPACITY * features) or len(current) != 8 * features:
                raise RuntimeError("native memory step admitted an invalid extent")
            used = 8 * (4 + 2 * features)
            if len(output) < used or result.output[used:] != output[used:]:
                raise RuntimeError("native memory step changed its unused output tail")
        return result


class PhaseRing:
    """One owner; synchronous calls, explicit snapshots, no implicit retry."""
    SCHEMA = "hepta.mem-phase-ring.snapshot.v1"

    def __init__(self, kernel, features, period):
        checked_configuration(features, period)
        self.kernel, self.features, self.period = kernel, features, period
        self._state = bytes(8 * (8 + CAPACITY * features))
        self._lock = threading.Lock()
        self._poisoned = False

    def _enter(self):
        if not self._lock.acquire(blocking=False):
            raise RuntimeError("phase state is already in use")
        if self._poisoned:
            self._lock.release()
            raise RuntimeError("phase state has an uncertain operation; discard it")

    def step(self, tick, current):
        if type(tick) is not int or not 0 <= tick <= MAX_WORD:
            raise ValueError("tick must be a u64 integer")
        if len(current) != self.features:
            raise ValueError("current row width differs from profile")
        raw = pack_words(current)
        self._enter()
        known_atomic_rejection = False
        try:
            answer = self.kernel.call_raw(tick, self.features, self.period, self._state,
                                          raw, b"\xa5" * (8 * (4 + 2 * self.features)))
            if not answer.ok:
                known_atomic_rejection = True
                raise ValueError(f"phase step rejected: ABI={answer.wrapper_status}, Core={answer.core_status}")
            decoded = list(struct.unpack("<" + "Q" * (4 + 2 * self.features), answer.output))
            self._state = answer.state
            return decoded
        except BaseException:
            if not known_atomic_rejection:
                self._poisoned = True
            raise
        finally:
            self._lock.release()

    def snapshot(self):
        self._enter()
        try:
            return {"schema": self.SCHEMA, "features": self.features, "period": self.period,
                    "primary_image_sha256": self.kernel.image_sha256,
                    "state_sha256": sha256(self._state).hexdigest(),
                    "state_base64": base64.b64encode(self._state).decode("ascii")}
        finally:
            self._lock.release()

    @classmethod
    def restore(cls, kernel, snapshot):
        fields = {"schema", "features", "period", "primary_image_sha256", "state_sha256", "state_base64"}
        if (not isinstance(snapshot, dict) or set(snapshot) != fields or snapshot["schema"] != cls.SCHEMA
                or snapshot["primary_image_sha256"] != kernel.image_sha256):
            raise ValueError("snapshot profile differs from selected kernel")
        checked_configuration(snapshot["features"], snapshot["period"])
        byte_length = 8 * (8 + CAPACITY * snapshot["features"])
        if (type(snapshot["state_base64"]) is not str
                or len(snapshot["state_base64"]) != 4 * ((byte_length + 2) // 3)):
            raise ValueError("snapshot encoding has an invalid bounded extent")
        raw = base64.b64decode(snapshot["state_base64"], validate=True)
        if sha256(raw).hexdigest() != snapshot["state_sha256"]:
            raise ValueError("snapshot bytes differ from its integrity digest")
        validate_snapshot_state(raw, snapshot["features"], snapshot["period"])
        owner = cls(kernel, snapshot["features"], snapshot["period"])
        owner._state = raw
        return owner
