"""A fixed-size native state per run with bounded measurement outputs. No oracle reads."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import subprocess
from time import perf_counter_ns,thread_time_ns

import numpy as np
import scipy

from ..student_teacher_onlinefit import native as n

s,check,PTR,I=n.s,n.s.check,n.PTR,n.I
HERE=Path(__file__).parent
MODES=("chol","woodbury","history","growing","freeze_after_one","initial_span")
OBS=np.dtype([(k,"<i4") for k in ("prior","rank","gained","hit","stored","full","invalid","frozen")]
             +[("memory","<i8"),("peak","<i8")])
DETAIL=np.dtype([*n.DT.descr,("cpu","<i8",(8,)),("wall","<i8",(8,)),
                 ("step_cpu","<i8",(5,)),("step_wall","<i8",(5,))])
SUFFIX=np.dtype([("q","<i4",(85,)),("f","<i4",(85,)),("code","<i4")])


def tick():
    return thread_time_ns(),perf_counter_ns()


def elapsed(stamp):
    a,b=tick()
    return a-stamp[0],b-stamp[1]


def build(folder):
    blas,=(Path(scipy.__file__).parent.parent/"scipy.libs").glob("libscipy_openblas-*.so")
    path=folder/"project.so"
    subprocess.run([*n.FLAGS,str(HERE/"grow.cc"),str(blas),"-Wl,-rpath,"+str(blas.parent),
                    "-o",str(path)],check=True,timeout=300)
    lib=ct.CDLL(str(path))
    for name,ret,args in (("start_model",PTR,[I]),("finish_model",None,[PTR]),
                          ("replace_exact",I,[PTR,PTR]),("extra_size",ct.c_size_t,[]),
                          ("report_size",ct.c_size_t,[]),("entry_size",ct.c_size_t,[]),
                          ("process",I,[PTR,I,PTR,I,PTR,PTR])):
        op=getattr(lib,name)
        op.argtypes=args
        op.restype=ret
    threads=ct.CDLL(str(blas)).scipy_openblas_get_num_threads
    threads.argtypes=[]
    threads.restype=I
    check(lib.report_size()==DETAIL.itemsize and lib.extra_size()==OBS.itemsize and threads()==1)
    return lib,dict(compiler=subprocess.check_output(["g++","--version"]).decode().splitlines()[0],
                    flags=n.FLAGS[1:],blas=blas.name,numpy=np.__version__,scipy=scipy.__version__,
                    memo_bytes=lib.entry_size(),threads=threads(),library=sha256(path.read_bytes()).hexdigest())


def rescue(lib,state,table,record):
    from transfer_domain.exact import exact_scaled
    gram,b=s.unpack(table,0)
    targets=exact_scaled(gram.tolist(),[b.tolist()],[[0]*s.w.N])[0]
    result=np.asarray(list(map(round,targets)),dtype=np.int64)
    check(max(abs(result))<=8*s.Q and record["fallback"]==3)
    target=result.astype("<i4")
    check(not lib.replace_exact(state,target.ctypes.data))
    record["q"][-1]=target
    record["f"][-1]=0
    record["code"][-1]=-3


def section(lib,state,edits,tables,freeze):
    length=len(edits)
    check(edits.dtype==np.dtype("<i2") and edits.shape==(length,s.w.SIZE)
          and edits.flags.c_contiguous and len(tables)==length and length>0)
    info=np.empty(length,dtype=DETAIL)
    extra=np.empty(length,dtype=OBS)
    info.view(np.uint8).fill(0)
    extra.view(np.uint8).fill(0)
    index=0
    stamp=tick()
    while index<length:
        marker=lib.process(state,length-index,edits[index:].ctypes.data,int(freeze),
                           info[index:].ctypes.data,extra[index:].ctypes.data)
        check(0<=marker<=length-index)
        if marker==0:
            break
        index+=marker
        rescue(lib,state,tables[index-1],info[index-1])
    rate=elapsed(stamp)
    check(np.all(np.isin(info["code"][:,5],[0,-2,-3,-4])))
    return info,extra,rate


def reduce_output(info):
    result=np.empty(len(info),dtype=SUFFIX)
    for key in SUFFIX.names:
        result[key]=info[key][:,5]
    return result.tobytes()


def fingerprint(info,extra):
    raw=info.view(np.uint8).reshape(len(info),DETAIL.itemsize)[:,:n.DT.itemsize]
    return sha256(raw.tobytes()+extra.tobytes()).hexdigest()


def traits(info,extra):
    codes=info["code"]
    check(np.all(extra["gained"]>=0))
    return [len(info),int(info["changed"].sum()),int(extra["rank"][-1]),int(extra["gained"].sum()),
            int((extra["gained"]>0).sum()),int((codes[:,0]==0).sum()),int((codes[:,1]==0).sum()),
            int((info["fallback"]>0).sum()),int((info["fallback"]==3).sum()),int(info["reset"].sum()),
            int(extra["invalid"].sum()),int(extra["hit"].sum()),int(extra["stored"][-1]),
            int(extra["memory"][-1]),int(extra["peak"].max())]


def exercise(lib):
    # Initial records use coordinate zero only. The next slot activates coordinate one.
    edits=np.zeros((2,s.w.SIZE),dtype="<i2")
    edits[0,0]=edits[0,-s.w.N]=1
    edits[1,s.w.N]=edits[1,1-s.w.N]=1
    tables=edits.cumsum(axis=0,dtype=np.int64)
    summary={}
    for j,name in enumerate(MODES):
        state=lib.start_model(j)
        check(bool(state))
        try:
            info,extra,_=section(lib,state,edits,tables,False)
            check(tuple(info["q"][1,5,:2])==(round(s.Q/5),)*2)
            if j==5:
                check(info["fallback"][1]==1)
            if j==3:
                check(extra["gained"][1]==1 and info["fallback"][1]==0)
            summary[name]=traits(info,extra)
        finally:
            lib.finish_model(state)
    return summary
