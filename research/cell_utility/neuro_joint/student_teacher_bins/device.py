"""Read each endpoint's two authorized historical summaries under a preselected roster."""
from contextlib import contextmanager
import ctypes as ct
from hashlib import sha256
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from . import price as p
from ..student_teacher_rollin import device as old

np,check,t,g=old.np,old.check,old.t,p.g
HERE=p.HERE
SPEC=1290,4096,0


@contextmanager
def compiled():
    cc=Path(which("g++"))
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        output=Path(tmp)/"admit.so"
        subprocess.run([cc,*flags,"receiver.cc","-o",output],cwd=HERE,check=True)
        dll=ct.CDLL(str(output))
        integer,raw=ct.c_int,ct.c_char_p
        ptr=lambda x:np.ctypeslib.ndpointer(x,ndim=1,flags="C_CONTIGUOUS")
        u16,u8=ptr(np.uint16),ptr(np.uint8)
        dll.validate.argtypes=[raw,integer,integer]
        dll.key_for.argtypes=[integer,integer]
        dll.historical=dll.split_history
        dll.historical.argtypes=[raw,integer,raw,integer,integer,u16,u8,u16,u8,u8,u8,integer,integer,
                                 integer,ct.POINTER(ct.c_int64)]
        dll.all_terms.argtypes=[raw,integer,raw,integer,integer,u16,u8,ptr(np.int32)]
        meta=t.metadata(output.read_bytes())
        meta.update(flags=flags,compiler=sha256(cc.read_bytes()).hexdigest(),matrix=dll.matrix_size(),
                    version=subprocess.check_output([cc,"-dumpfullversion"]).decode().strip())
        yield dll,meta


def roster():
    data=p.read("price")
    check(data["files"]=={k:sha256((HERE/k).read_bytes()).hexdigest() for k in p.FILES})
    design=p.read("design")
    record=design["records"][design["chosen"]]
    axes,score=p.a.unpack(record)
    check(data["version"]==record["width"]==13 and record["shape"]==[9,8])
    body=bytes.fromhex(record["packet"])
    table={}
    digest=sha256()
    for n in p.N:
        for k in g.K:
            for delta in g.DROP:
                row=data["records"][str(n)]["application"][str(k)][str(delta)]
                cfg=g.HEADER.pack(13,delta,n,k,*row["cuts"])+body
                check(len(cfg)==166)
                table[n,k,delta]=cfg
                digest.update(cfg)
    check(data["config"]==digest.hexdigest() and len(table)==175)
    return table,axes,score


def install(dll,packet):
    check(sha256(packet).hexdigest()==p.read("../student_teacher_duo/selection")["packet"]["digest"])
    check(dll.validate(packet,len(packet),535)==0)
    registry,axes,score=roster()
    return SimpleNamespace(dll=dll,packet=packet,tables={"166":registry},axes=axes,score=score)


def consistent(fields,n):
    # Simulation cross-check. Actual devices only require their own pair.
    if len(fields)!=48 or not 1<=n<=4096:
        return False
    for row in fields:
        if len(row)!=6 or any(a.shape!=(2*n,) for a in row):
            return False
        if not (row[4]==1).all() or not (row[5]==1).all():
            return False
    tags=np.stack([z[3] for z in fields],axis=1)
    if not ((0<=tags)&(tags<4)).all():
        return False
    peers=np.stack([z[2] for z in fields],axis=1)
    masks=[tags<i for i in range(1,4)]
    a,b,c=[v.sum(axis=1,keepdims=True)-v for v in masks]
    return np.array_equal(peers,a+b*(b+1)//2+c*(c+1)*(c+2)//6)


def recommend(model,key,wire,fields,grant):
    if grant.history is not True or grant.current is not True:
        return 0,0
    if key not in model.tables["166"] or model.tables["166"][key]!=wire:
        return 0,0
    if type(grant.drift)!=int or not 0<=grant.drift<=key[2] or not consistent(fields,key[0]):
        return 0,0
    return old.admit(model,key,wire,fields,grant)
