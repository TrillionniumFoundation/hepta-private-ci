"""Native HIA residual check on count matrices. No untrusted code or action execution."""
from collections import Counter
import ctypes
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

import numpy as np

import rolling_run as z
from rolling import D,Q,METHODS,require
from native_head import compile_head

HERE = Path(__file__).resolve().parent
MAX = 8+4*D*(D+2*78)
LIMIT = (Q//64)**2


def pack(a,h,q):
    d,k = q.shape
    require(a.shape==(d,d) and h.shape==q.shape and
            a.dtype==h.dtype==q.dtype==np.int64 and 1<=d<=D and 1<=k<=78,"shape")
    require(0<=a.min() and a.max()<=65540 and 0<=h.min() and h.max()<=65536 and
            -8*Q<=q.min() and q.max()<=8*Q,"outside contract")
    return struct.pack("<II",d,k)+a.astype("<u4").tobytes()+h.astype("<u4").tobytes()+\
           (q.T+8*Q).astype("<u4").tobytes()


def expect(a,h,q):
    error = a@q-Q*h
    # Convert to unbounded arithmetic before squaring.
    total = sum(int(v)**2 for v in error.flat)
    return (0,total) if total<=LIMIT else (2,None)


def compact(cell):
    used = cell.g.diagonal()>0
    require(not cell.g[~used].any() and not cell.g[:,~used].any() and
            not cell.q[~used].any() and not cell.h[~used].any(),"silent coordinates")
    a = cell.g[np.ix_(used,used)].copy()
    a[np.diag_indices(len(a))] += 4
    return a,cell.h[used],cell.q[used]


class Check:
    def __init__(self,program):
        self.program = program

    def run(self,payload,n=8,scratch=0):
        require(len(payload)<=MAX+8 and 0<=n<20 and 0<=scratch<8,"test buffers")
        src = ctypes.create_string_buffer(payload)
        dst = ctypes.create_string_buffer(b"\x97"*(n+8))
        tmp = ctypes.create_string_buffer(b"\xf1"*(scratch+8))
        code = self.program.invoke(src,len(payload),dst,n,tmp,scratch)
        require(src.raw[:-1]==payload and tmp.raw[:-1]==b"\xf1"*(scratch+8) and
                dst.raw[n:n+8]==b"\x97"*8,"buffer guards")
        if code:
            require(dst.raw[:n]==b"\x97"*n,"partial result")
            return code,None
        require(n==8,"length check")
        return code,struct.unpack("<Q",dst.raw[:8])[0]


def samples(kernel):
    count = Counter()
    digest = sha256()
    def compare(a,h,q):
        val = kernel.run(pack(a,h,q))
        require(val==expect(a,h,q),"synthetic error")
        count["accept" if val[0]==0 else "loss"] += 1
        digest.update(str(val).encode())
    for v in (-65537,-65536,-65535,0,65535,65536,65537):
        compare(np.array([[4]],np.int64),np.array([[1]],np.int64),np.array([[Q//4+v]],np.int64))
    compare(np.array([[4]],np.int64),np.zeros((1,2),np.int64),np.array([[65536,1]],np.int64))
    for weight in (-8*Q,8*Q,0):
        compare(np.full((2,2),65540,np.int64),np.full((2,1),65536,np.int64),
                np.full((2,1),weight,np.int64))
    valid = pack(np.eye(1,dtype=np.int64)*4,np.zeros((1,1),np.int64),np.zeros((1,1),np.int64))
    for payload,cap,tmp in [(b"",8,0),(valid[:-1],8,0),(valid+b"x",8,0),
                            (valid,7,0),(valid,9,0),(valid,8,1)]+[
                               (struct.pack("<II",d,k),8,0) for d,k in
                               ((0,1),(1,0),(258,2),(1,79),(2**32-1,1))]:
        require(kernel.run(payload,cap,tmp)==(1,None),"malformed")
        count["shape"] += 1
    for offset,v in ((8,65541),(12,65537),(16,16*Q+1),(16,2**32-1)):
        raw = bytearray(valid)
        struct.pack_into("<I",raw,offset,v)
        require(kernel.run(bytes(raw))==(2,None),"range")
        count["range"] += 1
    h = np.zeros((D,78),np.int64)
    compare(4*np.eye(D,dtype=np.int64),h,h)
    rng = np.random.default_rng(74077)
    for rep in range(96):
        d,k = 2+rep%27,1+rep%8
        x = rng.integers(0,2,(d+5,d),dtype=np.int64)
        y = np.eye(k,dtype=np.int64)[rng.integers(0,k,d+5)]
        a,b = x.T@x+4*np.eye(d,dtype=np.int64),x.T@y
        q = np.rint(np.linalg.solve(a,b)*Q).astype(np.int64)
        q[-1,-1] += (-1 if rep%2 else 1)*(rep%5)*6400
        compare(a,b,q)
    return dict(checks=dict(count),digest=digest.hexdigest(),largest=MAX)


def verify(root,compiler,tele,modes):
    expected = json.loads((HERE/"rolling_time.json").read_bytes())
    with TemporaryDirectory() as td:
        kernel,build = compile_head(root,compiler,Path(td),77,
                         generator=lambda _: (HERE/"residual.hia").read_bytes())
        native = Check(kernel)
        small = samples(native)
        seen = {}
        report = []
        total = Counter()
        ordered = sha256()
        for meta,(topic,target,episodes) in zip(expected["streams"],z.streams(tele,modes),strict=True):
            require(meta["held"]==topic and meta["target"]==target,"ordering")
            fold = {}
            for method in METHODS:
                agent = z.r.Online(method)
                data = Counter()
                maxnorm = 0
                for index,events in enumerate(episodes):
                    receipt = agent.update(index,events)
                    a,h,q = compact(agent)
                    wire = pack(a,h,q)
                    check = expect(a,h,q)
                    require(check==(0,receipt["residual"]),"reference arithmetic")
                    key = sha256(wire).digest()
                    ordered.update(key)
                    if key not in seen:
                        seen[key] = native.run(wire)
                        data["unique"] += 1
                        data["unique_bytes"] += len(wire)
                        data["unique_macs"] += q.size*len(a)
                        # One last-row change, including small changes that can still pass.
                        altered = q.copy()
                        step = (1,127,65536)[index%3]
                        altered[-1,-1] += step if altered[-1,-1]<=0 else -step
                        test = native.run(pack(a,h,altered))
                        require(test==expect(a,h,altered),"modified coefficients")
                        data["altered_kept" if test[0]==0 else "altered_rejected"] += 1
                    require(seen[key]==check,"published coefficients")
                    data["positions"] += 1
                    data["bytes"] += len(wire)
                    data["macs"] += q.size*len(a)
                    maxnorm = max(maxnorm,check[1])
                require(maxnorm==meta["methods"][method]["results"]["residual"],"peak")
                total.update(data)
                fold[method] = dict(**data,peak=maxnorm)
            report.append(dict(held=topic,target=target,methods=fold))
        require(total["positions"]==3072 and total["unique"]==len(seen)
                and total["altered_kept"]+total["altered_rejected"]==len(seen),"total")
    return dict(synthetic=small,actual=report,total=dict(total),order=ordered.hexdigest(),
                build=build,production=False)


if __name__=="__main__":
    print(json.dumps(verify(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
