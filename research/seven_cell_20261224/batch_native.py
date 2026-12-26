"""Offline action-name proposals. No dispatch, arguments, transport or authority."""
from collections import Counter
from ctypes import CDLL,c_uint64
from hashlib import sha256
from pathlib import Path
from struct import pack
import sys

from room_data import check,digest,encode
from site_data import HERE,read

BAD=(1<<64)-1


class Expand:
    def __init__(self,path):
        path=Path(path).resolve(strict=True)/"batch_expand.so"
        expected=read(HERE/"batch_build.json")["modules"]["batch_expand"]["shared_sha256"]
        check(digest(path.read_bytes())==expected,"action module")
        fn=CDLL(str(path)).batch_expand
        fn.argtypes=[c_uint64]*2
        fn.restype=c_uint64
        self.fn=fn
        self.trace=sha256()
        self.calls=Counter()

    def expand(self,domain,n):
        check(all(type(x) is int and 0<=x<=BAD for x in (domain,n)),"u64")
        word=self.fn(domain,n)
        self.trace.update(pack("<QQQ",domain,n,word))
        if domain not in (0,1) or not 2<=n<=12:
            check(word==BAD,"invalid decoded batch")
            self.calls["rejected"]+=1
            return None
        check(word>>48==n and (word&((1<<48)-1))>>(4*n)==0,"no extra actions")
        out=tuple((word>>(4*j))&15 for j in range(n))
        check(out==((5+domain),)*n,"ordered names")
        self.calls["accepted"]+=1
        return out

    def report(self):
        return dict(calls=dict(self.calls),trace=self.trace.hexdigest())


def edges(root):
    api=Expand(root)
    for d in (*range(32),BAD):
        for k in (*range(257),1<<32,BAD):
            api.expand(d,k)
    return api.report()


if __name__=="__main__":
    sys.stdout.buffer.write(encode(edges(Path(sys.argv[1]))))
