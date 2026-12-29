"""Checked CPU adapter. Read pre-feedback means, and retain only updates with known y."""
from hashlib import sha256
from pathlib import Path
import ctypes as ct
import numpy as np

U = 1 << 20


class Native:
    def __init__(self, folder):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source = Path(__file__).with_name("adapt.hepta").read_bytes()
        path = Path(folder)/"adapt.so"
        built = build_core(assemble_program(source),path,backend="native",kind="shared",
                foreign_buffer_exports=(("write_child",65536),("fold_feedback",65536)))
        if not built["ok"] or built["artifact_sha256"] != sha256(path.read_bytes()).hexdigest():
            raise ValueError("HIA native build")
        self.report = {k:built[k] for k in ("profile","target","core_sha256","artifact_sha256",
                                         "artifact_bytes","machine_text_bytes","implementation_sha256")}
        self.report["source_sha256"] = sha256(source).hexdigest()
        self.lib = ct.CDLL(str(path.resolve()))
        for func in (self.lib.write_child,self.lib.fold_feedback):
            func.argtypes = (ct.c_void_p,ct.c_uint64)*2+(ct.c_uint64,)
            func.restype = ct.c_uint64

    def fold(self,w,p,y=None):
        if (len(w) not in (2,6) or len(w)!=len(p) or
            any(type(a)!=int or not 1<=a<=U for a in w) or
            any(type(a)!=int or not 0<=a<=U for a in p) or
            (y is not None and (type(y)!=int or y not in (0,1)))):
            raise ValueError("feedback domain")
        src = np.array(list(zip(w,p)),dtype="<u8")
        dst = np.zeros(src.size+1,dtype="<u8")
        status = self.lib.fold_feedback(src.ctypes.data,src.nbytes,dst.ctypes.data,dst.nbytes,(y or 0)*U)
        actual = list(map(int,dst[:-1:2]))
        mean = int(dst[-1])
        if (status or mean!=sum(a*b for a,b in zip(w,p))//sum(w) or
                actual != [max(1,a-a*abs(v-(y or 0)*U)//U) for a,v in zip(w,p)]):
            raise ArithmeticError("HIA update differs")
        return mean, actual if y is not None else None

    def write(self,w,p):
        if (w.ndim!=1 or w.size not in (1024,2048,2560) or w.dtype!="<f4" or
            type(p)!=int or not 0<=p<=U):
            raise ValueError("PRED layout")
        src = w.view("<u4").astype("<u8")
        e = (src>>23)&255
        if np.any((e==255)|((e<5)&((src&0x7fffffff)!=0))):
            raise ValueError("requires normal parent and child or signed zero")
        dst = np.empty(len(src)+1,dtype="<u8")
        status = self.lib.write_child(src.ctypes.data,src.nbytes,dst.ctypes.data,dst.nbytes,p)
        if status or dst.max()>0xffffffff:
            raise ArithmeticError("HIA word")
        row = dst.astype("<u4").view("<f4")
        reference = np.r_[w/np.float32(16),np.float32(1/32+15*p/(16*U))]
        if row.tobytes()!=reference.tobytes():
            raise ArithmeticError("HIA F32 row differs")
        return row
