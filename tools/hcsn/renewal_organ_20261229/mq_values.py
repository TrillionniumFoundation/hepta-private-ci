"""Dual-column HIA value bank with private world descriptors and clone on write."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import struct,sys,time,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mq_runner import facts,mem,hia,check,file
from hia_q38 import S,Q

class Values:
    def __init__(self,engine,objects):
        self.engine=engine
        self.length=len(objects)
        self.blocks=[]
        self.hits=0
        self.odd=0
        for j in range(0,self.length,20):
            buf=[0]*40
            for k,obj in enumerate(objects[j:j+20]):
                z=mem.pack(mem.qid(obj))
                buf[k*2:k*2+2]=[x//2 for x in z]
            self.blocks.append(tuple((k//2,10+k//2,buf[k],buf[20+k],0) for k in range(20)))
    def raw(self):
        return b''.join(struct.pack('<QQ',a,b) for blk in self.blocks for _,_,a,b,_ in blk)
    def at(self,n):
        check(type(n) is int and 0<=n<self.length,'value index')
        i,t=divmod(n,20)
        x=[0]*32
        x[t]=Q
        y,c=self.engine.step(x,self.blocks[i],[0]*20)
        self.hits+=1
        slot=t%10
        check(all((a==b==0 or j//2==slot) and b in (0,S//2)
                  for j,(a,b) in enumerate(zip(y,c,strict=True))),'bank')
        self.odd+=sum(bool(a) for a in c)
        hi,lo=[y[j]*2+int(c[j]!=0) for j in (slot*2,slot*2+1)]
        u=Q*hi+lo
        check(0<u<mem.MAX and hi<Q and lo<Q,'bad word')
        return 'Q'+str(u)

class Scope:
    def __init__(self,base,values,pairs):
        self.base=base
        self.values=values
        self.pairs=dict(pairs)
        self.active=True
    def get(self,k):
        check(self.active,'closed')
        if k in self.pairs:
            bank,n=self.pairs[k]
            return bank.at(n)
        return self.base.get(k)
    def bud(self,edits):
        check(self.active,'closed')
        local=Values(self.base.engine,list(edits.values()))
        both=self.pairs.copy()
        both.update((k,(local,j)) for j,k in enumerate(edits))
        return Scope(self.base,local,both)
    def close(self):
        self.active=False
        self.pairs.clear()
        self.values=None

class Circuit:
    """Keep no target IDs in the runtime metadata. IDs must be recovered from the weights."""
    def __init__(self,base,worlds):
        self.base=base
        ids={}
        keys={}
        starts=[0]
        pairs=[]
        for d in worlds:
            for k,v in sorted(d.items()):
                pairs.append((keys.setdefault(k,len(keys)),ids.setdefault(v,len(ids))))
            starts.append(len(pairs))
        check(max(len(ids),len(keys),len(pairs))<65536,'width')
        self.values=Values(base.engine,list(ids))
        self.keys=tuple(keys)
        self.starts=struct.pack('<%dH'%len(starts),*starts)
        self.pairbytes=b''.join(struct.pack('<HH',*pair) for pair in pairs)
        self.n=len(starts)-1
    def view(self,i):
        check(type(i) is int and 0<=i<self.n,'view')
        a,b=struct.unpack_from('<HH',self.starts,2*i)
        check(0<=a<=b<=len(self.pairbytes)//4,'scope')
        pairs={self.keys[j]:(self.values,t) for j,t in struct.iter_unpack('<HH',self.pairbytes[4*a:4*b])}
        check(len(pairs)==b-a,'duplicate')
        return Scope(self.base,self.values,pairs)
    def receipt(self):
        keymap=json.dumps(self.keys,separators=(',',':')).encode()
        payload=self.values.raw()
        arrays=[payload,keymap,self.starts,self.pairbytes]
        return dict(sha256=[sha256(b).hexdigest() for b in arrays],bytes=list(map(len,arrays)),
            total=sum(map(len,arrays)),worlds=self.n,keys=len(self.keys),
            targets=self.values.length,pages=len(self.values.blocks))
