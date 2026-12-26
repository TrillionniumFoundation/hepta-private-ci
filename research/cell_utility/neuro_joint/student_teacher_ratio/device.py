"""Run the ordered two-step table from a pinned roster."""
from contextlib import contextmanager
import ctypes as ct
from hashlib import sha256
from pathlib import Path
from shutil import which
import struct
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from ..student_teacher_survey import device as old

HERE=Path(__file__).parent
np,t,check=old.np,old.t,old.check


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/"pair.so"
        subprocess.run([compiler,*flags,"receiver.cc","-o",target],cwd=HERE,check=True)
        meta=t.metadata(target.read_bytes())
        meta.update(flags=flags,compiler=sha256(compiler.read_bytes()).hexdigest(),
                    version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip())
        dll=ct.CDLL(str(target))
        raw,num=ct.c_char_p,ct.c_int
        u8=np.ctypeslib.ndpointer(np.uint8,flags="C_CONTIGUOUS")
        u16=np.ctypeslib.ndpointer(np.uint16,flags="C_CONTIGUOUS")
        dll.key_for.argtypes=[num,num]
        dll.ratio_history.argtypes=[raw,num,raw,num,num,u16,u8,u16,u8,u8,u8,num,num,num,ct.POINTER(ct.c_int64)]
        yield SimpleNamespace(historical=dll.ratio_history,key_for=dll.key_for),meta


def assemble(n,k,shift,cut,body):
    return struct.pack("<BBHIqq",9,shift,n,k,*cut)+body


def roster(spec,blob):
    result={}
    digest=sha256()
    for n in (16,64,256,1024,1653,4096):
        for k in old.g.K:
            for shift in old.g.DROP:
                row=spec["records"][str(n)]["application"][str(k)][str(shift)]
                data=assemble(n,k,shift,row["cuts"],blob)
                check(len(data)==166)
                digest.update(data)
                result[n,k,shift]=data
    check(digest.hexdigest()==spec["config"])
    return result
