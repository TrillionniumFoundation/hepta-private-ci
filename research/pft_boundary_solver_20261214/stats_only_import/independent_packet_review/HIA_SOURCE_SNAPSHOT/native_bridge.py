"""ctypes ownership bridge; every MAC and finalization is inside frozen HIA ELF."""
import ctypes
import hashlib
import struct
import time
from bindings import BOUND, NATIVE_SHA, RAW_BOUND, require, sha

PAD = 16


def packed(values):
    require(len(values) == 256 and
            all(type(v) is int and abs(v) <= BOUND for v in values), "PACK_DOMAIN")
    return struct.pack("<" + "q" * len(values), *values)


class Native:
    def __init__(self, library):
        raw = library.read_bytes()
        require(sha(raw) == NATIVE_SHA, "NATIVE_LOAD_IDENTITY")
        require(ctypes.sizeof(ctypes.c_void_p) == ctypes.sizeof(ctypes.c_size_t) == 8,
                "CTYPES_WIDTH")
        self.library = ctypes.CDLL(str(library.resolve()))
        self.dot = self.library.q24_dot_partial
        self.dot.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3 + [ctypes.c_uint64]
        self.dot.restype = ctypes.c_uint64
        self.finish = self.library.finalize_bounded_wide
        self.finish.argtypes = [ctypes.c_int64] * 3
        self.finish.restype = ctypes.c_int64

    @staticmethod
    def allocation(payload, left, right):
        before = bytes([left]) * PAD + payload + bytes([right]) * PAD
        buffer = ctypes.create_string_buffer(before, len(before))
        return buffer, ctypes.addressof(buffer) + PAD, before

    def partial(self, case_id, row_index, features, weights):
        xp = packed(features)
        wp = packed(weights)
        xb, xptr, xbefore = self.allocation(xp, 0x51, 0x52)
        wb, wptr, wbefore = self.allocation(wp, 0x61, 0x62)
        ob, optr, obefore = self.allocation(bytes([0xa5]) * 8, 0x71, 0x72)
        started = time.perf_counter_ns()
        returned = int(self.dot(xptr, len(xp), wptr, len(wp), optr, 8, 256))
        call_ns = time.perf_counter_ns() - started
        xafter, wafter, oafter = bytes(xb), bytes(wb), bytes(ob)
        abi_status, core_status = returned >> 32, returned & ((1 << 32) - 1)
        success = (abi_status, core_status) == (0, 0)
        actual = struct.unpack("<q", oafter[PAD:PAD + 8])[0] if success else None
        canaries = oafter[:PAD] == obefore[:PAD] and oafter[-PAD:] == obefore[-PAD:]
        unchanged = xafter == xbefore and wafter == wbefore
        output_contract = canaries if success else oafter == obefore
        result = {
            "kind": "native_partial", "case_id": case_id, "row": row_index,
            "n": 256, "input_bytes": [len(xp), len(wp)], "output_bytes": 8,
            "raw_return": str(returned), "abi_status": abi_status, "core_status": core_status,
            "actual": str(actual) if actual is not None else None,
            "ctypes_call_ns": call_ns, "input_bytes_unchanged": unchanged,
            "output_canaries_unchanged": canaries, "output_contract": output_contract,
            "x_before_sha256": sha(xbefore), "x_after_sha256": sha(xafter),
            "w_before_sha256": sha(wbefore), "w_after_sha256": sha(wafter),
            "output_before_hex": obefore.hex(), "output_after_hex": oafter.hex(),
            "actual_in_domain": actual is not None and abs(actual) <= RAW_BOUND,
        }
        return result

    def finalize(self, case_id, row_index, left, right, bias):
        require(type(left) is int and type(right) is int and
                abs(left) <= RAW_BOUND and abs(right) <= RAW_BOUND, "FINALIZE_PARTIAL_DOMAIN")
        require(type(bias) is int and abs(bias) <= BOUND, "FINALIZE_BIAS_DOMAIN")
        started = time.perf_counter_ns()
        actual = int(self.finish(left, right, bias))
        elapsed = time.perf_counter_ns() - started
        return {
            "kind": "native_finalize", "case_id": case_id, "row": row_index,
            "arguments": [str(left), str(right), str(bias)],
            "actual": str(actual), "ctypes_call_ns": elapsed,
        }
