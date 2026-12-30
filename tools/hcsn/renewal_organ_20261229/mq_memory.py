"""Exact addressed relation weights with two Q38 rows per output, private child patches."""
from pathlib import Path
import sys,json,struct
from hashlib import sha256
sys.path.insert(0,str(Path(__file__).resolve().parent))
from hia_q38 import Q,S,CarryNative
from mq_facts import check,digest
MAX=Q*Q-1
def qid(s):
    check(isinstance(s,str) and s.startswith('Q') and s[1:].isdigit() and 0<int(s[1:])<MAX,'numeric entity')
    return int(s[1:])
def pack(u):
    check(0<=u<=MAX,'object extent')
    hi,lo=divmod(u,Q)
    return hi*(S//Q),lo*(S//Q)
def page_id(page):
    return digest(struct.pack('<20Q',*page))
def address(key):
    subject,relation=key
    check(relation.startswith('P') and relation[1:].isdigit(),'property')
    block,slot=divmod(qid(subject),10)
    return (relation,block),slot
def single(objects):
    return next(iter(objects)) if len(objects)==1 else None
def write(page,slot,object_id):
    v=2*slot
    return page[:v]+pack(object_id)+page[v+2:]
ZERO=(0,)*20
class Parent:
    def __init__(self,table,engine):
        self.engine=engine
        self.pages={}
        for key,targets in table.items():
            pg,s=address(key)
            value=qid(single(targets)) if len(targets)==1 else MAX
            p=self.pages.get(pg,ZERO)
            check(not any(p[2*s:2*s+2]),'page alias')
            self.pages[pg]=write(p,s,value)
        self.start=self.fingerprint()
    def fingerprint(self):
        items=[(k,page_id(p)) for k,p in sorted(self.pages.items())]
        return digest(json.dumps(items,separators=(',',':')).encode())
    def lookup(self,key):
        return self.pages.get(key,ZERO)
    def get(self,key):
        pg,s=address(key)
        p=self.lookup(pg)
        inputs=[0]*32
        inputs[s]=Q
        rows=[(i//2,0,w,0,0) for i,w in enumerate(p)]
        y,carry=self.engine.step(inputs,rows,[0]*20)
        check(not any(carry) and not any(v for i,v in enumerate(y) if i//2!=s),'one-hot separation')
        t=Q*y[2*s]+y[2*s+1]
        return 'Q'+str(t) if 0<t<MAX else None
class Cell(Parent):
    def __init__(self,base):
        self.engine=base.engine
        self.base=base
        self.pages={}
        self.claim={}
        self.enabled=True
    def lookup(self,key):
        check(self.enabled,'retired child')
        return self.pages.get(key,self.base.lookup(key))
    def assign(self,key,target):
        pg,s=address(key)
        if key in self.claim:check(self.claim[key]==target,'conflicting request')
        self.pages[pg]=write(self.lookup(pg),s,qid(target))
        self.claim[key]=target
    def verify(self):
        touched=0
        count=0
        for pg,p in self.pages.items():
            parent=self.base.lookup(pg)
            for j in range(10):
                key=('Q'+str(10*pg[1]+j),pg[0])
                off=2*j
                if key in self.claim:
                    count+=1
                    check(self.get(key)==self.claim[key],'direct')
                else:
                    check(p[off:off+2]==parent[off:off+2],'neighbor')
                    touched+=1
        check(count==len(self.claim),'coverage')
        return touched
    def close(self):
        self.pages.clear()
        self.claim.clear()
        self.enabled=False
