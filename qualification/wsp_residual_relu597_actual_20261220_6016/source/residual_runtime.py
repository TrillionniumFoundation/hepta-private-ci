"""Pinned Linux x86_64 floating environment observation, without changing it."""
import ctypes
import os
import struct
import sys

def need(ok, why):
    if not ok:
        raise ValueError(why)

class Environment:
    def __init__(self, metadata, checked_platform_read, charge):
        need(sys.version_info[:3] == (3,12,16) and sys.byteorder == "little"
             and os.uname().machine == "x86_64", "frozen binary64 venue")
        need(sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
             and sys.float_info.max_exp == 1024, "CPython double ABI")
        self.metadata=metadata;self.charge=charge;self.baseline=None;self.samples=0
        for item in metadata["runtime_files"]:
            checked_platform_read(item)
        checked_platform_read(metadata["fenv_header"])
        need(metadata["fenv_layout"] == {
            "sizeof_bytes":32,"control_word_offset":0,"control_word_bytes":2,
            "mxcsr_offset":28,"mxcsr_bytes":4,"architecture":"glibc-linux-x86_64"},
             "explicit pinned fenv_t ABI")
        # math is imported by the entry before auditing. This asks for that
        # already-mapped original image; no environment setter is resolved.
        self.libm=ctypes.CDLL(metadata["libm"]["path"],mode=os.RTLD_NOLOAD|os.RTLD_LOCAL)
        self.getenv=self.libm.fegetenv
        self.getenv.argtypes=[ctypes.c_void_p];self.getenv.restype=ctypes.c_int
        self.getround=self.libm.fegetround
        self.getround.argtypes=[];self.getround.restype=ctypes.c_int
    def observe(self,label):
        env=(ctypes.c_uint32*8)()
        # The pinned glibc fenv_t size is32 and both pointers have at least the
        # required four-byte alignment. No executable memory or custom native
        # instruction getter is created.
        status=self.getenv(ctypes.byref(env));self.charge("libm_fegetenv_calls",1)
        rounding=self.getround();self.charge("libm_fegetround_calls",1)
        need(status == 0,"fegetenv returned normally")
        raw=bytes(env)
        need(len(raw)==32,"complete fenv_t bytes")
        control=struct.unpack_from("<H",raw,0)[0]
        mxcsr=struct.unpack_from("<I",raw,28)[0]
        need(rounding == 0 and control&0x0c00 == 0 and mxcsr&0x6000 == 0,
             "x87 and SSE round-to-nearest ties-to-even")
        need(mxcsr&0x8040 == 0,"SSE FTZ and DAZ both disabled")
        need(mxcsr&0x1f80 == 0x1f80 and control&0x003f == 0x003f,
             "all six x87/SSE exception masks enabled")
        modes=(control,mxcsr&~0x3f)
        if self.baseline is None:self.baseline=modes
        need(modes==self.baseline,"all control bits unchanged; accrued status may change")
        self.samples+=1;self.charge("complete_fenv_samples",1)
        return {"label":label,"sample":self.samples,"raw_fenv32_hex":raw.hex(),
                "fegetround":rounding,"x87_control_word":control,"mxcsr":mxcsr,
                "SSE_status_bits":mxcsr&0x3f,"control_modes_unchanged":True,
                "round_to_nearest_even":True,"gradual_underflow":True,
                "all_exception_masks":True,"FP_control_mutations":0}

