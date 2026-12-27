"""Reader side. No target outcomes or unrequested history enter the client."""
from collections import Counter
from struct import iter_unpack

STUDENTS=("current","H","pooled","split","pooled_backoff","split_backoff")
RULES=("pure","price")
LANE=16384


def require(test):
    if not test:
        raise ValueError("invalid delayed-feedback stream")


def rule(row):
    if not row:
        return 0
    up,down=row
    return int(up>0 and down==0)+2*int(4*up>down)


def update(table,key,yes):
    counts=table.setdefault(key,[0,0])
    counts[1-yes]+=1
    require(max(counts)<=65535)


class Client:
    """Compare isolated heads in parallel. Give them only their own sufficient counts."""
    def __init__(self,quota,permitted=False):
        require(len(quota)==3 and 1<=sum(quota)<=12 and min(quota)>=0)
        self.quota=tuple(quota)
        self.permitted=permitted
        self.completed=[0,0,0]
        self.opened=False
        self.history={}
        self.learned=set()
        self.raw={}
        self.merged={}
        self.tagged={}
        self.cost=Counter()

    def receipt(self,packet):
        require(not self.opened)
        if not self.permitted:
            require(packet==b"\0")
        active=self.permitted and min(self.completed)>=24
        expected=sum(self.quota) if active else 0
        require(len(packet)==1+5*expected and packet[0]==expected)
        self.current={}
        batch=set()
        lanes=[0]*3
        for sid,y,h in iter_unpack("<HBH",packet[1:]):
            t,j=divmod(sid,LANE)
            require(t<3 and j<self.completed[t] and y<2 and h<1440 and sid not in batch)
            batch.add(sid)
            lanes[t]+=1
            if sid in self.history:
                require(self.history[sid][0]==h)
            a=self.current.setdefault(h,[0,0,0])
            a[0]+=y
            a[1]+=1-y
            a[2]+=1<<(8*t+4*(1-y))
        require(tuple(lanes)==(self.quota if active else (0,0,0)))
        for sid,y,h in iter_unpack("<HBH",packet[1:]):
            if sid in self.learned:
                continue
            self.learned.add(sid)
            update(self.raw,h,y)
            if sid in self.history:
                _,pooled,detail=self.history[sid]
                update(self.merged,pooled,y)
                update(self.tagged,detail,y)
                self.cost["linked"]+=1
        self.cost["bytes"]+=len(packet)
        self.cost["reads"]+=expected
        self.cost["active"]+=int(active)
        self.active=active
        self.memo={}
        self.opened=True

    def decide(self,h):
        require(self.opened and 0<=h<1440)
        if not self.active:
            return 0
        if h not in self.memo:
            up,down,code=self.current.get(h,(0,0,0))
            pooled=(h<<8)+(down<<4)+up
            detail=(h<<24)+code
            a=self.raw.get(h)
            b=self.merged.get(pooled)
            c=self.tagged.get(detail)
            heads=((up,down),a,b,c,b or a,c or b or a)
            mask=sum(rule(v)<<(2*i) for i,v in enumerate(heads))
            self.memo[h]=(mask,pooled,detail)
        return self.memo[h][0]

    def close(self,queries):
        # Bind the just-closed family. This happens after all predictions.
        require(self.opened)
        for sid,h in queries:
            t,j=divmod(sid,LANE)
            require(t<3 and self.completed[t]==j and 0<=h<1440)
            if self.active:
                _,pooled,detail=self.memo[h]
                self.history[sid]=(h,pooled,detail)
            self.completed[t]+=1
        self.opened=False
        self.memo=self.current=None

    def invoice(self):
        require(not self.opened)
        a,b,c=map(len,(self.raw,self.merged,self.tagged))
        n=len(self.history)
        heads=[0,6144+6*a,6144+5*n+7*b,6144+7*n+9*c,
               6144+5*n+6*a+7*b,6144+7*n+6*a+7*b+9*c]
        return [self.cost["active"],self.cost["reads"],self.cost["bytes"]+1,len(self.learned),
                self.cost["linked"],n,2*n,a,b,c,*heads]
