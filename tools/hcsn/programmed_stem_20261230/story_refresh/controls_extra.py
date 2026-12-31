"""An explicit four-bit register and irreversible loss probes on independent latch copies."""
import sys, json, itertools, tempfile
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from cell import (Kernel,Cell,sense,ticks,LOW,HIGH,MAX_STEPS,UNIT,READ,DT,need)
from controls import tier,sha
from experiment import panel
from latest import Latest

class Nibbles(Cell):
    """Only persistent array is a packed four-bit source ID per live row."""
    def __init__(self,k,x,**kw):
        super().__init__(k,x,'register',**kw)
        self.n=len(x)
        v=np.zeros((self.n+1)//2*2,dtype=np.uint8)
        v[:self.n]=self.code
        self.packed=v[::2]|(v[1::2]<<4)
        del self.code
    def read(self,now,y,**kw):
        need('probe' not in kw)
        self.code=np.stack((self.packed&15,self.packed>>4),axis=1).reshape(-1)[:self.n]
        try:return super().read(now,y,**kw)
        finally:del self.code

def identity(k,x,y,base):
    t=tier.oracle()
    pairs={}
    for i,j in itertools.combinations(range(11),2):
        collision=(t[i]*t[j]<0)
        need(collision.any())
        pairs[i,j]=int(collision.sum())
    for n in range(1,12):
        nibbles=Nibbles(k,x[:n])
        need(nibbles.bytes()==(n+1)//2 and np.array_equal(nibbles.read(0,y),base[:n]))
    c=Nibbles(k,x)
    for _ in range(1024):need(c.advance(c.age+HIGH))
    need(np.array_equal(c.read(c.age,y),base))
    return dict(pairs=len(pairs),minimum_disagreement=min(pairs.values()),
                bits_per_single_source=4,packed_bytes_11=c.bytes(),retained=1024)

def coherence(k,x,y,base):
    t=tier.oracle()
    targets=[]
    for mode in ('state','probe','register','replay','nibbles'):
        orig=x[:1]
        if mode in ('state','probe'):
            c,d=Cell(k,orig),Cell(k,x[1:2])
            for _ in range(6):
                need(c.advance(c.age+HIGH) and d.advance(d.age+HIGH))
            if mode=='state':
                c.a=d.a.copy()
                c.b=d.b.copy()
                need(c.advance(c.age+HIGH) and c.gen==1)
            else:
                bad=np.zeros_like(c.a)
                bad[0,:2]=[.008,-.008]
                need(c.advance(c.age+HIGH,probe=bad) and c.gen==1)
            for _ in range(21):need(c.advance(c.age+HIGH))
        elif mode=='register':
            c=Cell(k,orig,mode)
            c.code[0]=1
        elif mode=='replay':
            c=Cell(k,orig,mode)
            c.source[:]=x[1]
        else:
            c=Nibbles(k,orig)
            c.packed[0]^=1
        z=c.read(c.age,y)[0]
        need(np.array_equal(z,base[1]) and not np.array_equal(z,base[0]))
        errors=int((z*t[0]<0).sum())
        need(errors>0)
        targets.append(dict(fault=mode,wrong_as_source=1,wrong_bits=errors,
                    conflicting_addresses=int((z*t[0]<0).any(1).sum()),
                    post_generations=c.gen,read_accepted=True))
    return targets
def guards(k,x,y,base):
    out={}
    for typ in ('hia','latest','register','replay'):
        c=Latest(k,x,ttl=10*HIGH) if typ=='latest' else Cell(k,x,typ,ttl=10*HIGH)
        for _ in range(10):need(c.advance(c.age+HIGH))
        need(np.array_equal(c.read(c.age,y),base))
        old=c.age
        need(c.read(c.age+LOW,y) is None and c.read(old,y) is None)
        need(not c.advance(c.age+LOW))
        out['expired_'+typ]=dict(refreshed=c.gen,reason=c.failure)
    for name,delta in [('repeat',0),('negative',-LOW),('skip',HIGH+1),('short',LOW-1),('boolean',True)]:
        c=Cell(k,x)
        need(not c.advance(delta) and c.read(0,y) is None)
        out[name]=c.failure
    c=Cell(k,x)
    need(not c.advance(LOW,kick=np.full_like(c.a,2.**-13)))
    out['large_kick']=c.failure
    c=Cell(k,x)
    c.a[:]=.5
    need(c.read(0,y) is None)
    for _ in range(7):c.advance(c.age+HIGH)
    need(c.failure=='ambiguous_refresh')
    out['collapsed']=c.failure
    c=Cell(k,x,limit=0)
    for _ in range(7):c.advance(c.age+HIGH)
    need(c.failure=='generation_limit')
    out['locked']=c.failure
    # Deliberately fake primitive output in this private instance. Existing HIA code is unchanged.
    test=Kernel(native=False)
    test._fn=lambda a,b,t:0
    c=Cell(test,x)
    need(not c.advance(LOW) and c.failure=='timer_fault')
    out['failed_native']=c.failure
    p=Nibbles(k,x)
    p.packed[0]=15
    need(p.read(p.age,y) is None)
    out['invalid_code']='refused'
    return out

def tests():
    k=Kernel()
    x,y,base=panel(k)
    return dict(identity=identity(k,x,y,base),coherent_loss=coherence(k,x,y,base),
                controls=guards(k,x,y,base))
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        tempfile.tempdir=tmp
        print(json.dumps(tests(),indent=1,sort_keys=True))
