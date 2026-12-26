"""Check two distinct task owners, Q20 support and the shifted integer margin."""
from ctypes import CDLL,c_uint64
from hashlib import sha256
from itertools import product
from pathlib import Path
from struct import pack
import sys

from room_data import check,digest,encode
from site_data import HERE,read

Q=1<<20
BAD=(1<<64)-1


class Pair:
    def __init__(self,root):
        file=Path(root).resolve()/"task_pair.so"
        expected=read(HERE/"task_pair_build.json")["modules"]["task_pair"]["shared_sha256"]
        check(digest(file.read_bytes())==expected,"native pair module")
        self.fn=CDLL(str(file)).task_pair
        self.fn.argtypes=[c_uint64]*5
        self.fn.restype=c_uint64
        self.count=self.reject=0
        self.trace=sha256()

    def call(self,a,b,c,i,j,edge=False):
        check(all(type(x) is int and 0<=x<=BAD for x in (a,b,c,i,j)),"input words")
        z=self.fn(a,b,c,i,j)
        self.count+=1
        self.trace.update(pack("<6Q",a,b,c,i,j,z))
        if b<=a<=Q and c<=Q and i!=j and max(i,j)<128:
            check(z==2*Q+a+b-2*c,"margin")
            return z-2*Q
        self.reject+=1
        check(edge and z==BAD,"invalid pair")
        return None

    def report(self):
        return dict(calls=self.count,rejected=self.reject,trace=self.trace.hexdigest())


def edges(path):
    api=Pair(path)
    v=(0,1,Q//2,Q-1,Q,Q+1,BAD)
    for a,b,c,i,j in product(v,v,v,(0,1,2,127,128,BAD),(0,1,2,127,128,BAD)):
        api.call(a,b,c,i,j,True)
    return api.report()


if __name__=="__main__":
    sys.stdout.buffer.write(encode(edges(Path(sys.argv[1]))))
