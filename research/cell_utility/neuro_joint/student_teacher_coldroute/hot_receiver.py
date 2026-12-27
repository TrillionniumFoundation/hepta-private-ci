"""One immutable table per policy. The receiver has no archive, folds or current labels."""
from itertools import product
from struct import pack,unpack,unpack_from,iter_unpack

TIMES=("query","group")
KEYS=("H","pair","prefix","split")
MODES=("pure","gain","seen","shuffle")
RULES=tuple(product(TIMES,KEYS,MODES))
LABELS=("silent","all",*("/".join(r) for r in RULES))


def require(ok):
    if not ok:
        raise ValueError("invalid role-table record")


def quota(mask):
    require(1<=mask<8)
    return tuple(12//mask.bit_count() if mask&(1<<j) else 0 for j in range(3))


def width(mask):
    a,b,c=quota(mask)
    return (a+1)*(b+1)*(c+1)


def code(mask,tag,entries):
    if tag=="silent":
        require(not entries)
        return b""
    quota(mask)
    h=pack("<4sBBH",b"HPO1",mask,LABELS.index(tag),0)
    if tag=="all":
        require(not entries)
        return h
    category=tag.split("/")[1]
    values=sorted(entries)
    if category=="H":
        require(all(len(r)==1 and 0<=r[0]<1440 for r in values))
        return h+sum(1<<r[0] for r in values).to_bytes(180,"little")
    out=bytearray(h+pack("<H",len(values)))
    for r in values:
        if category=="pair":
            a,b=r
            require(0<=a<=1440 and 0<=b<1440)
        else:
            if category=="split":
                z,*r=r
                require(0<=z<width(mask))
                out.append(z)
            require(len(r) and all(0<=v<1440 for v in r))
            out+=pack("<H",len(r))
        out+=pack("<"+"H"*len(r),*r)
    return bytes(out)


def decode(mask,tag,packet):
    if tag in ("silent","all"):
        require(packet==code(mask,tag,set()))
        return frozenset()
    mode=tag.split("/")[1]
    table=set()
    if mode=="H":
        bitset=int.from_bytes(packet[8:],"little")
        table={(x,) for x in range(1440) if bitset&(1<<x)}
    else:
        n,=unpack_from("<H",packet,8)
        pos=10
        for _ in range(n):
            seq=()
            if mode=="split":
                seq=(packet[pos],)
                pos+=1
            size=2
            if mode!="pair":
                size,=unpack_from("<H",packet,pos)
                pos+=2
            table.add(seq+unpack_from("<"+"H"*size,packet,pos))
            pos+=2*size
        require(pos==len(packet))
    require(code(mask,tag,table)==packet)
    return frozenset(table)


def choices(z,prefix):
    first=prefix[-1]
    return ((first,),(prefix[-2] if len(prefix)>1 else 1440,first),prefix,(z,*prefix))


def read_prior(mask,payload):
    if payload==b"\0":
        return None,set()
    require(len(payload)==61 and payload[0]==12)
    identifiers=set()
    rows={}
    n=[0]*3
    yes=[0]*3
    for item,hit,h in iter_unpack("<HBH",payload[1:]):
        t=item>>14
        require(t<3 and h<1440 and hit<=1 and item not in identifiers)
        identifiers.add(item)
        n[t]+=1
        yes[t]+=hit
        rows[h]=rows.get(h,0)+5*hit-1
    require(tuple(n)==quota(mask))
    a,b,c=yes
    return a+(n[0]+1)*(b+c*(n[1]+1)),{h for h,v in rows.items() if v>0}


class Receiver:
    """Independent tables sharing the same paid packet for fair offline replay."""
    def __init__(self,mask,packets):
        require(len(packets)==len(LABELS))
        self.mask=mask
        self.tables=[decode(mask,k,p) for k,p in zip(LABELS,packets,strict=True)]
        self.closed=True

    def accept(self,payload):
        require(self.closed)
        self.z,self.active=read_prior(self.mask,payload)
        self.history=[]
        self.first=None
        self.closed=False

    def query(self,pair):
        require(not self.closed)
        h,=unpack("<H",pair)
        require(h<1440)
        self.history.append(h)
        if h not in self.active:
            return 0
        lookup=choices(self.z,tuple(self.history))
        if self.first is None:
            self.first=lookup
        actions=2
        for j,table in enumerate(self.tables[2:]):
            key=(lookup if j<16 else self.first)[(j//4)%4]
            if key in table:
                actions|=1<<(j+2)
        return actions

    def finish(self):
        require(not self.closed)
        self.history=self.active=self.first=None
        self.closed=True
