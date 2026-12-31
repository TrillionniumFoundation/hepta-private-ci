"""Compositional address instructions. No literals, corpus or entity names."""
import numpy as np
import hashlib

# Events. A and B are ordered participant references, not numeric IDs in the model.
FACT,GAIN,SPEND,GIVE,GET,CAPACITY,FREE,USED,WRITE,DELETE,MOVE,COPY,MORE,LESS,TOTAL,READ=range(16)
# Storage commands 1..5 reuse the frozen layer-36 balance machine.
OBS,INC,DEC,REFERENCE,VISIT=8,9,10,11,12
NAME,SINGULAR,FORMER,LATTER,ORDINAL,ELLIPSIS,EVERY,NONE=range(8)
SELECT,NEW,FIRST,LAST,POSITION,FOCUS,ALL=range(1,8)
TAG=12
SIZE=71680
def address(op,storage,a,b,same,typed,asserted,consistent):
    if op not in range(16):raise ValueError("operation")
    return op+sum(int(bool(v))<<(4+j) for j,v in enumerate((storage,a,b,same,typed,asserted,consistent)))
def selection(kind,count,clean,can_create,focus,rank):
    if kind not in range(8) or count<0:raise ValueError("mention")
    return 2048+kind+(min(count,3)<<3)+sum(int(bool(v))<<(5+j) for j,v in enumerate((clean,can_create,focus,rank)))
def program(i):
    if not 0<=i<2048:raise ValueError("event address")
    op=i&15
    storage,a,b,same,typed,asserted,coherent=[(i>>k)&1 for k in range(4,11)]
    if not all((a,typed,asserted,coherent)) or same:return 0
    if op!=READ and storage!=(CAPACITY<=op<=COPY):return 0
    if bool(b)!=(op in (GIVE,GET,MOVE,COPY,MORE,LESS,TOTAL)):return 0
    # low nibble A effect, second B effect, third optional relation ID.
    return (OBS,INC,DEC,DEC|(INC<<4),INC|(DEC<<4),1,2,3,4,5,
            5|(4<<4),VISIT|(4<<4),
            REFERENCE|(REFERENCE<<4)|(8<<8),REFERENCE|(REFERENCE<<4)|(9<<8),
            REFERENCE|(REFERENCE<<4)|(12<<8),VISIT)[op]
def resolve(i):
    if not 2048<=i<2560:raise ValueError("mention address")
    kind=i&7
    count=(i>>3)&3
    clean,create,focus,rank=[(i>>j)&1 for j in range(5,9)]
    if not clean:return 0
    if kind==NAME:return SELECT if count==1 else NEW if not count and create else 0
    if kind==SINGULAR:return SELECT if count==1 else 0
    if kind in (FORMER,LATTER):return (FIRST if kind==FORMER else LAST) if count==2 else 0
    if kind==ORDINAL:return POSITION if rank and count else 0
    if kind==ELLIPSIS:return FOCUS if focus and count else 0
    if kind==EVERY:return ALL if not create and count else 0
    return 0
def field():
    data=[(TAG<<24)|(i<<12)|(program(i) if i<2048 else resolve(i)) for i in range(2560)]
    return ((np.asarray(data,"u4")[:,None]>>np.arange(28))&1).astype("u1").ravel()
def sha(bits):
    return hashlib.sha256(bits.tobytes()).hexdigest()
class EntityBank:
    def __init__(self,bits,mode="primary"):
        if not isinstance(bits,np.ndarray) or bits.shape!=(SIZE,) or bits.dtype!=np.uint8:
            raise ValueError("entity shape")
        if not np.array_equal(bits,field()):raise ValueError("entity version")
        self.digest=sha(bits)
        self.words=tuple(int(w) for w in bits.reshape(-1,28)@(1<<np.arange(28)))
        self.mode=mode
        self.seen={}
    def lookup(self,i):
        if not 0<=i<2560:raise ValueError("address")
        w=self.words[i]
        if w>>12!=((TAG<<12)|i):raise ValueError("misaddress")
        self.seen[i]=self.seen.get(i,0)+1
        if self.mode=="direct":return program(i) if i<2048 else resolve(i)
        if self.mode=="zero":return 0
        if i>=2048:
            if self.mode=="nearest" and i&7==SINGULAR and (i>>3)&3 and i&128:return FOCUS
            if self.mode=="no_reference" and i&7!=NAME:return 0
        elif i&15 in (GIVE,GET,MOVE,COPY):
            if self.mode=="no_transfer":return 0
            if self.mode=="reverse":return ((w&15)<<4)|((w>>4)&15)
        return w&4095

if __name__=="__main__":
    w=field()
    print(w.size,int(w.sum()),sha(w))
    print(sum(bool(program(i)) for i in range(2048)),sum(bool(resolve(i)) for i in range(2048,2560)))
