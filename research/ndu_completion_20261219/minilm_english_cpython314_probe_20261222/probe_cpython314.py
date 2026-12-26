"""Read-only eligibility probe; no third-party imports and no model execution."""
import importlib.util
import json
import os
import struct
import sys
import sysconfig

def spec(name):
    value = importlib.util.find_spec(name)
    return None if value is None else {"origin": value.origin,
                                      "locations": None if value.submodule_search_locations is None
                                      else list(value.submodule_search_locations)}

result = {
    "schema": "hepta.minilm.cpython314-eligibility-observation.v1",
    "numeric_epoch_admitted": False,
    "executable": sys.executable,
    "executable_full_pin": None,
    "version": sys.version,
    "version_info": list(sys.version_info),
    "implementation": sys.implementation.name,
    "cache_tag": sys.implementation.cache_tag,
    "prefix": sys.prefix,
    "exec_prefix": sys.exec_prefix,
    "base_prefix": sys.base_prefix,
    "byteorder": sys.byteorder,
    "pointer_bytes": struct.calcsize("P"),
    "platform": sys.platform,
    "machine": os.uname().machine,
    "isolated": sys.flags.isolated,
    "no_site": sys.flags.no_site,
    "dont_write_bytecode": sys.dont_write_bytecode,
    "config": {k: sysconfig.get_config_var(k)
               for k in ("SOABI", "EXT_SUFFIX", "MULTIARCH", "Py_GIL_DISABLED",
                         "Py_DEBUG", "Py_ENABLE_SHARED", "LDLIBRARY", "LIBDIR")},
    "stdlib_specs": {k: spec(k) for k in ("venv", "ensurepip", "ssl")},
    "glibc": os.confstr("CS_GNU_LIBC_VERSION"),
}
conf = result["config"]
glibc_parts = result["glibc"].split() if result["glibc"] else []
glibc_version = tuple(int(x) for x in glibc_parts[1].split(".")) if (
    len(glibc_parts) == 2 and glibc_parts[0] == "glibc"
    and all(x.isdecimal() for x in glibc_parts[1].split("."))) else ()
result["checks"] = {
    "cpython314": sys.implementation.name == "cpython" and sys.version_info[:2] == (3, 14),
    "ordinary_release_abi": conf["Py_GIL_DISABLED"] in (None, 0, "0")
        and conf["Py_DEBUG"] in (None, 0, "0")
        and type(conf["SOABI"]) is str and conf["SOABI"].startswith("cpython-314-")
        and type(conf["EXT_SUFFIX"]) is str and conf["EXT_SUFFIX"].startswith(".cpython-314-"),
    "linux_x86_64_little_64": sys.platform == "linux" and os.uname().machine == "x86_64"
        and sys.byteorder == "little" and struct.calcsize("P") == 8,
    "glibc_at_least_2_27": glibc_version >= (2, 27),
    "isolated_no_site_no_pyc": sys.flags.isolated == 1 and sys.flags.no_site == 1
        and sys.dont_write_bytecode is True,
    "stdlib_bootstrap_modules_present": all(result["stdlib_specs"][k] is not None
        for k in ("venv", "ensurepip", "ssl")),
}
result["eligible_for_fixed_wheel_proposal"] = all(result["checks"].values())
encoded = json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
if len(encoded.encode("utf-8")) > 65536:
    raise RuntimeError("eligibility_output_cap")
sys.stdout.write(encoded)
sys.stdout.flush()
raise SystemExit(0 if result["eligible_for_fixed_wheel_proposal"] else 1)
