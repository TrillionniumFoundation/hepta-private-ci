"""HIA and independent Python four-way membership computations on bounded integer scores."""
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import struct
from random import Random
import sys

from interval_runtime import Kernel,check

Q = 1<<24
VIEWS = range(4)
INPUT = struct.Struct("<16Q")
OUTPUT = struct.Struct("<5Q")
PIN = "5698f6716e2b37da435a229b4d07fe6016bb44b4d1aac998518ef1a767e303a6"


def reference(raw,out,work):
    if len(raw)!=INPUT.size:
        return 1,b""
    if out<OUTPUT.size:
        return 4,b""
    scores = INPUT.unpack(raw)
    if max(scores)>2*Q:
        return 2,b""
    sums = [sum(scores[4*i:4*i+4]) for i in VIEWS]
    code = sum((z>4*Q)<<i for i,z in enumerate(sums))
    return 0,OUTPUT.pack(*sums,code)


class Four(Kernel):
    def __init__(self,folder):
        lib = Path(folder)/"four_sum.so"
        check(lib.is_file() and not lib.is_symlink() and sha256(lib.read_bytes()).hexdigest()==PIN,"library")
        self.library = ct.CDLL(str(lib.resolve()))
        self.fn = self.library.f0
        self.fn.argtypes = [ct.c_void_p,ct.c_uint64]*3
        self.fn.restype = ct.c_uint64
        self.reference = reference

    def score(self,matrix,allowed):
        check(type(allowed) is int and 0<=allowed<16 and len(matrix)==4 and
              all(len(row)==4 and all(type(v) is int and abs(v)<=Q for v in row)
                  for row in matrix),"input")
        raw = INPUT.pack(*(Q+(matrix[j][k] if allowed>>j&1 else 0) for k in VIEWS for j in VIEWS))
        code,b = self.checked(raw,40,0)
        check(code==0,"status")
        words = OUTPUT.unpack(b)
        values = [v-4*Q for v in words[:4]]
        return words[-1],values


def exercise(folder):
    h = Four(folder)
    cases = []
    zero = INPUT.pack(*([Q]*16))
    for i in range(129):
        if i<128:
            cases.append((zero[:i],40,0))
        cases.append((zero+bytes(i+1),40,0))
    for i in range(40):
        cases.append((zero,i,0))
    for pos in range(16):
        for v in (0,1,Q-1,Q,Q+1,2*Q,2*Q+1,2**64-1):
            row = [Q]*16
            row[pos] = v
            cases.append((INPUT.pack(*row),40,16))
    rng = Random(672)
    for _ in range(1000):
        cases.append((INPUT.pack(*(rng.randint(0,2*Q) for _ in range(16))),48,8))
    summary = {}
    for args in cases:
        code,_ = h.checked(*args)
        summary[str(code)] = summary.get(str(code),0)+1
    count = 0
    for t in [-Q,-1,0,1,Q]:
        for flags in range(16):
            matrix = [[t if flags>>j&1 else -t for j in VIEWS] for _ in VIEWS]
            for v in range(16):
                selected,sums = h.score(matrix,v)
                check(sums==[v.bit_count()*row for row in matrix[0]],"tie")
                count += 1
    return dict(raw=summary,masks=count)


if __name__=="__main__":
    print(json.dumps(exercise(Path(sys.argv[1])),sort_keys=True))
