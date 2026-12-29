"""One isolated HIA v9 native worker, synchronously serving a test-only Cell owner."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import resource
import struct
import sys

EXPORT='temporal_v2_step_be'
LIBRARY='0e44cf874c9d1a246cfe5390457887d8f1fede1cc41b061aa53f6c38200769e8'
INPUT=40
OUTPUT=24
WIDTH=8
F=1<<37


def ensure(ok,why):
    if not ok:
        raise RuntimeError(why)


def load(path):
    data=path.read_bytes()
    ensure(sha256(data).hexdigest()==LIBRARY,'library identity')
    fn=getattr(ct.CDLL(str(path.resolve())),EXPORT)
    fn.argtypes=(ct.c_void_p,ct.c_uint64)*2
    fn.restype=ct.c_uint64
    return fn


def step(fn,src):
    ensure(len(src)==INPUT,'frame size')
    old=int.from_bytes(src[:16],'big',signed=True)
    drive,tau,dt=struct.unpack_from('>qQQ',src,16)
    ensure(abs(old)<=1<<64 and abs(drive)<=1<<27 and 1<=tau<=86_400_000_000 and dt>0,'domain')
    left=b'\x5f'+src+b'\x41'*8
    right=b'\x42'*3+b'\x55'*OUTPUT+b'\xee'*7
    x=ct.create_string_buffer(left,len(left))
    y=ct.create_string_buffer(right,len(right))
    status=fn(ct.addressof(x)+1,INPUT,ct.addressof(y)+3,OUTPUT)
    ensure(status==0 and x.raw==left and y.raw[:3]==right[:3] and y.raw[-7:]==right[-7:],'native status or guard')
    return y.raw[3:-7]


def run(path,source,sink):
    fn=load(path)
    sink.write(bytes.fromhex(LIBRARY))
    sink.flush()
    transcript=sha256()
    n=0
    while True:
        request=source.read(WIDTH*INPUT)
        if not request:
            break
        ensure(len(request)==WIDTH*INPUT and n<1_000_000,'request')
        response=b''.join(step(fn,request[i:i+INPUT]) for i in range(0,len(request),INPUT))
        transcript.update(request+response)
        n+=WIDTH
        sink.write(response)
        sink.flush()
    sink.write(struct.pack('>Q',n)+transcript.digest())
    sink.flush()


if __name__=='__main__':
    resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
    # Use buffered reads so a fragmented pipe write is never interpreted as a short message.
    run(Path(sys.argv[0]).with_name('trace.so'),sys.stdin.buffer,sys.stdout.buffer)
