"""Pure integer reference and checked borrowed-buffer calls for the interval protocol."""
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import struct

JOIN, PICK = 826886728,826493512
OFFSET = 1<<31
TOP = (1<<32)-1
CAP = 1<<30
MAX = 4096
WORD = struct.Struct("<Q")
PAIR = struct.Struct("<QQ")
HEAD = struct.Struct("<QQQQQ")
CHOOSE = struct.Struct("<QQQ")


def check(ok,why):
    if not ok:
        raise ValueError(why)


def proposal(scope,width,margin,records):
    return HEAD.pack(JOIN,scope,width,len(records),margin)+b"".join(HEAD.pack(*r) for r in records)


def selection(bounds,candidates):
    check(len(bounds)%16==0,"pairs")
    return CHOOSE.pack(PICK,len(bounds)//16,len(candidates))+bounds+b"".join(
        PAIR.pack(*r) for r in candidates)


def solve(payload,out,work):
    if len(payload)<HEAD.size:
        return 1,b""
    magic,scope,d,n,m = HEAD.unpack_from(payload)
    if (magic!=JOIN or not scope or not 1<=d<=MAX or n>MAX or not 1<=m<=1<<24
        or len(payload)!=40*(n+1)):
        return 1,b""
    if min(out,work)<d*16:
        return 4,b""
    low,high = [0]*d,[CAP]*d
    for g,k,dirn,x,y in HEAD.iter_unpack(payload[40:]):
        if g!=scope or k>=d or dirn not in (1,2) or max(x,y)>TOP:
            return 2,b""
        if dirn==1:
            low[k] = max(low[k],y-x+m)
        else:
            high[k] = min(high[k],y-x-m)
        if low[k]>high[k]:
            return 3,b""
    return 0,b"".join(PAIR.pack(l,r) for l,r in zip(low,high,strict=True))


def pick(payload,out,work):
    if len(payload)<24:
        return 1,b""
    magic,d,n = CHOOSE.unpack_from(payload)
    if magic!=PICK or not 1<=d<=MAX or not 1<=n<=MAX or len(payload)!=24+16*(d+n):
        return 1,b""
    if out<16:
        return 4,b""
    values = [0]
    split = 24+16*d
    for l,r in PAIR.iter_unpack(payload[24:split]):
        if not l<=r<=CAP:
            return 2,b""
        values.append(l)
    scores = []
    for s,k in PAIR.iter_unpack(payload[split:]):
        if s>TOP or k>d:
            return 2,b""
        scores.append(s+values[k])
    high = max(scores)
    return 0,PAIR.pack(scores.index(high),high)


class Kernel:
    def __init__(self,folder,name):
        record = json.loads((folder/"build.json").read_bytes())
        lib = folder/(name+".so")
        check(lib.is_file() and not lib.is_symlink() and
              sha256(lib.read_bytes()).hexdigest()==record["results"][name]["artifact_sha256"],"library")
        self.library = ct.CDLL(str(lib))
        self.fn = self.library.f0
        self.fn.argtypes = [ct.c_void_p,ct.c_uint64]*3
        self.fn.restype = ct.c_uint64
        self.reference = {"join_interval":solve,"select_interval":pick}[name]

    def bind(self,payload,out,work):
        check(type(payload) is bytes and 0<=out<=16*MAX+32 and 0<=work<=16*MAX+32,"host bounds")
        guard = b"bound57."
        raw = [payload,b"\xa5"*out,b"\xde"*work]
        buffers = [ct.create_string_buffer(guard+v+guard) for v in raw]
        argv = tuple(item for b,v in zip(buffers,raw,strict=True) for item in
                     (ct.addressof(b)+len(guard),len(v)))

        def readback(size,work_limit):
            for j,(b,r) in enumerate(zip(buffers,raw,strict=True)):
                limit = (0,size,work_limit)[j]
                check(b.raw[:len(guard)]==guard and b.raw[len(guard)+limit:]==r[limit:]+guard+b"\0",
                      "prefix, tail or uncommitted output")
            return ct.string_at(argv[2],size)
        return argv,readback

    def checked(self,payload,out,work):
        expect,data = self.reference(payload,out,work)
        argv,readback = self.bind(payload,out,work)
        result = self.fn(*argv)
        check(expect==result,"status")
        use = 0
        if self.reference is solve and result in (0,2,3):
            use = 16*HEAD.unpack_from(payload)[2]
        got = readback(len(data),use)
        check(data==got,"result")
        return result,got

    def once(self,payload,out,work):
        argv,readback = self.bind(payload,out,work)
        check(self.fn(*argv)==0,"expected feasible")
        return readback(out,work)
