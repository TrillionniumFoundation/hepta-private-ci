"""Offset signed arithmetic on the native HIA target. All costs count scalar calls."""
import ctypes as ct
from hashlib import sha256
from itertools import product
from pathlib import Path
import random
import sys

from room_data import check,digest,encode
from site_data import HERE,read

U = 1<<22
Q = 1<<24
W = 16*U
D = 16*349524
CENTER = 1<<55
ERROR = (1<<59)+1


class Linear:
    def __init__(self,path):
        pins = read(HERE/"linear_build.json")["modules"]

        def load(name,n):
            file = Path(path).resolve()/(name+".so")
            check(digest(file.read_bytes())==pins[name]["shared_sha256"],"HIA image")
            call = getattr(ct.CDLL(str(file)),name)
            call.argtypes = [ct.c_uint64]*n
            call.restype = ct.c_uint64
            return call

        self.add = load("linear_add",3)
        self.close = load("linear_close",2)
        self.products = self.scores = 0
        self.trace = sha256()

    def score(self,weights,x,scale):
        check(scale in (D,Q) and 1<=len(weights)==len(x)<=25,"linear shape")
        t = 0
        for a,b in zip(weights,x,strict=True):
            check(type(a)==type(b)==int and abs(a)<=W and abs(b)<=Q,"linear range")
            v = self.add(CENTER+t,W+a,Q+b)
            t += a*b
            check(v==CENTER+t,"integer partial sum")
            self.trace.update(encode([a,b,v]))
            self.products += 1
        answer = self.close(CENTER+t,scale)
        check(answer==max(0,min(U,(t+scale//2)//scale)),"integer probability")
        self.trace.update(encode([scale,answer]))
        self.scores += 1
        return answer

    def audit(self):
        return dict(products=self.products,scores=self.scores,trace=self.trace.hexdigest())


def edges(path):
    kern = Linear(path)
    maximum = (1<<64)-1
    n = m = refused = 0
    offsets = [0,CENTER-1,CENTER,CENTER+1,2*CENTER,2*CENTER+1,maximum]
    for a,b,c in product(offsets,[0,W-1,W,W+1,2*W,2*W+1,maximum],
                               [0,Q-1,Q,Q+1,2*Q,2*Q+1,maximum]):
        v = a+(b-W)*(c-Q)
        ok = a<=2*CENTER and b<=2*W and c<=2*Q and 0<=v<=2*CENTER
        check(kern.add(a,b,c)==(v if ok else ERROR),"add edge")
        n += 1
        refused += int(not ok)
    for d in (0,1,D-1,D,D+1,Q-1,Q,Q+1,maximum):
        boundary = [CENTER+s*t+r for s in (D,Q) for t in (0,U-1,U)
                    for r in (-1,0,1,s//2-1,s//2,s//2+1)]
        for a in offsets+boundary:
            ok = a<=2*CENTER and d in (D,Q)
            v = min(U,max(0,(a-CENTER+d//2)//d)) if ok else ERROR
            check(kern.close(a,d)==v,"close edge")
            m += 1
            refused += int(not ok)
    rng = random.Random(374)
    for sign in (-1,1):
        for den in (D,Q):
            kern.score([W]*25,[sign*Q]*25,den)
    for i in range(4096):
        k = 1+i%25
        kern.score([rng.randint(-W,W) for _ in range(k)],
                   [rng.randint(-Q,Q) for _ in range(k)],(D,Q)[i%2])
    return dict(add=n,close=m,rejected=refused,valid=kern.audit())


if __name__=="__main__":
    sys.stdout.buffer.write(encode(edges(sys.argv[1])))
