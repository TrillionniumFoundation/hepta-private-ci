from pathlib import Path
from hashlib import sha256
import ctypes as ct
import numpy as np

Q = 1<<24
F = 1<<34
N = 151


def need(ok,msg):
    if not ok:
        raise ValueError(msg)


def sha(b):
    return sha256(b).hexdigest()


class Native:
    def __init__(self,folder):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        path=Path(folder)/"anchor.so"
        src=Path(__file__).with_name("theta.hepta").read_bytes()
        built=build_core(assemble_program(src),path,backend="native",kind="shared",
                  foreign_buffer_exports=(("repair",65536),("read_theta",65536)))
        need(built["ok"] and built["artifact_sha256"]==sha(path.read_bytes()),"kernel identity")
        self.report={k:built[k] for k in ("profile","target","core_sha256","artifact_sha256",
                               "artifact_bytes","machine_text_bytes","implementation_sha256")}
        self.report["source_sha256"]=sha(src)
        self.lib=ct.CDLL(str(path.resolve()))
        for f,n in ((self.lib.repair,2),(self.lib.read_theta,3)):
            f.argtypes=(ct.c_void_p,ct.c_uint64)*n
            f.restype=ct.c_uint64

    def repair(self,w,delta):
        for v in (w,delta):
            need(v.shape==(N,) and v.dtype=="<i8" and np.all((v>=-Q)&(v<=Q)),"edit type")
        need(w.min()>=0 and np.all((w+delta)>=0) and int((w+delta).sum())==Q,"simplex")
        src=np.array([w,delta+Q],dtype="<u8").T.copy()
        out=np.empty(N+1,dtype="<u8")
        status=self.lib.repair(src.ctypes.data,src.nbytes,out.ctypes.data,out.nbytes)
        need(not status and out[-1]==Q and np.array_equal(w+delta,out[:-1].view("<i8")),"write")
        return out[:-1].copy()

    def run(self,w,h):
        need(w.dtype=="<u8" and w.shape==(N,) and w.flags.c_contiguous and
             w.max()<=Q and sum(map(int,w))==Q,"weight domain")
        need(h.dtype=="<u8" and h.ndim==2 and h.shape[1]==N and h.flags.c_contiguous and
             h.shape[0]>=1 and h.max()<=F,"feature domain")
        out=np.empty((len(h),2),dtype="<u8")
        for x,t in zip(h,out):
            status=self.lib.read_theta(w.ctypes.data,w.nbytes,x.ctypes.data,x.nbytes,t.ctypes.data,t.nbytes)
            need(not status,"readout status")
        # Every term is nonnegative and the sum is at most Q*F = 2^58.
        need(np.array_equal(out[:,0],h@w) and np.array_equal(out[:,1],((h*w)//F).sum(1)),"readout parity")
        return out
