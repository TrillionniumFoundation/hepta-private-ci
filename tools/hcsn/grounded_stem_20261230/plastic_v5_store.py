"""V5 append-only laboratory adapter. All write targets are new, disposable directories."""
from hashlib import sha256
import os
from pathlib import Path
import signal
from struct import pack,unpack
from time import monotonic_ns as clock

if __package__:
    from . import plastic_v4_hybrid as h
else:
    import plastic_v4_hybrid as h

need=h.need
NAMES=("content.dat","witness.dat","tips.dat")
MAGIC=b"HCAPP501"
MAX=96
MAX_CONTENT=48+96*(131072+37)
STOPS=tuple(f"{k}_{phase}" for k in ("content","witness","tip")
            for phase in ("partial","written","synced"))+("ack",)


def chain(i,previous,offset,data,witness):
    need(0<=i<=MAX and len(previous)==32 and 0<offset<=MAX_CONTENT and len(witness)==112,
         "invalid record")
    parts=MAGIC+pack(">QQ",i,offset)+previous+sha256(data).digest()+witness
    return pack(">Q",offset)+sha256(parts).digest()


def head(data,witness):
    need(len(data) in (40,48) and len(witness)==112,"headers")
    return (data,witness,MAGIC+chain(0,bytes(32),len(data),data,witness))


def next_record(anchor,data,witness):
    index,tip=anchor
    need(len(tip)==40 and 0<=index<MAX,"invalid anchor")
    end=unpack(">Q",tip[:8])[0]+len(data)
    return (data,witness,chain(index+1,tip[8:],end,data,witness))


def cursor(index,group):
    return index,group[2][-40:]


def load(folder):
    fields=[]
    for name,limit in zip(NAMES,(MAX_CONTENT,112*(MAX+1),8+40*(MAX+1)),strict=True):
        with (folder/name).open("rb",buffering=0) as f:
            raw=f.read(limit+1)
        need(len(raw)<=limit,"file limit")
        fields.append(raw)
    return tuple(fields)


def local_tail(files):
    """A complete record on disk need not have been acknowledged to the client."""
    tips=files[2]
    need(len(tips)>=48 and (len(tips)-8)%40==0,"incomplete tip")
    return (len(tips)-48)//40,tips[-40:]


def lengths(anchor):
    i,tip=anchor
    need(type(i) is int and 0<=i<=MAX and len(tip)==40,"bad external cursor")
    offset=unpack(">Q",tip[:8])[0]
    need(40<=offset<=MAX_CONTENT,"bad offset")
    return offset,(i+1)*112,8+(i+1)*40


def recover(files,anchor,strict=True,decode=True):
    """Reject short acknowledged data. Prefix mode explicitly reports newer surplus."""
    n,tip=anchor
    expected=lengths(anchor)
    excess=tuple(len(x)-k for x,k in zip(files,expected,strict=True))
    need(min(excess)>=0,"lost acknowledged data")
    need(not strict or max(excess)==0,"unacknowledged or torn tail")
    data,witness,tips=(x[:k] for x,k in zip(files,expected,strict=True))
    need(tips[:8]==MAGIC and tips[-40:]==tip,"wrong tip")
    start=0
    previous=bytes(32)
    for i in range(n+1):
        record=tips[8+40*i:48+40*i]
        end=unpack(">Q",record[:8])[0]
        need(start<end<=len(data) and (i or end in (40,48)),"bad record range")
        need(record==chain(i,previous,end,data[start:end],witness[112*i:112*(i+1)]),
             "chain mismatch")
        previous=record[8:]
        start=end
    need(start==len(data),"wrong endpoint")
    raw=h.restore(data,witness,n) if decode else data
    return raw,witness,excess


def measure():
    return dict(writes=0,bytes=0,write_ns=0,file_syncs=0,file_sync_ns=0,
                dir_syncs=0,dir_sync_ns=0)


def sync(fd,m,directory=False):
    before=clock()
    os.fsync(fd)
    kind="dir_sync" if directory else "file_sync"
    m[kind+"_ns"]+=clock()-before
    m[kind+"s"]+=1


def store(fd,data,m):
    view=memoryview(data)
    while view:
        before=clock()
        wrote=os.write(fd,view)
        m["write_ns"]+=clock()-before
        need(wrote>0,"short write")
        m["writes"]+=1
        m["bytes"]+=wrote
        view=view[wrote:]


def close_all(fds):
    for fd in fds:
        os.close(fd)


def open_all(folder):
    return [os.open(folder/name,os.O_WRONLY|os.O_APPEND) for name in NAMES]


def create(folder,headers,m,durable=True):
    folder.mkdir(mode=0o700,exist_ok=False)
    for name,blob in zip(NAMES,headers,strict=True):
        fd=os.open(folder/name,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        try:
            store(fd,blob,m)
            if durable:
                sync(fd,m)
        finally:
            os.close(fd)
    if durable:
        sync_dirs(folder,m)


def sync_dirs(folder,m):
    for path in (folder,folder.parent):
        fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
        try:
            sync(fd,m,True)
        finally:
            os.close(fd)


def die():
    # Only the current disposable forked writer ever calls this function.
    os.kill(os.getpid(),signal.SIGKILL)
    os._exit(97)


def append(fds,group,m,durable=True,stop=None):
    for k,(fd,blob) in enumerate(zip(fds,group,strict=True)):
        if stop==3*k:
            store(fd,blob[:len(blob)//2],m)
            die()
        store(fd,blob,m)
        if stop==3*k+1:
            die()
        if durable:
            sync(fd,m)
        if stop==3*k+2:
            die()


def interrupt(folder,group,stop):
    """One fresh writer. It never sends a receipt before the final fsync returns."""
    need(0<=stop<10,"stop")
    r,w=os.pipe()
    pid=os.fork()
    if pid==0:
        try:
            os.close(r)
            fds=open_all(folder)
            append(fds,group,measure(),True,stop)
            need(stop==9 and os.write(w,group[-1])==40,"notification")
            die()
        except BaseException:
            os._exit(98)
    os.close(w)
    try:
        reply=os.read(r,80)
    finally:
        os.close(r)
    child,status=os.waitpid(pid,0)
    need(child==pid and os.WIFSIGNALED(status) and os.WTERMSIG(status)==signal.SIGKILL,
         "writer did not terminate as expected")
    need(reply==(group[-1] if stop==9 else b""),"unexpected receipt")
    return reply


def repair_test_copy(folder,anchor):
    """Explicit repair only on a lab copy. Caller must already have checked the prefix."""
    m=measure()
    for name,count in zip(NAMES,lengths(anchor),strict=True):
        path=folder/name
        size=path.stat().st_size
        need(size>=count,"cannot repair missing bytes")
        if size!=count:
            fd=os.open(path,os.O_WRONLY)
            try:
                os.ftruncate(fd,count)
                sync(fd,m)
            finally:
                os.close(fd)
    return m["file_syncs"]
