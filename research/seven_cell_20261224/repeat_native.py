"""One HIA update per distinct, unambiguous owner vote into a count bin."""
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


class Vote:
    def __init__(self,lib):
        p=Path(lib).resolve()/"repeat_vote.so"
        pin=read(HERE/"repeat_build.json")["modules"]["repeat_vote"]["shared_sha256"]
        check(digest(p.read_bytes())==pin,"repeat module")
        self.fn=CDLL(str(p)).repeat_vote
        self.fn.argtypes=[c_uint64]*4
        self.fn.restype=c_uint64
        self.calls=self.invalid=0
        self.state=sha256()

    def add(self,score,used,total,form,edge=False):
        words=score,used,total,form
        check(all(type(x) is int and 0<=x<=BAD for x in words),"vote type")
        z=self.fn(*words)
        self.state.update(pack("<5Q",*words,z))
        self.calls+=1
        if (score<=Q and used<128 and form<=1 and
            used<=total<=used*((Q+1)**2 if form else 1)):
            check(z==total+((score+1)**2 if form else 1),"vote sum")
            return z
        self.invalid+=1
        check(edge and z==BAD,"expected rejection")
        return None

    def stats(self):
        return dict(calls=self.calls,invalid=self.invalid,trace=self.state.hexdigest())


def edges(lib):
    api=Vote(lib)
    for q,n,k in product((0,1,Q//2,Q-1,Q,Q+1,BAD),(0,1,2,75,126,127,128,BAD),(0,1,2,BAD)):
        high=n*(Q+1)**2
        for v in (0,1,2,n-1,n,n+1,high-1,high,high+1,BAD):
            if 0<=v<=BAD:
                api.add(q,n,v,k,True)
    return api.stats()


if __name__=="__main__":
    sys.stdout.buffer.write(encode(edges(Path(sys.argv[1]))))
