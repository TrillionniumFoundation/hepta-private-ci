"""Compile the same paid endpoint update on pinned HIA and C with matched native ABI."""
from pathlib import Path
import os,subprocess,ctypes,struct
from hashlib import sha256
from time import perf_counter_ns as now
from ..direct_repeated.study import check


HERE = Path(__file__).resolve().parent


def build(dest):
    import hia_residual_probe as compiler
    tick = now()
    _,binary,pin = compiler.pinned_source(*(Path(os.environ[k]).resolve()
                                           for k in ("CHAIN","TOOL","CCHIA")))
    pinned = now()-tick
    from .generate import source
    raw = source()
    tick = now()
    hia,meta = compiler.build_kernel(raw,binary,dest)
    th = now()-tick
    tick = now()
    src = HERE/"request.c"
    cc = dest/"request.so"
    opts = ["-std=c11","-O3","-Wall","-Wextra","-Werror","-fPIC","-shared","-Wl,--build-id=none"]
    subprocess.run(["gcc",*opts,str(src),"-o",str(cc)],check=True,timeout=30)
    tc = now()-tick
    provenance = dict(binding=pin,driver=sha256(Path(compiler.__file__).read_bytes()).hexdigest(),
                      source=sha256(raw).hexdigest(),hia=meta,c=sha256(cc.read_bytes()).hexdigest(),
                      c_source=sha256(src.read_bytes()).hexdigest(),flags=opts,
                      gcc=subprocess.check_output(["gcc","--version"]).decode().splitlines()[0])
    functions = {}
    tick = now()
    for name,p in (("hia",hia),("c",cc)):
        fn = ctypes.CDLL(str(p)).f0
        fn.argtypes = [ctypes.c_void_p,ctypes.c_uint64]*3
        fn.restype = ctypes.c_uint64
        functions[name] = fn
    return functions,provenance,dict(hia_pin=pinned,hia_build=th,c_build=tc,load=now()-tick)


class Trial:
    def __init__(self,frame,room=56):
        self.guard = b"endpoint_guard"
        self.initial = frame,b"\xa5"*room,b"\x5a"*13
        self.buf = [ctypes.create_string_buffer(self.guard+v+self.guard) for v in self.initial]
        self.args = []
        for b,v in zip(self.buf,self.initial,strict=True):
            self.args.extend((ctypes.addressof(b)+len(self.guard),len(v)))

    def invoke(self,fn,expect):
        status,w = expect
        before,out,extra = self.initial
        ctypes.memset(self.args[2],0xa5,self.args[3])
        tick = now()
        answer = fn(*self.args)
        elapsed = now()-tick
        check(answer==status,"native status")
        result = out if status else struct.pack("<7Q",*w)+out[56:]
        for b,v in zip(self.buf,(before,result,extra),strict=True):
            check(b.raw==self.guard+v+self.guard+b"\0","result or guard")
        return elapsed
