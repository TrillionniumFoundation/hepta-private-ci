"""Small HTRBR001 verifier. Accepts data, never formulas, code or device handles."""
from hashlib import sha256
from struct import Struct

MODEL=bytes.fromhex('052cef9d46121c38e85d167257d07187462281437febe07daa942edb7383272f')
MAGIC=b'HTRBR001'
HEAD=Struct('<8s32siii')
ROW=Struct('<4i')
ITEM=Struct('<19i')
SIZE=1428
NONE=(-1,)*9
NO_FILTER=(-1,-1,0)
BOUNDS=((101,108),(11,13),(0,100),(2000,2099))


class Invalid(ValueError):
    pass


def require(test):
    if not test:raise Invalid('rejected frame')


def bounded(col,x):
    return BOUNDS[col][0]<=x<=BOUNDS[col][1]


def validate(p):
    if p==NONE:return
    op,out,key,col,cmp,v,k,a,b=p
    require(0<=op<=6)
    require((col,cmp,v)==NO_FILTER or (1<=col<=3 and 0<=cmp<=2 and bounded(col,v)))
    require(out==-1 if op==6 else 0<=out<=3)
    require(key in (2,3) if op in (0,1,6) else key==-1)
    require(1<=k<=5 if op<=3 else k==1)
    require(bounded(0,a) if op>=4 else a==0)
    require((bounded(0,b) and b!=a) if op==6 else b==0)


def parse(raw,pin=None):
    require(type(raw)==bytes and len(raw)==SIZE)
    require(sha256(raw[:-32]).digest()==raw[-32:])
    if pin is not None:require(sha256(raw).digest()==pin)
    require(HEAD.unpack_from(raw)==(MAGIC,MODEL,8,4,16))
    rows=[]
    offset=HEAD.size
    for _ in range(8):
        row=ROW.unpack_from(raw,offset)
        require(all(bounded(j,x) for j,x in enumerate(row)))
        rows.append(row)
        offset+=ROW.size
    require(len({r[0] for r in rows})==8)
    seen=set()
    tasks=[]
    for _ in range(16):
        q=ITEM.unpack_from(raw,offset)
        offset+=ITEM.size
        require(1<=q[0]<=9999 and q[0] not in seen)
        seen.add(q[0])
        a,b=q[1:10],q[10:]
        validate(a)
        validate(b)
        tasks.append((q[0],a,b))
    require(offset==SIZE-32)
    return tuple(rows),tuple(tasks)


def build(rows,tasks):
    require(len(rows)==8 and len(tasks)==16)
    data=(HEAD.pack(MAGIC,MODEL,8,4,16)+b''.join(ROW.pack(*r) for r in rows)+
          b''.join(ITEM.pack(q,*a,*b) for q,a,b in tasks))
    packet=data+sha256(data).digest()
    parse(packet)
    return packet


def solve(rows,a,b):
    if a==NONE or b==NONE:return 1,0
    if a!=b:return 2,0
    op,out,key,col,cmp,v,k,x,y=a
    if col!=-1:
        rows=[r for r in rows if (r[col]==v,r[col]>v,r[col]<v)[cmp]]
    if not rows:return 3,0
    if op<=1:
        ranks=sorted(set(r[key] for r in rows),reverse=(op==0))
        if len(ranks)<k:return 3,0
        result=[r[out] for r in rows if r[key]==ranks[k-1]]
        if len(result)!=1:return 4,0
        return 0,result[0]
    if op<=3:
        if len(rows)<k:return 3,0
        return 0,rows[k-1 if op==2 else -k][out]
    index={r[0]:i for i,r in enumerate(rows)}
    if x not in index:return 3,0
    if op==6:
        if y not in index:return 3,0
        return 0,abs(rows[index[x]][key]-rows[index[y]][key])
    z=index[x]+(1 if op==4 else -1)
    if not 0<=z<len(rows):return 3,0
    return 0,rows[z][out]


class Session:
    """One volatile batch. A full rollback permits deliberate re-execution."""
    def __init__(self,pin):
        self.pin=pin
        self.pending=[]
        self.active=False

    def apply(self,raw):
        require(not self.active)
        rows,tasks=parse(raw,self.pin)
        answers=[[q,*solve(rows,a,b)] for q,a,b in tasks]
        self.pending=[(q,v) for q,s,v in answers if s==0]
        self.active=True
        return answers

    def rollback(self):
        require(self.active)
        reverse=[]
        while self.pending:reverse.append(self.pending.pop())
        self.active=False
        return reverse
