"""Read the current-thread rounding mode; never change floating-point state."""
import ctypes
import struct
import sys


def probe_rounding():
    result = {"platform": sys.platform, "radix": sys.float_info.radix,
              "mant_dig": sys.float_info.mant_dig, "max_exp": sys.float_info.max_exp,
              "double_bytes": struct.calcsize("d"), "probe_available": False,
              "fegetround_result": None, "nearest_verified": False,
              "scope": "current process calling thread; not a claim about every external numerical-library thread"}
    result["ieee_binary64_format"] = (result["radix"], result["mant_dig"], result["max_exp"], result["double_bytes"]) == (2, 53, 1024, 8)
    if not sys.platform.startswith("linux"):
        result["unverified_reason"] = "this admission probe is restricted to the declared Linux runtime"
        return result
    for library in (None, "libm.so.6"):
        try:
            function = ctypes.CDLL(library).fegetround
            function.argtypes = []
            function.restype = ctypes.c_int
            value = int(function())
        except (AttributeError, OSError) as exc:
            result["last_probe_error_type"] = type(exc).__name__
            continue
        result.update(probe_available=True, fegetround_result=value,
                      library="current process" if library is None else library,
                      declared_linux_FE_TONEAREST=0, nearest_verified=value == 0)
        break
    return result


def require_rounding(protocol):
    result = probe_rounding()
    if protocol["rounding_policy"]["require_observed_linux_nearest"]:
        if not result["ieee_binary64_format"] or not result["probe_available"] or not result["nearest_verified"]:
            raise RuntimeError("required binary64 nearest-rounding environment is unverified or incompatible")
    return result
