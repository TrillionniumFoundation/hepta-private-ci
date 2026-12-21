"""All-integer ctypes binding to the separately built, fixed C fenv capsule."""
import ctypes as C
import os

from retained_gate import identity, require

EXPORT = "hia_ordered_f64_actor96_v1"
MAGIC = 0x4f52444636344331


class Capture:
    def __init__(self, kernel_path, kernel_identity, helper_path, helper_identity):
        require(identity(kernel_path) == kernel_identity and identity(helper_path) == helper_identity,
                "Exact completed HIA ELF and C capture library bytes before loading")
        self.kernel = C.CDLL(str(kernel_path), mode=os.RTLD_LOCAL | os.RTLD_NOW)
        self.helper = C.CDLL(str(helper_path), mode=os.RTLD_LOCAL | os.RTLD_NOW)
        function = getattr(self.kernel, EXPORT)
        function.argtypes = (C.c_void_p, C.c_uint64, C.c_void_p, C.c_uint64,
                             C.c_void_p, C.c_uint64, C.c_uint64)
        function.restype = C.c_uint64
        self.entry = C.cast(function, C.c_void_p).value
        require(type(self.entry) is int and self.entry != 0, "Actual symbol in the owned fixed library")
        self.capture = self.helper.ordered_actor_capture
        self.capture.argtypes = (C.c_uint64, C.c_void_p, C.c_uint64, C.c_void_p,
            C.c_uint64, C.c_void_p, C.c_uint64, C.c_uint64, C.c_uint32, C.c_uint32,
            C.c_void_p, C.c_uint64)
        self.capture.restype = C.c_uint32
        self.identities = dict(kernel=kernel_identity, capture=helper_identity)

    def call(self, buffers, mask, environment):
        name, mode, flags = environment
        require(type(mask) is int and 0 <= mask < 1 << 64, "Raw unsigned mask argument")
        report = (C.c_ubyte * 256)()
        # Every argument is an integer or pointer. Before/after capture, invocation,
        # and restoration all take place in one C call, outside Python.
        returned = int(self.capture(self.entry, *buffers.arguments(), mask, mode, flags,
                                    C.addressof(report), 256))
        raw = bytes(report)
        header = [int.from_bytes(raw[i:i + 8], "little") for i in range(0, 128, 8)]
        return dict(environment=name, requested_round=mode, requested_flags=flags,
                    capture_returned=returned, report_hex=raw.hex(), header=header,
                    actor_called=header[2], actor_returned_u64=header[3])


def verify_capture(record, environment):
    _, mode, sticky = environment
    raw = bytes.fromhex(record["report_hex"])
    require(len(raw) == 256, "Entire C report preserved")
    header = [int.from_bytes(raw[i:i + 8], "little") for i in range(0, 128, 8)]
    require(header == record["header"] and header[0] == MAGIC and header[1] == 32
            and header[2] == record["actor_called"] == 1
            and header[3] == record["actor_returned_u64"]
            and header[4:8] == [mode, sticky, 0, 0] and record["capture_returned"] == 0,
            "One real actor invocation, successful capture and original-environment restoration")
    original, before, after, restored = [raw[i:i + 32] for i in range(128, 256, 32)]
    require(before == after and original == restored, "Full 32-byte fenv equality, including entire MXCSR")
    mxcsr = [int.from_bytes(v[28:32], "little") for v in (original, before, after, restored)]
    require(header[12:16] == mxcsr, "All MXCSR fields bound to full raw fenv")
    for position, value in enumerate((before, after)):
        control = int.from_bytes(value[0:2], "little")
        status = int.from_bytes(value[4:6], "little")
        mx = int.from_bytes(value[28:32], "little")
        require(header[8 + position] == ((status | mx) & 0x3d) == sticky
                and header[10 + position] == (control & 0xc00) == mode
                and ((mx >> 3) & 0xc00) == mode, "Declared mode and sticky flags really installed")
    return dict(full_fenv_unchanged=True, original_fenv_restored=True,
                mxcsr_before=mxcsr[1], mxcsr_after=mxcsr[2],
                observed_daz=bool(mxcsr[1] & (1 << 6)), observed_ftz=bool(mxcsr[1] & (1 << 15)))

