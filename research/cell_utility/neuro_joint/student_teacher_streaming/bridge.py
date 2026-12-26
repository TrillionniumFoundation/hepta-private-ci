"""Supply summaries only on demand to per-endpoint native state kept for one period."""
from contextlib import contextmanager
import ctypes as ct
from hashlib import sha256
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

from ..student_teacher_rollin import device as old

HERE=Path(__file__).parent
np,t,check,g=old.np,old.t,old.check,old.g


@contextmanager
def compiled():
    cc=Path(which("g++"))
    opts=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"stream.so"
        subprocess.run([cc,*opts,"stream.cc","-o",path],cwd=HERE,check=True)
        dll=ct.CDLL(str(path))
        raw,handle,num=ct.c_char_p,ct.c_void_p,ct.c_int
        u8=np.ctypeslib.ndpointer(np.uint8,flags="C_CONTIGUOUS")
        u16=np.ctypeslib.ndpointer(np.uint16,flags="C_CONTIGUOUS")
        dll.validate.argtypes=[raw,num,num]
        dll.key_for.argtypes=[num,num]
        dll.recover.argtypes=[raw,num,num,raw,num,u16,u8,u8,num,num,u8,u8]
        dll.historical=dll.suffix_history
        dll.historical.argtypes=[raw,num,raw,num,num,u16,u8,u16,u8,u8,u8,num,num,num,ct.POINTER(ct.c_int64)]
        dll.allocate_session.argtypes=[raw,num,raw,num,num]
        dll.allocate_session.restype=handle
        dll.release_session.argtypes=[handle]
        dll.release_session.restype=None
        dll.ask_session.argtypes=[handle,num,num,u8]
        dll.apply_session.argtypes=[handle,num,num,u16,u8,u8,u8,u8]
        meta=t.metadata(path.read_bytes())
        meta.update(flags=opts,compiler=sha256(cc.read_bytes()).hexdigest(),version=subprocess.check_output(
            [cc,"-dumpfullversion"]).decode().strip(),node=dll.node_bytes(),session=dll.session_bytes())
        yield dll,meta


@contextmanager
def allocate(model,tag,count):
    cfg=model.controls[tag]
    session=model.dll.allocate_session(model.packet,len(model.packet),cfg,len(cfg),count)
    check(session)
    try:
        yield session
    finally:
        model.dll.release_session(session)


def stream(model,tag,count,reader,*,offset=0,budget=4096,withdraw=None):
    check(tag in (None,0,75,90) and 0<count<=4096 and 0<=offset<=budget-count and budget in g.K)
    check(withdraw is None or (type(withdraw)==int and 0<=withdraw<=budget*64))
    sent=np.zeros((64,count),dtype=np.uint8)
    received=np.zeros_like(sent)
    used=np.zeros_like(sent)
    if tag is not None:
        valid=np.zeros(count,dtype=np.uint8)
        ranks=np.zeros((count,48),dtype=np.uint16)
        tags=np.zeros((count,48),dtype=np.uint8)
        initial=np.arange(offset*64,(offset+count)*64,64)
        with allocate(model,tag,count) as session:
            for j in range(64):
                check(model.dll.ask_session(session,j,count,sent[j])==1)
                if withdraw is not None:
                    sent[j,initial+j>=withdraw]=0
                requested=np.flatnonzero(sent[j])
                valid.fill(0)
                if len(requested):
                    rank,own=reader(initial[requested]+j)
                    check(rank.shape==own.shape==(len(requested),48))
                    check(rank.dtype==np.uint16 and own.dtype==np.uint8)
                    ranks[requested]=rank
                    tags[requested]=own
                    valid[requested]=1
                check(model.dll.apply_session(session,j,count,ranks,tags,valid,used[j],received[j])==1)
                check((received[j]<=valid).all())
    check(np.array_equal(used.astype(bool),(sent==2)&(received==1)))
    return tuple(x.T.reshape(-1) for x in (sent,received,used))
