"""Single-thread OpenBLAS. Authenticated input provenance is outside the numerical kernel."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import subprocess

import numpy as np
import scipy

from . import stream as s

I,L=ct.c_int32,ct.c_int64
V=I*s.w.N
PTR=ct.c_void_p
FLAGS=["g++","-std=c++20","-Wextra","-Wall","-Werror","-O3","-ffp-contract=off","-fPIC","-shared"]
METHODS=("chol","woodbury","accelerated","cg","initial_chol_cg")
CHECKS=(8,32,128,512,2048)
PARTS=("apply","boot","direct","iterative","verify","recompute","refine","reset")
DT=np.dtype([("q","<i4",(6,s.w.N)),("f","<i4",(6,s.w.N)),("code","<i4",(6,)),
             ("products","<i4",(5,)),("preconditioners","<i4",(5,)),
             *[(k,"<i4") for k in ("changed","rank","used","fallback","reset","failure")]])


class Report(ct.Structure):
    _fields_=[("q",V*6),("f",V*6),("code",I*6),("products",I*5),("preconditioners",I*5),
              *[(k,I) for k in ("changed","rank","used","fallback","reset","failure")],
              ("cpu",L*8),("wall",L*8),("step_cpu",L*5),("step_wall",L*5)]


def build(folder):
    library,=(Path(scipy.__file__).parent.parent/"scipy.libs").glob("libscipy_openblas-*.so")
    destination=folder/"updates.so"
    subprocess.run([*FLAGS,str(s.HERE/"kernel.cc"),str(library),"-Wl,-rpath,"+str(library.parent),
                    "-o",str(destination)],check=True,timeout=240)
    info=dict(compiler=subprocess.check_output(["g++","--version"]).decode().splitlines()[0],
              flags=FLAGS[1:],numpy=np.__version__,scipy=scipy.__version__,blas=library.name,
              source=sha256((s.HERE/"kernel.cc").read_bytes()).hexdigest(),
              binary=sha256(destination.read_bytes()).hexdigest())
    lib=ct.CDLL(str(destination))
    for name,result,args in (("report_size",ct.c_size_t,[]),("begin_stream",PTR,[I]),
                             ("end_stream",None,[PTR]),("update_stream",I,[PTR,PTR,ct.POINTER(Report)]),
                             ("admit_precise",I,[PTR,PTR]),("check_bound",I,[PTR,PTR,PTR])):
        fn=getattr(lib,name)
        fn.restype=result
        fn.argtypes=args
    s.check(lib.report_size()==ct.sizeof(Report) and Report.cpu.offset==DT.itemsize)
    blas=ct.CDLL(str(library))
    threads=blas.scipy_openblas_get_num_threads
    threads.argtypes=[]
    threads.restype=I
    s.check(threads()==1)
    warm=lib.begin_stream(0)
    try:
        sample=np.zeros(s.w.SIZE,dtype="<i2")
        stats=Report()
        s.check(not lib.update_stream(warm,sample.ctypes.data,ct.byref(stats)) and stats.code[5]==0)
    finally:
        lib.end_stream(warm)
    return lib,dict(**info,threads=threads())


def fallback(lib,state,rep,table):
    # This path runs another fresh cold solution. The offline oracle is never consulted.
    from transfer_domain.exact import exact_scaled
    gram,b=s.unpack(table,0)
    head=exact_scaled(gram.tolist(),[b.tolist()],[[0]*s.w.N])[0]
    q=np.array(list(map(round,head)),dtype=np.int64)
    s.check(max(abs(q))<=8*s.Q and rep.fallback==3)
    native=q.astype("<i4")
    s.check(lib.admit_precise(state,native.ctypes.data)==0)
    rep.q[-1][:]=native.tolist()
    rep.f[-1][:]=[0]*s.w.N
    rep.code[-1]=-3


def execute(lib,kind,edits,tables):
    s.check(edits.dtype==np.dtype("<i2") and edits.shape==(len(tables),s.w.SIZE)
            and edits.flags.c_contiguous)
    records=np.empty(len(edits),dtype=DT)
    cpu=np.zeros((len(edits),8),dtype=np.int64)
    wall=np.zeros_like(cpu)
    sc=np.zeros((len(edits),5),dtype=np.int64)
    sw=np.zeros_like(sc)
    started=s.clock.now()
    state=lib.begin_stream(METHODS.index(kind))
    s.check(bool(state))
    rationals=[]
    try:
        for j,row in enumerate(edits):
            rep=Report()
            status=lib.update_stream(state,row.ctypes.data,ct.byref(rep))
            s.check(status in (0,1))
            if status:
                tick=s.clock.now()
                fallback(lib,state,rep,tables[j])
                rationals.append(s.clock.timing(tick))
            records[j]=np.frombuffer(rep,dtype=DT,count=1)[0]
            cpu[j]=rep.cpu
            wall[j]=rep.wall
            sc[j]=rep.step_cpu
            sw[j]=rep.step_wall
    finally:
        lib.end_stream(state)
    total=s.clock.timing(started)
    def parts(values):
        return {k:int(x) for k,x in zip(PARTS,values.sum(axis=0),strict=True)}
    def cumulative(values):
        # Include early acceptances at all later budgets.
        return np.maximum.accumulate(values,axis=1).sum(axis=0).tolist()
    return records,dict(overall=total,exact=rationals,cpu=parts(cpu),wall=parts(wall),
                        step_cpu=cumulative(sc),step_wall=cumulative(sw))
