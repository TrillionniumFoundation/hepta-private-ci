# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Bindings to two fixed qualified HIA libraries, without a fallback backend.

The owner below is an isolated, serialized host object. It is not a live model
owner, hardware CAS, concurrent transaction, durable journal or crash recovery.
"""
import ctypes
from hashlib import sha256
import struct


class NativeContractError(RuntimeError):
    pass


def need(condition, message):
    if not condition:
        raise NativeContractError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def generation(value):
    need(type(value) is str and value.isascii() and value.isdecimal()
         and str(int(value)) == value and int(value) < 2**64,
         "Canonical unsigned decimal owner generation required")
    return value


class Guarded:
    def __init__(self, raw, name, canary):
        need(type(raw) is bytes and type(canary) is int and 0 <= canary <= 255,
             "Explicit byte allocation required")
        self.name, self.length = name, len(raw)
        self.guard = bytes([canary]) * 16
        self.initial = self.guard + raw + self.guard
        self.memory = ctypes.create_string_buffer(self.initial, len(self.initial))
        self.allocation = ctypes.addressof(self.memory)
        self.address = self.allocation + 16

    def image(self):
        return ctypes.string_at(self.allocation, self.length + 32)

    def data(self):
        return ctypes.string_at(self.address, self.length)

    def intact(self):
        image = self.image()
        return image[:16] == self.guard and image[-16:] == self.guard

    def field_view(self, np):
        need(self.length == 384 and self.intact(), "Intact 384-byte target required")
        region = (ctypes.c_ubyte * 384).from_address(self.address)
        result = np.frombuffer(region, dtype="<f4").reshape(2, 48)
        need(result.__array_interface__["data"][0] == self.address,
             "Head must view the actual native target allocation")
        result.flags.writeable = False
        return result


def disjoint(*buffers):
    intervals = sorted((b.allocation, b.allocation + b.length + 32) for b in buffers)
    need(all(a[1] <= b[0] for a, b in zip(intervals, intervals[1:])),
         "All live native borrows must have disjoint allocations")


class OfflineNative:
    def __init__(self, field_library, ndu_library, event):
        self.field_dll = ctypes.CDLL(str(field_library), mode=ctypes.RTLD_LOCAL)
        self.ndu_dll = ctypes.CDLL(str(ndu_library), mode=ctypes.RTLD_LOCAL)
        self.field = self.field_dll.field96_replace
        self.field.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.field.restype = ctypes.c_uint64
        self.ndu = self.ndu_dll.ndu128_q16_buffers
        self.ndu.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 2
        self.ndu.restype = ctypes.c_uint64
        self.event = event
        self.counts = dict(field_attempts=0, field_returns=0,
                           ndu_attempts=0, ndu_returns=0)

    def field_call(self, expected, desired, target, binding):
        need(len(expected) == len(desired) == target.length == 384,
             "The isolated field ABI has exactly 96 F32 words")
        before = target.data()
        exp = Guarded(expected, "expected", 0x71)
        des = Guarded(desired, "desired", 0x93)
        disjoint(exp, des, target)
        need(target.intact(), "Target canary was damaged before native entry")
        self.counts["field_attempts"] += 1
        record = dict(kind="field96", call=self.counts["field_attempts"],
                      binding=binding, expected_sha256=digest(expected),
                      desired_sha256=digest(desired), before_sha256=digest(before),
                      target_address=str(target.address), bytes=384)
        self.event(dict(event="native_attempt", **record))
        returned = int(self.field(exp.address, exp.length, des.address, des.length,
                                  target.address, target.length))
        self.counts["field_returns"] += 1
        after = target.data()
        record.update(return_u64=str(returned), abi_status=returned >> 32,
                      core_status=returned & 0xffffffff,
                      after_sha256=digest(after), after_hex=after.hex(),
                      inputs_unchanged=exp.image() == exp.initial and des.image() == des.initial,
                      target_canary_unchanged=target.intact(),
                      same_allocation=ctypes.addressof(target.memory) == target.allocation)
        self.event(dict(event="native_return", **record))
        need(record["inputs_unchanged"] and record["target_canary_unchanged"]
             and record["same_allocation"], "Native field borrow/canary invariant failed")
        need(record["abi_status"] == 0, "Native field ABI did not return success")
        if record["core_status"] != 0:
            need(after == before, "Native validation rejection changed target bytes")
            raise NativeContractError("Native field validation rejected without a write")
        need(after == desired, "Native field success does not match all desired bytes")
        return record

    def quality_call(self, raw, binding):
        need(type(raw) is bytes and len(raw) == 2048, "Exactly two stored 128-atom laws required")
        src, dst = Guarded(raw, "law", 0x47), Guarded(bytes(8), "result", 0xB5)
        disjoint(src, dst)
        self.counts["ndu_attempts"] += 1
        record = dict(kind="ndu128_q16", call=self.counts["ndu_attempts"],
                      binding=binding, input_sha256=digest(raw), input_bytes=2048)
        self.event(dict(event="native_attempt", **record))
        returned = int(self.ndu(src.address, src.length, dst.address, dst.length))
        self.counts["ndu_returns"] += 1
        packed, = struct.unpack("<Q", dst.data())
        record.update(return_u64=str(returned), abi_status=returned >> 32,
                      core_status=returned & 0xffffffff, packed_u64=str(packed),
                      status=packed & 3, Cbase=(packed >> 2) & ((1 << 28) - 1),
                      Ccandidate=(packed >> 30) & ((1 << 28) - 1),
                      output_hex=dst.data().hex(), source_unchanged=src.image() == src.initial,
                      canaries_unchanged=src.intact() and dst.intact())
        self.event(dict(event="native_return", **record))
        need(record["abi_status"] == 0 and record["source_unchanged"]
             and record["canaries_unchanged"], "Native NDU ABI/borrow/canary failure")
        need(record["core_status"] == record["status"] and record["status"] in (0, 1, 2),
             "Native NDU must return its packed low-two-bit noninvalid status")
        return record


class IsolatedOwner:
    def __init__(self, owner_id, parent, candidate, native, binding):
        need(len(parent) == len(candidate) == 384, "Fixed parent and candidate bytes required")
        self.owner_id, self.parent, self.candidate = owner_id, parent, candidate
        self.native, self.binding = native, binding
        self.target = Guarded(parent, owner_id, 0xD9)
        self.generation, self.restore_confirmed = "0", False
        self.pending_phase = None
        self.receipts = []

    def _replace(self, expected, desired, before_generation, next_generation, phase):
        need(generation(self.generation) == before_generation,
             "Isolated owner generation mismatch")
        need(self.target.data() == expected, "Host precondition does not match full current bytes")
        binding = dict(self.binding, owner_id=self.owner_id, owner_generation=self.generation,
                       phase=phase, owner_kind="isolated_serialized_host",
                       installed_code_lease=None, production_adoption=False)
        self.pending_phase = phase
        receipt = self.native.field_call(expected, desired, self.target, binding)
        self.generation = generation(next_generation)
        receipt["confirmed_next_generation"] = self.generation
        self.receipts.append(receipt)
        self.pending_phase = None

    def stage(self):
        self._replace(self.parent, self.candidate, "0", "1", "stage")

    def restore(self):
        self._replace(self.candidate, self.parent, "1", "2", "restore")
        need(self.target.data() == self.parent and self.target.intact(),
             "Exact parent restoration failed")
        self.restore_confirmed = True
