import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from data import *
import base64,struct
Q=1<<24
THRESHOLD=8710597
def weight():
    # Same physical STY2 readback and the 13-bit bounded-error ROM.
    path=E/"joint_text_attention"
    need(sha((path/"REVIEW.sha256").read_bytes())=="7f52ed7c717ccf6f1da919bb75beee789f10503cd0188bfde891fbc204861b7b")
    for row in (path/"REVIEW.sha256").read_text().splitlines():
        sig,file=row.split("  ")
        need(sha((path/file).read_bytes())==sig)
    sys.path.insert(0,str(path))
    from books import physical
    from bench import precompute
    from table import build
    c,receipt=physical()
    p=precompute(c)
    q=tuple(round(float(x)*Q) for x in p[:10])
    table,meta=build(p,13,1e-5)
    need(table is not None and round((float(p[10])+float(p[11]))*Q/2)==THRESHOLD)
    need(sha(table)=="28f64de170cecde41563ead5b9b18a365917ce8038196a09ed06d78ec5b9d2e2")
    w=struct.pack("<10Q",*q)+table+b"\0"*8
    return w,dict(matrix=receipt["matrix"],words=receipt["words"],coefficients=q,
                  rom=meta,weights=sha(w),cert=certify(w))
def load():
    buf=base64.b64decode((D/"WEIGHTS.base64").read_bytes().strip(),validate=True)
    need(len(buf)==8280 and sha(buf)==json.loads((D/"WEIGHT.json").read_bytes())["weights"])
    return buf

def affine(p,i,a):return ((p[6+i]*a+Q//2)>>24)+p[8+i]
def cellstep(p,i,a,b):
    return affine(p,i,a),((p[i]*b+p[2+i]*a+Q//2)>>24)+p[4+i]
def certify(w):
    p=struct.unpack_from("<10Q",w)
    lo=hi=Q//2
    for step in range(64):
        l,h=affine(p,0,lo),affine(p,1,hi)
        if (l,h)==(lo,hi):break
        need(l<=lo and h>=hi)
        lo,hi=l,h
    else:raise ValueError("not stationary")
    need(0<lo<hi<Q and affine(p,0,hi)<=THRESHOLD<affine(p,1,lo))
    for i in (0,1):
        need(0<cellstep(p,i,lo,0)[1]<cellstep(p,i,hi,Q)[1]<Q)
    tested=0
    for n in range(1,9):
        for code in range(1<<n):
            a,b=(lo,hi) if n==8 else (Q//2,Q//2)
            for j in reversed(range(n)):
                i=(code>>j)&1
                a,b=affine(p,i,a),affine(p,i,b)
            l,h=(a-6684672)>>9,(b-6684672)>>9
            need(0<=l<=h<8192)
            for k in range(l,h+1):
                need(w[80+k]&((1<<n)-1)==code)
                tested+=1
    return dict(bounds=[lo,hi],prefix=step,words=510,tested_cells=tested)

class Cells:
    """Immutable records, reversible local changes. The question never mutates a slot."""
    def __init__(self,w,cap=8):
        self.p=struct.unpack_from("<10Q",w)
        self.rom=w[80:8272]
        self.slots=[(0,)*7 for _ in range(11)]
        self.log=[]
        self.failed=False
        self.cap=cap
    def dump(self):
        return b"".join(struct.pack("<7Q",*r) for r in self.slots[1:])
    def now(self,k):return sum((a>THRESHOLD)<<j for j,a in enumerate(self.slots[k][1::2]))
    def push(self,k,v):
        if self.now(k)==v:return
        old=self.slots[k]
        self.log[-1][0].append((k,old))
        z=[min(8,old[0]+1)]
        for j in range(3):
            a,b=old[1+2*j:3+2*j] if old[0] else (Q//2,Q//2)
            z.extend(cellstep(self.p,(v>>j)&1,a,b))
        self.slots[k]=tuple(z)
    def trace(self,k):
        row=self.slots[k]
        if not row[0]:return []
        bits=[self.rom[(a-6684672)>>9] for a in row[1::2]]
        return [sum(((v>>i)&1)<<j for j,v in enumerate(bits)) for i in range(min(row[0],self.cap))]
    def rollback(self,n):
        need(type(n)==int and 0<=n<=len(self.log))
        while len(self.log)>n:
            changes,self.failed=self.log.pop()
            for k,old in reversed(changes):self.slots[k]=old
    def apply(self,e):
        op,u,v=e
        self.log.append(([],self.failed))
        if self.failed:return 0
        if op==4:
            if not v:return self.now(u)
            path=self.trace(u)
            return next((b for a,b in zip(path,path[1:]) if a==v),0)
        if op==1:
            self.push(u,v)
            for obj in (5,6,7):
                if self.now(obj+3)==u:self.push(obj,v)
            return 0
        person,room,owner=self.now(u),self.now(v),self.now(v+3)
        if not ((op==2 and not owner and (not person or not room or room==person))
                or (op==3 and owner==u)):
            self.failed=True
            return 255
        self.push(v+3,u if op==2 else 0)
        if person:self.push(v,person)
        return 0

def independent(w,events):
    m=Cells(w)
    y=[m.apply(e) for e in events]
    return m.dump(),y

if __name__=="__main__":
    w,meta=weight()
    print(meta)
    if sys.argv[1:]==["--write"]:
        exclusive(D/"WEIGHTS.base64",base64.b64encode(w)+b"\n")
        exclusive(D/"WEIGHT.json",encode(meta))
    else:need(w==load() and encode(meta)==(D/"WEIGHT.json").read_bytes())
