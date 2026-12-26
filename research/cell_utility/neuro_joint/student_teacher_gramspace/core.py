"""Native comparison. Data labels and observation times stay outside the selection routine."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import subprocess

import numpy as np
import scipy

from ..student_teacher_subspace import core as old

s,n,check=old.s,old.n,old.check
HERE=Path(__file__).parent
PTR,I=old.PTR,old.I
ITEM=np.dtype([(k,"<i4") for k in ("active","reduced","tested","hit","miss","lines","stored","failed")]
              +[(k,"<i8") for k in ("allocated","peak","cpu","wall")])
KINDS=("dense","active","proportional","small_dense","small_proportional","history")
SIZES=(1,2,4,8,12,24)
BLOCKS=4
PASSES=6
tick,elapsed=old.tick,old.elapsed


def build(folder):
    blas,=(Path(scipy.__file__).parent.parent/"scipy.libs").glob("libscipy_openblas-*.so")
    path=folder/"axes.so"
    subprocess.run([*n.FLAGS,str(HERE/"axes.cc"),str(blas),"-Wl,-rpath,"+str(blas.parent),
                    "-o",str(path)],check=True,timeout=300)
    lib=ct.CDLL(str(path))
    for name,result,args in (("start_group",PTR,[I,I]),("end_group",None,[PTR]),
                             ("group_exact",I,[PTR,I,PTR]),("group_batch",I,[PTR,I,PTR,PTR,PTR,PTR]),
                             ("report_size",ct.c_size_t,[]),("usage_size",ct.c_size_t,[]),
                             ("cache_bytes",ct.c_size_t,[])):
        op=getattr(lib,name)
        op.argtypes=args
        op.restype=result
    threads=ct.CDLL(str(blas)).scipy_openblas_get_num_threads
    threads.argtypes=[]
    threads.restype=I
    check(lib.report_size()==old.DETAIL.itemsize and lib.usage_size()==ITEM.itemsize and threads()==1)
    return lib,dict(compiler=subprocess.check_output(["g++","--version"]).decode().splitlines()[0],
                    flags=n.FLAGS[1:],blas=blas.name,numpy=np.__version__,scipy=scipy.__version__,
                    entry=lib.cache_bytes()//32,threads=1,library=sha256(path.read_bytes()).hexdigest())


def stream(k,workers,slots,edits):
    boot=np.zeros((k,s.w.SIZE),dtype=np.int64)
    for who,item in workers.items():
        boot[(who-1)%k]+=item.bases[0]
    check(boot.min()>=0 and boot.max()<=32767 and np.array_equal(boot.sum(axis=0),edits[0]))
    commands=s.requests(slots)
    where=[(cmd[5]-1)%k for cmd in commands[1:]]
    route=np.asarray([*range(k),*(where*BLOCKS)],dtype=np.uint8)
    data=np.concatenate([boot.astype("<i2"),*([edits[1:]]*BLOCKS)])
    check(len(data)==len(route)==k+432*BLOCKS)
    return data,route


def recover(lib,state,raw,groups,row):
    from transfer_domain.exact import exact_scaled
    who=int(groups[-1])
    current=raw[groups==who].sum(axis=0,dtype=np.int64)
    gram,b=s.unpack(current,0)
    right=exact_scaled(gram.tolist(),[b.tolist()],[[0]*s.w.N])[0]
    q=np.array(list(map(round,right)),dtype=np.int64)
    check(max(abs(q))<=8*s.Q and row["fallback"]==3)
    answer=q.astype("<i4")
    check(not lib.group_exact(state,who,answer.ctypes.data))
    row["q"][5]=answer
    row["f"][5]=0
    row["code"][5]=-3


def play(lib,kind,k,data,route):
    check(data.flags.c_contiguous and route.flags.c_contiguous and data.dtype==np.dtype("<i2"))
    check(route.dtype==np.uint8 and len(route)==len(data) and data.shape[1]==s.w.SIZE)
    check(k>0 and int(route.max())<k and route[:k].tolist()==list(range(k)))
    info=np.empty(len(data),dtype=old.DETAIL)
    costs=np.empty(len(data),dtype=ITEM)
    info.view(np.uint8).fill(0)
    costs.view(np.uint8).fill(0)
    index=0
    start=tick()
    state=lib.start_group(KINDS.index(kind),k)
    check(state)
    try:
        while index<len(data):
            done=lib.group_batch(state,len(data)-index,data[index:].ctypes.data,route[index:].ctypes.data,
                                 info[index:].ctypes.data,costs[index:].ctypes.data)
            check(0<=done<=len(data)-index)
            if done==0:
                break
            index+=done
            begin=tick()
            recover(lib,state,data[:index],route[:index],info[index-1])
            cpu,wall=elapsed(begin)
            costs["cpu"][index-1]+=cpu
            costs["wall"][index-1]+=wall
    finally:
        lib.end_group(state)
    clocks=elapsed(start)
    check(np.all(np.isin(info["code"][:,5],[0,-2,-3,-4])))
    return info,costs,clocks


def paired():
    # Same column norms, same RHS. A hidden cross-term changes the true solution.
    g=np.zeros((2,s.w.SIZE),dtype="<i2")
    g[0,0]=g[0,s.w.N]=2
    g[0,-s.w.N:-s.w.N+2]=1
    g[1,1]=1
    return g,np.zeros(2,dtype=np.uint8)


def collision(lib):
    summary={}
    for name in KINDS:
        rows,usage,_=play(lib,name,1,*paired())
        for j,scale in enumerate((6,7)):
            check(tuple(rows["q"][j,5,:2])==(round(s.Q/scale),)*2)
        if name.startswith("small_"):
            check(usage["tested"][1]==usage["miss"][1]==1 and usage["hit"][1]==0)
        summary[name]=int(usage["miss"][1])
    return summary
