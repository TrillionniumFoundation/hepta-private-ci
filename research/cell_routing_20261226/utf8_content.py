"""Independent UTF-8 oracle for a native integer count learner and binary64 readout."""
from codecs import getincrementaldecoder
from collections import Counter
from struct import pack

from byte_mix import FIRST,CONT,NARROW
from massive_panel import require
from native_entry import WordMachine

STOP=256
UNIT=1<<30
SIZE=80544
IMAGE="331815f48c3782fcc99f6a464b34387eadd8223035a58a9f36c370aeade15fd1"
SETS=(FIRST,CONT,CONT,CONT,NARROW[224],NARROW[237],NARROW[240],NARROW[244])
LETTERS=tuple(tuple(sorted(values)) for values in SETS)
SPECIAL={224:4,237:5,240:6,244:7}
SLOTS=[(s,g) for s in range(8) for g in range(-1,32 if s==0 else 8)]
LIMIT=3000


class Kernel(WordMachine):
    image=IMAGE


def encode(words):
    return [v for w in words for v in (*w.encode("utf8"),STOP)]


def frame(train,items,sample=0):
    return pack(f"<{len(train)+len(items)+3}Q",len(train),len(items),sample,*train,*items)


def size(n):
    return SIZE+n*16


class Prefix:
    def __init__(self):
        self.reader=getincrementaldecoder("utf-8")("strict")
        self.last=STOP

    def slot(self):
        pending=self.reader.getstate()[0]
        if not pending:
            return (0,31 if self.last==STOP else self.last%32)
        lead=pending[0]
        length=2 if lead<224 else 3 if lead<240 else 4
        state=length-len(pending)
        if len(pending)==1:
            state=SPECIAL.get(lead,state)
        return (state,self.last%8)

    def append(self,x):
        if x==STOP:
            self.reader.decode(b"",final=True)
            self.reader.reset()
        else:
            self.reader.decode(bytes([x]))
        self.last=x


class Counts:
    def __init__(self):
        self.rows={k:Counter() for k in SLOTS}
        self.cdf={}

    def add(self,slot,x):
        self.cdf.clear()
        for key in (slot,(slot[0],-1)):
            self.rows[key][x]+=1
            self.rows[key][-1]+=1

    def merge(self,other,scale=1):
        require(type(scale) is int and abs(scale)==1,"combine")
        dest=Counts()
        for key,row in self.rows.items():
            r=row.copy()
            if scale==1:
                r.update(other.rows[key])
            else:
                r.subtract(other.rows[key])
            require(all(v>=0 for v in r.values()) and r.total()==2*r[-1],"negative count")
            dest.rows[key]=r
        return dest

    def raw(self):
        values=[]
        for (s,g) in SLOTS:
            r=self.rows[s,g]
            require(sum(r[x] for x in LETTERS[s])==r[-1],"normalization")
            values += [r[-1],*(r[y] for y in LETTERS[s])]
            values += [0]*((180 if s==0 else 64)-len(LETTERS[s]))
        require(8*len(values)==SIZE,"layout")
        return pack(f"<{len(values)}Q",*values)

    def factors(self,slot,y):
        s=slot[0]
        prior=self.rows[s,-1]
        row=self.rows[slot]
        mass=prior[-1]+len(LETTERS[s])
        return row[y]*mass+8*(1+prior[y]),(row[-1]+8)*mass

    def endpoints(self,slot):
        if slot in self.cdf:
            return self.cdf[slot]
        from itertools import accumulate
        t=[self.factors(slot,y) for y in LETTERS[slot[0]]]
        upper=tuple(accumulate(q for q,d in t))
        require(all(d==upper[-1] and 0<q<=d for q,d in t),"mass")
        self.cdf[slot]=upper
        return upper


def train(values):
    c=Counts()
    p=Prefix()
    for x in values:
        slot=p.slot()
        p.append(x)
        c.add(slot,x)
    require(p.last==STOP,"training terminator")
    return c


def replay(model,items,sample):
    from bisect import bisect_right
    p=Prefix()
    for x in items:
        slot=p.slot()
        if sample:
            require(0<=x<UNIT,"ticket")
            upper=model.endpoints(slot)
            index=bisect_right(upper,(upper[-1]*x)//UNIT)
            y=LETTERS[slot[0]][index]
        else:
            y=x
        p.append(y)
        n,d=model.factors(slot,y)
        yield y,n/d
    require(sample or p.last==STOP,"scoring terminator")


def oracle(training,items,sample):
    if (len(training)>65536 or len(items)>LIMIT or sample not in (0,1)):
        return 2,None
    try:
        model=train(training)
        sequence=b"".join(pack("<Qd",y,p) for y,p in replay(model,items,sample))
    except (ValueError,OverflowError):
        return 2,None
    return 0,model.raw()+sequence
