"""Typed, directly assigned rational transforms. No lexical or oracle access."""
from fractions import Fraction as F
import struct,math

class Reject(ValueError):pass

def need(ok,reason="outside"):
    if not ok:raise Reject(reason)

def bound(x):
    v=F(x)
    need(v.numerator.bit_length()<=512 and v.denominator.bit_length()<=512,"overflow")
    return v

# Every active affine record is (instruction, limit, a0,a1,b0,b1,c0,c1,d0,d1).
# With literal t, a=a0+a1*t, etc. The output is (a*x+b)/(c*x+d).
ROWS={
 "neg":      (1,0,-1,0, 0,0, 0,0, 1,0),
 "inverse":  (1,0, 0,0, 1,0, 1,0, 0,0),
 "times":    (1,0, 0,1, 0,0, 0,0, 1,0),
 "percent":  (1,0, 0,1, 0,0, 0,0, 100,0),
 "divide":   (1,0, 1,0, 0,0, 0,0, 0,1),
 "plus":     (1,0, 1,0, 0,1, 0,0, 1,0),
 "minus":    (1,0, 1,0, 0,-1,0,0, 1,0),
 "rightsub": (1,0,-1,0, 0,1, 0,0, 1,0),
 "rightdiv": (1,0, 0,0, 0,1, 1,0, 0,0),
 "square":   (2,2, 0,0, 0,0, 0,0, 0,0),
 "cube":     (2,3, 0,0, 0,0, 0,0, 0,0),
 "power":    (3,9, 0,0, 0,0, 0,0, 0,0),
 "abs":      (4,0, 0,0, 0,0, 0,0, 0,0),
 "sqrt":     (5,0, 0,0, 0,0, 0,0, 0,0),
 "floor":    (6,0, 0,0, 0,0, 0,0, 0,0),
 "ceil":     (7,0, 0,0, 0,0, 0,0, 0,0),
}
NAMES=tuple(ROWS)
ROW=struct.Struct("10b")
SIZE=ROW.size*len(ROWS)
need(SIZE*8<=11496)

def image():
    return b"".join(ROW.pack(*v) for v in ROWS.values())

def mute(page,op):
    need(op in ROWS and type(page) is bytes and len(page)==SIZE)
    i=NAMES.index(op)*ROW.size
    return page[:i]+bytes(ROW.size)+page[i+ROW.size:]

class Field:
    def __init__(self,page):
        need(type(page) is bytes and len(page)==SIZE,"bad_page")
        self.rows=dict(zip(NAMES,ROW.iter_unpack(page),strict=True))
        for r in self.rows.values():
            need(0<=r[0]<=7 and 0<=r[1]<=9,"bad_row")
            need(r[0]==1 or not any(r[2:]),"instruction")
    def step(self,op,x,t):
        need(op in self.rows)
        inst,k,*w=self.rows[op]
        need(inst,"disabled")
        x,t=bound(x),bound(t)
        if inst==1:
            a,b,c,d=[bound(h+u*t) for h,u in zip(w[::2],w[1::2])]
            numerator=bound(a*x+b)
            denominator=bound(c*x+d)
            need(denominator,"pole")
            y=bound(numerator/denominator)
            return y,(a,b,c,d,numerator,denominator)
        if inst in (2,3):
            degree=F(k) if inst==2 else t
            need(degree.denominator==1 and -k<=degree<=k,"power")
            need(x or degree>0,"pole")
            return bound(x**int(degree)),(degree,)
        if inst==4:return abs(x),()
        if inst==5:
            need(x>=0,"negative")
            root=F(math.isqrt(x.numerator),math.isqrt(x.denominator))
            need(root*root==x,"irrational")
            return root,(root,)
        if inst==6:return F(x//1),()
        if inst==7:return F(-((-x)//1)),()
        raise Reject("instruction")
