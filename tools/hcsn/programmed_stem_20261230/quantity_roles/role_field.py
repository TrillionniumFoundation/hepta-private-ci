"""One 1B row bank, two audited finite maps, no language examples."""
import hashlib
import numpy as np

BITS=71680
C,F,U=1,2,4
# State masks C,F,U count a total capacity, its available and its occupied part.
# Observation means an absolute fact. A write and a deletion are signed changes.
OBS_C,OBS_F,OBS_U,WRITE,DELETE,RESERVE,RELEASE=range(1,8)
KEEP,ASSIGN,UP,DOWN=range(4)
# Low 12 bits are payload, next 12 logical address, high four format.
TAG=11
def actor_index(comparison,known_left,known_right,ask_left,ask_right,ask_sum,more,less,known_sum,dimensions,identity):
    return sum(int(bool(b))<<i for i,b in enumerate((
        comparison,known_left,known_right,ask_left,ask_right,ask_sum,more,less,known_sum,dimensions,identity)))

def actor(i):
    if not 0<=i<2048:raise ValueError("actor index")
    comparing,l,r,x,y,s,p,m,combined,ok,unique=[(i>>k)&1 for k in range(11)]
    if not (ok and unique) or x+y+s!=1:return 0
    if comparing:
        if p+m!=1 or l+r+combined!=1:return 0
        source=1 if l else 2 if r else 3
        op=8 if p else 9
    else:
        if not (l and r) or p or m or combined:return 0
        source=4
        op=0
    request=x+2*y+3*s
    return request|(source<<2)|(op<<5)

def memory_index(mask,event,request,reliable):
    if mask not in range(8) or event not in range(8) or request not in range(4):
        raise ValueError("storage index")
    return 2048+mask+(event<<3)+(request<<6)+(int(bool(reliable))<<8)

def memory(i):
    if not 2048<=i<2560:raise ValueError("storage index")
    mask=i&7
    event=(i>>3)&7
    goal=(i>>6)&3
    trusted=(i>>8)&1
    if not trusted or mask not in (0,C,F,U,7) or event==0:return 0
    cmds=[KEEP,KEEP,KEEP]
    close=False
    if event<=OBS_U:
        flag=1<<(event-1)
        cmds[event-1]=ASSIGN
        mask|=flag
        if mask.bit_count()==2:
            mask=7
            close=True
    else:
        if not mask&(F|U):return 0
        occupies=event in (WRITE,RESERVE)
        if mask&F:cmds[1]=DOWN if occupies else UP
        if mask&U:cmds[2]=UP if occupies else DOWN
    if goal and not mask&(1<<(goal-1)):return 0
    return mask|(cmds[0]<<3)|(cmds[1]<<5)|(cmds[2]<<7)|(int(close)<<9)|(goal<<10)

def word(i):
    code=actor(i) if i<2048 else memory(i)
    return (TAG<<24)|(i<<12)|code

def field():
    words=np.asarray([word(i) for i in range(2560)],"u4")
    return ((words[:,None]>>np.arange(28))&1).astype("u1").ravel()

def sha(x):return hashlib.sha256(x).hexdigest()

class Bank:
    def __init__(self,bits=None,mode="primary"):
        expected=field()
        if bits is None:bits=expected
        if not isinstance(bits,np.ndarray) or bits.dtype!=np.uint8 or bits.shape!=(BITS,):
            raise ValueError("role field shape")
        if not np.array_equal(bits,expected):raise ValueError("role version")
        self.profile=sha(bits.tobytes())
        self.words=tuple(int(z) for z in bits.reshape(-1,28)@(1<<np.arange(28)))
        self.mode=mode
        self.read={}
    def fetch(self,i):
        if not 0<=i<len(self.words):raise ValueError("word address")
        w=self.words[i]
        if w>>12!=(TAG<<12)|i:raise ValueError("misaddress")
        self.read[i]=self.read.get(i,0)+1
        if self.mode=="direct":return actor(i) if i<2048 else memory(i)
        if self.mode=="zero":return 0
        if self.mode=="exchange" and i<2048:
            # Deliberately corrupt the requested actor, retaining the same available slots.
            ask=w&3
            if ask in (1,2):return (w&4092)|(3-ask)
        if self.mode=="opposite" and i>=2048:
            # Reverse the sign of write/delete effects, leaving observations intact.
            for offset in (5,7):
                if ((w>>offset)&3)>=UP:w^=1<<offset
        return w&4095

if __name__=="__main__":
    x=field()
    print(x.size,int(x.sum()),sha(x.tobytes()))
    print(sum(bool(actor(i)) for i in range(2048)),sum(bool(memory(i)) for i in range(2048,2560)))
