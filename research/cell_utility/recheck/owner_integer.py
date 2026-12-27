"""Integer reference for small fixed-feature readouts. No execution or storage authority."""
from dataclasses import dataclass
from math import isfinite
from struct import pack
from typing import NamedTuple

S = 1 << 40


def need(ok):
    if not ok:
        raise ValueError("outside reference domain")


def dyadic(v):
    need(type(v) in (int, float) and isfinite(v) and abs(v)<=1 and int(v*S)==v*S)
    return int(v*S)


def bits(n,m):
    """One RN-even conversion from n/m to binary32. Reject overflow."""
    need(type(n) is int and type(m) is int and m>0)
    sign = (n<0)<<31
    n = abs(n)
    if n==0:
        return 0
    e = n.bit_length()-m.bit_length()
    if (n<<max(-e,0)) < (m<<max(e,0)):
        e -= 1
    e = max(-126,e)
    need(e<=127)
    d = m<<max(0,e-23)
    q,r = divmod(n<<max(0,23-e),d)
    q += 2*r>d or (2*r==d and q%2==1)
    word = ((e+126)<<23)+q
    need(word<0x7f800000)
    return sign|word


class Row(NamedTuple):
    key: int
    source: str
    x: tuple
    y: tuple


def validate(rows):
    need(isinstance(rows,tuple) and 0<len(rows)<=8)
    need(all(isinstance(r,Row) and type(r.key) is int and 0<=r.key<8
             and isinstance(r.source,str) and r.source
             and type(r.x) is tuple and type(r.y) is tuple
             and len(r.x)==len(rows[0].x) and len(r.y)==len(rows[0].y)
             and 0<len(r.x)<=384 and 0<len(r.y)<=28
             and all(type(v) is int and abs(v)<=S for v in r.x)
             and all(type(v) is int and v in (-4,4) for v in r.y)
             for r in rows))
    need(len(rows)==len({r.key for r in rows})==len({r.source for r in rows}))
    need(rows==tuple(sorted(rows)))


def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))


def combine(weights,rows):
    return tuple(dot(weights,c) for c in zip(*rows,strict=True))


def exact(n,d):
    q,r = divmod(n,d)
    need(not r)
    return q


def adj(g):
    """Fraction-free elimination. Positive definite principal minors only."""
    n = len(g)
    aug = [list(r)+[int(j==i) for j in range(n)] for i,r in enumerate(g)]
    det = 1
    for i in range(n):
        p = aug[i][i]
        need(p>0)
        for j in range(n):
            if i!=j:
                r = aug[j]
                aug[j] = [exact(v*p-r[i]*t,det) for v,t in zip(r,aug[i],strict=True)]
        det = p
    return det,tuple(tuple(r[n:]) for r in aug)


def scale_diff(r,p,x,b,d):
    return tuple(exact(p*v-b*u,d) for v,u in zip(r,x,strict=True))


@dataclass(frozen=True)
class State:
    rows: tuple
    det: int
    q: tuple
    dual: tuple
    w: tuple

    @classmethod
    def clean(cls,rows):
        validate(rows)
        a = tuple(r.x for r in rows)
        d,q = adj([[dot(x,y) for x in a] for y in a])
        z = tuple(combine(row,a) for row in q)
        w = tuple(combine(y,z) for y in zip(*(r.y for r in rows),strict=True))
        return cls(rows,d,q,z,w)

    def wire(self):
        a = [bits(S*n,self.det) for r in self.w for n in r]
        return pack("<%dI"%len(a),*a)

    def correct(self,i,row):
        need(type(i) is int and 0<=i<len(self.rows) and isinstance(row,Row))
        old = self.rows[i]
        need(old.key==row.key and old.x==row.x and old.source!=row.source)
        rows = self.rows[:i]+(row,)+self.rows[i+1:]
        validate(rows)
        w = tuple(tuple(t+(new-before)*z for t,z in zip(a,self.dual[i],strict=True))
                  if new!=before else a
                  for a,before,new in zip(self.w,old.y,row.y,strict=True))
        return State(rows,self.det,self.q,self.dual,w)

    def remove(self,i):
        need(type(i) is int and 0<=i<len(self.rows))
        if len(self.rows)==1:
            return None
        def rest(r):
            return r[:i]+r[i+1:]
        h = self.q[i]
        p = h[i]
        q = tuple(scale_diff(rest(r),p,rest(h),r[i],self.det) for r in rest(self.q))
        z = tuple(scale_diff(r,p,self.dual[i],b,self.det)
                  for r,b in zip(rest(self.dual),rest(h),strict=True))
        g = combine(h,[r.y for r in self.rows])
        w = tuple(scale_diff(r,p,self.dual[i],b,self.det)
                  for r,b in zip(self.w,g,strict=True))
        return State(rest(self.rows),p,q,z,w)

    def add(self,row):
        need(isinstance(row,Row) and type(row.key) is int)
        i = sum(r.key<row.key for r in self.rows)
        def insert(xs,x):
            return xs[:i]+(x,)+xs[i:]
        rows = insert(self.rows,row)
        validate(rows)
        d = self.det
        g = [dot(r.x,row.x) for r in self.rows]
        t = tuple(dot(a,g) for a in self.q)
        new = d*dot(row.x,row.x)-dot(t,g)
        need(new>0)
        h = tuple(-x for x in t)
        q = insert(tuple(insert(scale_diff(r,new,t,b,d),b)
                         for r,b in zip(self.q,h,strict=True)),insert(h,d))
        # adjugate row for the new key times the enlarged feature matrix
        v = scale_diff(row.x,d,combine(t,[r.x for r in self.rows]),1,1)
        z = insert(tuple(scale_diff(r,new,v,b,d)
                         for r,b in zip(self.dual,t,strict=True)),v)
        err = scale_diff(combine(t,[r.y for r in self.rows]),1,row.y,d,1)
        w = tuple(scale_diff(r,new,v,b,d) for r,b in zip(self.w,err,strict=True))
        return State(rows,new,q,z,w)
