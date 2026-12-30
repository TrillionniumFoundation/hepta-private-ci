"""Bind one immutable descriptor once and amortize checked frame production."""
import ctypes as ct
from pathlib import Path
import subprocess
import sysconfig
import tempfile
from reader import HERE, ROLES, _ROLES, c_header, canon, check


class Producer:
    def __init__(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            p=Path(d)
            (p/"rows.h").write_text(c_header(),encoding="ascii")
            (p/"fastseal.c").write_bytes((HERE/"fastseal.c").read_bytes())
            subprocess.run(["gcc","-std=c11","-Wall","-Werror","-O3","-fPIC","-shared",
                            "-I"+sysconfig.get_path("include"),"fastseal.c","-o","fastseal.so"],cwd=p,check=True)
            self.file_bytes=(p/"fastseal.so").stat().st_size
            lib=ct.PyDLL(str(p/"fastseal.so"))
            self.fn=lib.pack_checked
            self.fn.argtypes=[ct.py_object,ct.c_uint32]
            self.fn.restype=ct.py_object

    def bind(self,expected,descriptor):
        check(type(expected) is str and expected in ROLES,"role")
        k=ROLES.index(expected)
        check(type(descriptor) is dict and canon(descriptor)==_ROLES[k],"descriptor")
        def pack(records):
            return self.fn(records,k)
        return pack
