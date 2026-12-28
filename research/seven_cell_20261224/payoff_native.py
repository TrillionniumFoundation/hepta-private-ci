"""Integer endpoints for an unobserved common truth over two action mixtures."""
from ctypes import CDLL,c_uint64
from hashlib import sha256
from itertools import product
from pathlib import Path
from struct import pack
import sys

from disc_data import HERE,check,h,load,js

BIAS=1<<20
SIZE=1<<21
BAD=(1<<64)-1
EMPTY=BIAS*(1+SIZE)


class Payoff:
    def __init__(self,lib):
        path=(lib/"payoff_range.so").resolve()
        info=load(HERE/"payoff_build.json")["modules"]["payoff_range"]
        check(h(path.read_bytes())==info["shared_sha256"],"HIA bound kernel")
        self.fn=CDLL(str(path)).payoff_range
        self.fn.argtypes=[c_uint64]*5
        self.fn.restype=c_uint64
        self.calls=self.rejected=0
        self.trace=sha256()

    def tick(self,state,n,a,b,d,edge=False):
        args=state,n,a,b,d
        check(all(type(x) is int and 0<=x<=BAD for x in args),"payoff inputs")
        result=self.fn(*args)
        self.trace.update(pack("<6Q",*args,result))
        self.calls+=1
        lo=state%SIZE-BIAS
        hi=state//SIZE-BIAS
        if n<2304 and max(a,b)<=20 and d<=1 and -340*n<=lo<=hi<=340*n:
            low,high=(a-b)*(-16*d-1),(a-b)*(16*d-1)
            check(result%SIZE-BIAS==lo+min(low,high) and result//SIZE-BIAS==hi+max(low,high),
                  "exact endpoints")
            return result
        self.rejected+=1
        check(edge and result==BAD,"invalid interval")
        return None

    def report(self):
        return dict(calls=self.calls,invalid=self.rejected,digest=self.trace.hexdigest())


def edges(lib):
    api=Payoff(lib)
    for n in (0,1,2,2303,2304,BAD):
        for a,b,d in product((0,1,10,19,20,21,BAD),(0,1,10,19,20,21,BAD),(0,1,2,BAD)):
            span=min(n,2304)*340
            low=BIAS-span
            high=BIAS+span
            base=low+high*SIZE
            for state in (0,BAD,EMPTY,base,base-1,base+SIZE,EMPTY+1):
                api.tick(state,n,a,b,d,True)
    for a,b in ((0,20),(20,0)):
        word=EMPTY
        for n in range(2304):
            word=api.tick(word,n,a,b,1)
    for a,b,d in product(range(21),range(21),(0,1)):
        word=api.tick(EMPTY,0,a,b,d)
        possibilities=[(a-b)*(16*(int(y==d)-int(y==0))-1) for y in (0,1,2)]
        check(min(possibilities)==word%SIZE-BIAS and max(possibilities)==word//SIZE-BIAS,"exact extrema")
    return api.report()


if __name__=="__main__":
    sys.stdout.buffer.write(js(edges(Path(sys.argv[1]))))
