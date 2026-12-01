"""Record fixed-wheel binaries/default dispatch/mode; no profile optimization."""
import ctypes
import os
from pathlib import Path
import platform
import sys
import sysconfig
import numpy as np
from qualification_io import checked,pin

def capture(reader,expected_reader,site,wheel_members):
    reader=Path(reader);checked(reader.read_bytes(),expected_reader)
    site=Path(site).resolve(strict=True)
    lib=ctypes.CDLL(str(reader.resolve(strict=True)))
    lib.hepta_read_mxcsr.argtypes=[];lib.hepta_read_mxcsr.restype=ctypes.c_uint
    csr=int(lib.hepta_read_mxcsr())
    executable=Path(sys.executable).resolve(strict=True)
    module=Path(np._core._multiarray_umath.__file__).resolve(strict=True)
    package=Path(np.__file__).resolve(strict=True)
    # The imported NumPy Python entry and actual extension must be from the
    # authenticated offline wheel, not a preinstalled/system distribution.
    for path in (module,package):
        name=path.relative_to(site).as_posix()
        checked(path.read_bytes(),wheel_members[name])
    shared={}
    maps=Path("/proc/self/maps").read_text()
    for line in maps.splitlines():
        fields=line.split(maxsplit=5)
        if len(fields)==6 and fields[5].startswith(str(site)+"/"):
            path=Path(fields[5])
            if path.is_file():
                name=path.resolve(strict=True).relative_to(site).as_posix()
                if name not in shared:shared[name]=pin(checked(path.read_bytes(),wheel_members[name]))
    return dict(schema="hepta-fresh5-new-capsule-v1",python=platform.python_version(),
        implementation=platform.python_implementation(),soabi=sysconfig.get_config_var("SOABI"),
        free_threaded=bool(sysconfig.get_config_var("Py_GIL_DISABLED")),
        libc=os.confstr("CS_GNU_LIBC_VERSION"),
        python_executable=pin(executable.read_bytes()),numpy_version=np.__version__,
        numpy_extension=pin(module.read_bytes()),numpy_module_path=str(module),
        numpy_package_path=str(package.parent),wheel_mapped_files=shared,
        dispatch=np.lib.introspect.opt_func_info(func_name="^(exp|tanh|add|subtract|multiply|divide)$",signature="float64"),
        mxcsr_hex=hex(csr),mxcsr_mode_bits=csr&0xe040,
        round_to_nearest=(csr&0x6000)==0,flush_to_zero=bool(csr&0x8000),
        denormals_are_zero=bool(csr&0x40),cpu_affinity=sorted(os.sched_getaffinity(0)),
        machine=platform.machine(),byteorder=sys.byteorder,numeric_reader=expected_reader)

def comparable(value):
    return {k:v for k,v in value.items() if k!="mxcsr_hex"}

def admit_public(observed,policy,site):
    if (observed["numpy_version"]!="2.3.5" or observed["byteorder"]!="little"
        or observed["machine"]!="x86_64" or len(observed["cpu_affinity"])!=1
        or observed["mxcsr_mode_bits"]!=0 or not observed["round_to_nearest"]
        or observed["flush_to_zero"] or observed["denormals_are_zero"]
        or observed["implementation"]!="CPython" or not observed["python"].startswith("3.13.")
        or observed["free_threaded"] or observed["soabi"]!=policy["soabi"]
        or Path(observed["numpy_package_path"]).resolve()!=Path(site).resolve()/"numpy"):
        raise ValueError("predeclared new fixed-wheel/RN/gradual/platform policy")
    expected={"exp":"dd","tanh":"dd","add":"ddd","subtract":"ddd","multiply":"ddd","divide":"ddd"}
    if set(observed["dispatch"])!=set(expected):
        raise ValueError("complete actual float64 ufunc dispatch record")
    for name,signature in expected.items():
        row=observed["dispatch"][name].get(signature)
        if (type(row) is not dict or type(row.get("current")) is not str or not row["current"]
            or type(row.get("available")) is not str or not row["available"]):
            raise ValueError("complete automatic dispatch observation")
