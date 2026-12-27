"""Sealed, block-local clients and sorted, packed source directories. No task names."""
from collections import Counter
from hashlib import sha256
from struct import pack,unpack_from

from ..student_teacher_crossstream.student import LEVELS, MASKS, apply, select, decision, clock, stop
from ..student_teacher_crossfields.reader import require

ARMS=("demand","matched")


def payload(level,key):
    if level=="H":
        require(type(key) is int and 0<=key<1440)
        return pack("<H",key)
    require(level=="R" and type(key) is bytes and 0<len(key)<65536)
    return pack("<H",len(key))+key


def extract(level,b):
    n,=unpack_from("<H",b)
    if level=="H":
        require(len(b)==2 and n<1440)
        return n
    require(level=="R" and len(b)==2+n and n)
    return b[2:]


def build(level,entries):
    """Keys and serials only. Last value in event order wins, independently of sign."""
    last={}
    read=scan=0
    for key,serial in entries:
        wire=payload(level,key)
        last[wire]=serial
        scan+=2+len(wire)
        read+=1
    n=len(last)
    b=bytearray(pack("<I",n))
    if level=="R":
        b.extend(bytes(4*n))
    for j,key in enumerate(sorted(last)):
        if level=="R":
            b[4+j*4:8+j*4]=pack("<I",len(b))
        b.extend(key)
        b.extend(pack("<H",last[key]))
    return bytes(b),Counter(identifiers=read,scan=scan,keys=n,bytes=len(b),headers=4,
                            offsets=4*n*int(level=="R"),index_count=1)


def find(level,b,key):
    n,=unpack_from("<I",b)
    left,right=0,n
    while left<right:
        i=(left+right)//2
        if level=="H":
            offset=4+i*4
            end=offset+2
        else:
            offset,=unpack_from("<I",b,4+i*4)
            end=offset+2+unpack_from("<H",b,offset)[0]
        q=b[offset:end]
        if key==q:
            return unpack_from("<H",b,end)[0]
        if key<q:
            right=i
        else:
            left=i+1
    return None


def send(archive,index,request,fixed):
    # Two mutually isolated experimental replies to the same authorized query.
    level=LEVELS[request[0]]
    key=extract(level,request[1:])
    serial=find(level,index,request[1:])
    if serial is None:
        return b"\0",b"\0"
    col=LEVELS.index(level)
    require(archive[serial][0][col]==key)
    other=payload(level,archive[fixed][0][col])
    return (pack("<BH",1+archive[serial][1],serial),
            pack("<BHB",1,fixed,archive[fixed][1])+other)


def receive(level,arm,wire,key):
    if wire==b"\0":
        return None
    marker,serial=unpack_from("<BH",wire)
    if arm=="demand":
        require(len(wire)==3 and marker in (1,2))
        return serial,key,marker-1
    require(arm=="matched" and marker==1 and wire[3] in (0,1))
    return serial,extract(level,wire[4:]),wire[3]


class Client:
    """For this block, source lane(s) and cap are fixed before the first opportunity."""
    def __init__(self,level,mask,lanes,ready):
        require(level in LEVELS and mask in MASKS)
        self.level=level
        self.limit=24//mask.bit_count()
        self.plan={t:select(log,self.limit) for t,log in enumerate(lanes) if ready and mask>>t&1}
        self.requests=set()
        self.taken=Counter()
        self.audited={arm:set() for arm in ARMS}
        self.table={arm:{} for arm in ARMS}
        self.hash=sha256()
        self.stats=Counter(active=int(ready),cap=24*int(ready),blocks=1)

    def step(self,key,source,indices,timing):
        if self.plan and key not in self.requests and any(self.taken[t]<self.limit for t in self.plan):
            self.requests.add(key)
            msg=bytes([LEVELS.index(self.level)])+payload(self.level,key)
            for t,ordered in self.plan.items():
                if self.taken[t]==self.limit:
                    continue
                data=send(source,indices[t],msg,ordered[self.taken[t]])
                self.hash.update(bytes([t])+msg+data[0]+data[1])
                self.stats.update(calls=1,requests=len(msg),demand=len(data[0]),matched=len(data[1]))
                require((data[0]==b"\0")== (data[1]==b"\0"))
                if data[0]==b"\0":
                    self.stats["empty"]+=1
                    continue
                self.taken[t]+=1
                self.stats["labels"]+=1
                self.stats[f"lane{t}"]+=1
                for arm,wire in zip(ARMS,data,strict=True):
                    serial,observation,bit=receive(self.level,arm,wire,key)
                    require(serial>>14==t and serial not in self.audited[arm])
                    self.audited[arm].add(serial)
                    apply(self.table[arm],(observation,bit),1)
        return [decision(self.table[arm],key) for arm in ARMS]

    def settle(self):
        stats=self.stats
        stats.update(distinct_requests=len(self.requests),unused=stats["cap"]-stats["labels"])
        require(stats["labels"]==sum(self.taken.values())<=stats["cap"])
        require(all(k<=self.limit for k in self.taken.values()))
        require(stats["demand"]==stats["calls"]+2*stats["labels"])
        require(stats["calls"]==stats["labels"]+stats["empty"])
        require(all(len(ids)==stats["labels"] for ids in self.audited.values()))
        return stats


def create(source,lanes,timing):
    start=clock()
    available=min(map(len,lanes))>=24
    tables={}
    costs={}
    if available:
        for j,level in enumerate(LEVELS):
            for t,ids in enumerate(lanes):
                t0=clock()
                out,c=build(level,((source[serial][0][j],serial) for serial in ids))
                stop(timing,f"build_{level}_{t}",t0)
                tables.setdefault(level,{})[t]=out
                costs[level,t]=c
    stop(timing,"index",start)
    group={(level,mask):Client(level,mask,lanes,available) for level in LEVELS for mask in MASKS}
    return available,group,tables,costs


def query(key,group,source,tables,timing):
    alerts=[0,0]
    covered=[0,0]
    for i,((level,_),client) in enumerate(group.items()):
        fixed=key[LEVELS.index(level)]
        before=clock()
        replies=client.step(fixed,source,tables.get(level),timing)
        stop(timing,f"query_{level}_{1+i%7}",before)
        for n,(bits,valid) in enumerate(replies):
            alerts[n]|=bits<<(2*i)
            covered[n]|=valid<<i
    return [pack("<IH",alerts[i],covered[i]) for i in range(2)]
