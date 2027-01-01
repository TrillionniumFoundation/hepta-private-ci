"""Captured HIA code for the installed-release ledger's pure transition.

The code owns the binary state machine. This adapter owns exact input/output
extents and observes the loaded mapping; it has no reference-policy fallback.
"""
from __future__ import annotations
import ctypes
from hashlib import sha256
import struct
from .hia_json_preflight_native import NativeHiaJsonImage
from . import hia_installed_release_ledger_protocol as p

class LedgerRefusal(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__({p.INVALID:"invalid ledger frame or observation",
                          p.CONFLICT:"stale sequence or changed original binding",
                          p.BUSY:"live, unknown, referenced or retired release",
                          p.CAPACITY:"retained lease capacity exhausted"}[code])

class LedgerNativeUnknown(RuntimeError):
    pass

class NativeInstalledReleaseLedger(NativeHiaJsonImage):
    def __init__(self, raw, image_sha256, source_sha256):
        p.digest_bytes(source_sha256)
        super().__init__(raw, image_sha256)
        self.admitted_source_sha256 = source_sha256
        self._original_image = raw

    def transition(self, event, previous):
        if type(event) is not bytes or len(event) != p.REQUEST_BYTES or type(previous) is not bytes or len(previous) > p.MAX_STATE_BYTES:
            raise ValueError("ledger transition requires bounded immutable bytes")
        wire = event + previous
        source = ctypes.create_string_buffer(wire + b"\xc9"*16, len(wire)+16)
        output = ctypes.create_string_buffer(p.MAX_STATE_BYTES+16)
        scratch = ctypes.create_string_buffer(32)
        ctypes.memmove(ctypes.addressof(output)+p.MAX_STATE_BYTES, b"\xa5"*16, 16)
        ctypes.memmove(ctypes.addressof(scratch)+16, b"\xb7"*16, 16)
        if ctypes.string_at(self._image_address, self._image_size) != self._original_image:
            raise LedgerNativeUnknown("captured ledger image changed")
        code = self._checked_default_entry(source, len(wire), output, p.MAX_STATE_BYTES, scratch, 16)
        if (source.raw != wire+b"\xc9"*16 or output.raw[p.MAX_STATE_BYTES:] != b"\xa5"*16
                or scratch.raw[16:] != b"\xb7"*16
                or ctypes.string_at(self._image_address, self._image_size) != self._original_image):
            raise LedgerNativeUnknown("ledger native input, mapping or output extent changed")
        if code in (p.INVALID,p.CONFLICT,p.BUSY,p.CAPACITY):
            raise LedgerRefusal(code)
        if not p.HEADER_BYTES <= code <= p.MAX_STATE_BYTES or (code-p.HEADER_BYTES)%p.ROW_BYTES:
            raise LedgerNativeUnknown("ledger native return extent is unknown")
        result = output.raw[:code]
        if result[64:96] != event[32:64] or struct.unpack_from("<Q",result)[0] != p.STATE_MAGIC:
            raise LedgerNativeUnknown("ledger native subject differs")
        sequence = struct.unpack_from("<Q",result,16)[0]
        expected = 1 if not previous else struct.unpack_from("<Q",previous,16)[0] + int(result != previous)
        if sequence != expected:
            raise LedgerNativeUnknown("ledger native sequence differs")
        return result
