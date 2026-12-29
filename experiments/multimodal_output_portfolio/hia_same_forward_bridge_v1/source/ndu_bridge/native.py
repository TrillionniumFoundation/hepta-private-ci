"""Retained actual ELF bridge; full u64 ABI and compact lossless caller frames."""
from contextlib import contextmanager
import ctypes
import fcntl
import hashlib
import mmap
import os

from .identity import digest, hash64

EXPORTS = {"residual": "ndu_hia_h_residual_words_v1",
           "slope": "ndu_hia_h_slope_words_v1",
           "scale7": "ndu_hia_vjp_scale7_words_v1",
           "division": "ndu_hia_div_positive_words_v1"}
SHAPES = {"residual": (40, 16), "slope": (24, 8),
          "scale7": (64, 56), "division": (16, 8)}


def _frame(raw):
    fill = raw[0] if raw else 0
    blocks = [{"offset": at, "hex": raw[at:at+64].hex()}
              for at in range(0, len(raw), 64)
              if raw[at:at+64] != bytes((fill,))*len(raw[at:at+64])]
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "encoding": "byte-fill-blocks-v1", "fill_u8": fill, "blocks": blocks}


class NativeLeaves:
    def __init__(self, evidence, call_cap):
        if type(call_cap) is not int or not 1 <= call_cap <= 2048:
            raise ValueError("explicit finite native-call cap required")
        self.e, self.call_cap = evidence, call_cap
        self.fds, self.libraries, self.functions, self.rows = [], [], {}, []
        self.shim, self.original, self.binding = None, None, None
        self.prepared = False
        self.first_error, self.late_errors = None, []
        self.error_objects = []
        self.counts = {"image_load_attempts": 0, "image_loads": 0,
                       "native_intents": 0, "native_returns": 0,
                       "shim_get": 0, "shim_set": 0, "shim_mask": 0, "mprotect": 0,
                       "by_kernel": {kind: 0 for kind in EXPORTS}}
        self.libc = ctypes.CDLL(None, use_errno=True)
        self.protect = self.libc.mprotect
        self.protect.argtypes = (ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int)
        self.protect.restype = ctypes.c_int

    def _load(self, kind, pin):
        raw, actual = self.e.read(pin["path"], pin, maximum=1024*1024)
        fd = os.memfd_create("ndu-node-"+kind, os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
        self.fds.append(fd)
        self.e.write_fd(fd, raw)
        seals = fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL
        fcntl.fcntl(fd, fcntl.F_ADD_SEALS, seals)
        if fcntl.fcntl(fd, fcntl.F_GET_SEALS) != seals:
            raise ValueError("retained ELF seal mismatch")
        if hashlib.sha256(os.pread(fd, len(raw)+1, 0)).hexdigest() != actual["sha256"]:
            raise ValueError("retained ELF complete readback mismatch")
        self.counts["image_load_attempts"] += 1
        self.e.event("node_image_load_intent", {"kind": kind, "actual": actual, "seals": seals})
        lib = ctypes.CDLL("/proc/self/fd/"+str(fd))
        self.libraries.append(lib)
        self.counts["image_loads"] += 1
        self.e.event("node_image_loaded", {"kind": kind, "actual": actual, "seals": seals})
        return lib

    def prepare(self, binding):
        if self.binding is not None:
            raise RuntimeError("retained image binding is single-use")
        admission = binding.get("root_admission")
        if not isinstance(admission, dict) or admission.get("accepted") is not True:
            raise ValueError("actual Root admission required; template is not runnable")
        hash64(admission.get("review_sha256"), "root review")
        images = binding["images"]
        if set(images) != {"MXCSR", *EXPORTS}:
            raise ValueError("exact helper and four actual leaf images required")
        self.binding = digest("ndu.node.elf-binding.v1", binding)
        self.shim = self._load("MXCSR", images["MXCSR"])
        self.shim.q_mxcsr_get.argtypes = ()
        self.shim.q_mxcsr_get.restype = ctypes.c_uint32
        self.shim.q_mxcsr_set.argtypes = (ctypes.c_uint32,)
        self.shim.q_mxcsr_set.restype = None
        self.shim.q_mxcsr_mask.argtypes = ()
        self.shim.q_mxcsr_mask.restype = ctypes.c_uint32
        self.original = self.get()
        self.counts["shim_mask"] += 1
        mask = int(self.shim.q_mxcsr_mask())
        if mask & 0xffff != 0xffff:
            raise ValueError("required SSE2 MXCSR modes unsupported")
        self.e.event("node_mxcsr_admitted", {"mask": mask, "original": self.original})
        for kind, name in EXPORTS.items():
            lib = self._load(kind, images[kind])
            fn = getattr(lib, name)
            fn.argtypes = (ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_uint64)
            fn.restype = ctypes.c_uint64
            self.functions[kind] = fn
        self.prepared = True

    def get(self):
        self.counts["shim_get"] += 1
        return int(self.shim.q_mxcsr_get())

    def set(self, value):
        self.counts["shim_set"] += 1
        self.shim.q_mxcsr_set(value)

    def permission(self, address, prot):
        self.counts["mprotect"] += 1
        if self.protect(address, mmap.PAGESIZE, prot) != 0:
            raise OSError(ctypes.get_errno(), "mprotect")

    def _failure(self, where, error):
        if any(error is previous for previous in self.error_objects):
            return
        self.error_objects.append(error)
        item = {"where": where, "type": type(error).__name__, "message": str(error)}
        if self.first_error is None:
            self.first_error = item
        else:
            self.late_errors.append(item)
        self.e.fail(where, error)

    @contextmanager
    def reference_environment(self):
        if not self.prepared or self.first_error is not None:
            raise RuntimeError("unprepared or poisoned native port")
        saved, primary = self.get(), None
        try:
            self.set(0x1f80)
            if self.get() != 0x1f80:
                raise ArithmeticError("host RNE/no-FTZ/no-DAZ environment rejected")
            yield
        except BaseException as error:
            primary = error
            self._failure("reference-body", error)
            raise
        finally:
            try:
                self.set(saved)
                if self.get() != saved:
                    raise ArithmeticError("whole caller MXCSR restoration failed")
            except BaseException as error:
                self._failure("reference-mxcsr-restore", error)
                if primary is None:
                    raise

    def call(self, kind, values, origin):
        self.e.check()
        if not self.prepared or self.first_error is not None:
            raise RuntimeError("unprepared or poisoned native port")
        if kind not in SHAPES or self.counts["native_intents"] >= self.call_cap:
            raise ValueError("closed leaf name or finite native-call cap rejected")
        size, outsize = SHAPES[kind]
        if (type(values) is not tuple or len(values)*8 != size
                or any(type(v) is not int or not 0 <= v < 1 << 64 for v in values)):
            raise ValueError("complete ordered u64 input words required")
        wire = b"".join(v.to_bytes(8, "little") for v in values)
        row = {"kind": kind, "origin": origin, "binding": self.binding,
               "input_words": [f"{v:016x}" for v in values],
               "native_entered": False, "native_returned": False, "complete": False,
               "input_offset": 16, "output_offset": 16, "page_size": mmap.PAGESIZE}
        self.rows.append(row)
        source, output, sa, readonly = None, None, None, False
        primary, result = None, None
        try:
            source = mmap.mmap(-1, mmap.PAGESIZE, prot=mmap.PROT_READ | mmap.PROT_WRITE)
            output = mmap.mmap(-1, mmap.PAGESIZE, prot=mmap.PROT_READ | mmap.PROT_WRITE)
            source[:] = b"\xa5"*mmap.PAGESIZE
            output[:] = b"\xd3"*mmap.PAGESIZE
            source[16:16+size] = wire
            sa = ctypes.addressof(ctypes.c_char.from_buffer(source))
            oa = ctypes.addressof(ctypes.c_char.from_buffer(output))
            before_source, before_output = source[:], output[:]
            row.update(source_before=_frame(before_source), output_before=_frame(before_output),
                       input_address_decimal=str(sa+16), output_address_decimal=str(oa+16))
            self.permission(sa, mmap.PROT_READ)
            readonly = True
            self.counts["native_intents"] += 1
            self.counts["by_kernel"][kind] += 1
            self.e.event("node_native_intent", row)
            pre = self.get()
            if pre & 0xffc0 != 0x1f80:
                raise ArithmeticError("reference environment changed before leaf")
            # No callbacks, logging, timers or float arithmetic between these reads.
            row["native_entered"] = True
            result = int(self.functions[kind](sa+16, size, oa+16, outsize))
            self.counts["native_returns"] += 1
            post = self.get()
            row.update(native_returned=True, return_u64=str(result), abi_status=result >> 32,
                       core_status=result & 0xffffffff, mxcsr_before=pre, mxcsr_after=post)
            after_source, after_output = source[:], output[:]
            row.update(source_after=_frame(after_source), output_after=_frame(after_output))
            if pre != post:
                raise ArithmeticError("native leaf changed complete MXCSR")
            if after_source != before_source:
                raise ArithmeticError("native leaf changed input/canary page")
            expected = bytearray(before_output)
            if result == 0:
                expected[16:16+outsize] = after_output[16:16+outsize]
            if after_output != bytes(expected):
                raise ArithmeticError("native output canary or refusal-page changed")
            row["output_words"] = ([f"{int.from_bytes(after_output[i:i+8], 'little'):016x}"
                                    for i in range(16, 16+outsize, 8)] if result == 0 else [])
            row["complete"] = True
        except BaseException as error:
            primary = error
            row["error"] = {"type": type(error).__name__, "message": str(error)}
            if result is not None:
                row.update(native_returned=True, return_u64=str(result),
                           abi_status=result >> 32, core_status=result & 0xffffffff)
            self._failure("node-native:"+kind, error)
        finally:
            # Every cleanup is attempted independently. It cannot replace the
            # first exception or erase a returned status/page prefix.
            if readonly:
                try:
                    self.permission(sa, mmap.PROT_READ | mmap.PROT_WRITE)
                except BaseException as error:
                    self._failure("node-input-permission", error)
                    if primary is None:
                        primary = error
            for name, region in (("source", source), ("output", output)):
                if region is not None:
                    try:
                        row.setdefault(name+"_after", _frame(region[:]))
                    except BaseException as error:
                        self._failure("node-"+name+"-frame", error)
                        if primary is None:
                            primary = error
            try:
                self.e.event("node_native_outcome", row)
            except BaseException as error:
                self._failure("node-native-outcome", error)
                if primary is None:
                    primary = error
            for name, region in (("source", source), ("output", output)):
                if region is not None:
                    try:
                        region.close()
                    except BaseException as error:
                        self._failure("node-"+name+"-close", error)
                        if primary is None:
                            primary = error
        if primary is not None:
            raise primary
        return row

    def close(self):
        if self.original is not None:
            self.e.cleanup("node-whole-mxcsr-restore", lambda: self.set(self.original))
            def check():
                if self.get() != self.original:
                    raise ArithmeticError("node whole caller MXCSR differs")
            self.e.cleanup("node-whole-mxcsr-check", check)
        for fd in self.fds:
            self.e.cleanup("node-retained-image-close", lambda fd=fd: os.close(fd))
