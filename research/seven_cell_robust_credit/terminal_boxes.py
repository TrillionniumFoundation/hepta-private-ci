"""Three-terminal control only. Return None if one fixed decision cannot be certified."""
import ctypes as ct
from fractions import Fraction as F
import itertools
import json

from share_core import HERE,BAD,digest,require
from terminal_oracle import word

S = 1<<30
OFFSET = 6*S*S
ERROR = F(1,1<<45)


def winner(values,mask):
    require(type(mask) is int and 1<=mask<=7,"terminal mask")
    return max((i for i in range(3) if mask&(1<<i)),key=values.__getitem__)


def outward(pair,low,high):
    a,b = pair
    require(type(a) in (F,int) and type(b) in (F,int) and low<=a<=b<=high,"exact domain")
    return (F(a),F(b))


def corners(p,cost,eta):
    a,b = outward(p,0,1)
    c,d = outward(cost,0,2)
    g,h = outward(eta,-1,3)
    def shift(x):
        return min(F(2),max(F(0),x+1))
    lower,upper = shift(c-h),shift(d-g)
    lo,hi = int(lower*S),-((-upper*S)//1)
    shifts = {lo,hi}
    if lo<=S<=hi:
        shifts.add(S)
    return itertools.product(sorted({int(a*S),-((-b*S)//1)}),sorted(shifts))


class Decoder:
    def __init__(self,folder):
        pin = json.loads((folder/"build.json").read_bytes())
        require(pin["source"]==digest(HERE/"terminal_q30.hepta") and
                pin["c_source"]==digest(HERE/"terminal_f64.c"),"source")
        for key,path in (("hia","terminal.so"),("c","terminal_f64.so")):
            lib = folder/path
            require(not lib.is_symlink() and digest(lib)==pin[key],"build")
        self.step = ct.CDLL(str((folder/"terminal.so").resolve())).terminal_q30
        self.step.argtypes = [ct.c_uint64,ct.c_uint64]
        self.step.restype = ct.c_uint64
        self.native = ct.CDLL(str((folder/"terminal_f64.so").resolve())).terminal_f64
        self.native.argtypes = [ct.c_double]*3+[ct.c_uint,ct.POINTER(ct.c_double)]
        self.native.restype = ct.c_int
        self.calls = 0

    def sequential(self,p,c,t,mask):
        output = (ct.c_double*4)()
        require(type(mask) is int and 1<=mask<=7,"mask")
        selected = self.native(p,c,t,mask,output)
        require(selected in (0,1,2),"floating input")
        return selected,tuple(map(word,output))

    def vertices(self,p,cost,eta):
        out = []
        for q,y in corners(p,cost,eta):
            put,call = self.step(S-q,y),self.step(q,y)
            self.calls += 2
            require(max(put,call)<=2*OFFSET and BAD not in (put,call),"integer domain")
            out.append((q,y,(0,put-OFFSET,call-OFFSET)))
        return out


def robust(vertices,mask):
    require(vertices,"vertices")
    selected = winner(vertices[0][2],mask)
    limit = 2*ERROR*S*S
    # Each competing difference must clear both rounding envelopes.
    for _,_,scores in vertices:
        for j in range(3):
            if j!=selected and mask&(1<<j) and scores[selected]-scores[j]<=limit:
                return None
    return selected
