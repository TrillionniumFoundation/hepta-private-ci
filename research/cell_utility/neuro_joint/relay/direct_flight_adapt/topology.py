"""Broker computes alternate shifts from primary support only."""
from ..direct_flight.simulator import check
from ..direct_flight.run import tick,elapsed
from ..direct_flight_meter.codec import SUPPORT
from ..direct_flight_monotone.match import Assignment,receiver,Stable,MatchingRoot
from ..direct_flight_half.front import combine
from ..direct_flight_mesh.model import INF
from io import BytesIO

MODES = ("exact","pooled","exact_wrong","pooled_wrong")
SITES = tuple(range(1,8))
FEATURES = ("active","changed","nonzero","tie","edges","responded","unique_replies")


def add(clock,key,t):
    old = clock.setdefault(key,[0,0])
    wall,cpu = elapsed(t)
    old[0] += wall
    old[1] += cpu


class Topology:
    def __init__(self,mode,edges):
        check(mode in MODES,"registered")
        self.pooled = mode.startswith("pooled")
        self.wrong = mode.endswith("_wrong")
        self.history = [None]+[[0]*384 for _ in SITES]
        self.day = -1
        self.clock = {}
        self.dates = []
        self.shift = {}
        self.peak = self.frames = 0
        start = tick()
        self.edges = edges
        roster = {pair:k for k,pair in edges.items()}
        self.legs = {k:[(roster[a,u],roster[u,b]) for u in range(20)
                        if u not in (a,b) and (a,u) in roster and (u,b) in roster]
                     for k,(a,b) in edges.items()}
        add(self.clock,"setup",start)

    def update(self,t,changes):
        start = tick()
        check(self.frames+1==t and self.day==(t-1)//12,"only after barrier")
        for i in SITES:
            mask = changes[i]
            while mask:
                bit = mask&-mask
                k = bit.bit_length()-1
                self.history[i][k] += 1
                mask ^= bit
        self.frames += 1
        add(self.clock,"observe",start)

    def plan(self,day):
        start = tick()
        check(day==self.day+1 and self.frames==12*day and day<12,"no future")
        self.day = day
        self.shift = {}
        self.peak = max(self.peak,max(map(max,self.history[1:])))
        check(self.peak<=day*12,"binary updates")
        def total(i,k,j):
            if self.pooled:
                return sum(self.history[i][3*k:3*k+3])
            return self.history[i][3*k+j]
        if self.peak==0:
            self.shift = dict.fromkeys((3*k+j for k in self.edges for j in range(3)),(day%6,False,True))
        else:
            for k,pairs in self.legs.items():
                for j in ([0] if self.pooled else range(3)):
                    score = [0]*6
                    for left,right in pairs:
                        a = [0]+[total(i,left,j) for i in SITES]
                        b = [0]+[total(i,right,j) for i in SITES]
                        if not any(a) or not any(b):
                            continue
                        for i in SITES:
                            for offset in range(6):
                                dest = receiver(i,offset)
                                use = 1+dest%7 if self.wrong else dest
                                score[offset] += a[i]*b[use]+b[i]*a[use]
                    high = max(score)
                    pick = min(range(6),key=lambda m:(-score[m],(m-day)%6))
                    for z in (range(3) if self.pooled else [j]):
                        self.shift[3*k+z] = pick,high>0,score.count(high)>1
        self.dates.append([sum(1 for m,h,t in self.shift.values() if m!=day%6),
                           sum(int(h) for m,h,t in self.shift.values()),
                           sum(int(t) for m,h,t in self.shift.values())])
        add(self.clock,"plan",start)


def received(t,up):
    decoded = [None]*8
    for i in SITES:
        raw = SUPPORT.encode(t,up[i])
        value,n = SUPPORT.receive(t,BytesIO(raw).read)
        check(n==len(raw) and value==up[i],"paid support")
        decoded[i] = value
    return decoded


class Scheduled(Assignment):
    def __init__(self,topology):
        super().__init__()
        self.topology = topology
        self.modified = self.picked = self.ties = 0
        self.schedule = []

    def assign(self,owner,k):
        check(self.date==self.topology.day,"prior rank")
        offset,hot,tie = self.topology.shift[k]
        i = receiver(owner,offset)
        check(i!=owner and (k,i) not in self.current,"at most one owner per receiver")
        self.current[k,i] = owner
        self.issued += 1
        self.modified += int(i!=receiver(owner,self.date))
        self.picked += int(hot)
        self.ties += int(tie)
        self.schedule.append((self.date,owner,k,i))
        return i

    def details(self):
        return [len(self.schedule),self.modified,self.picked,self.ties,len(self.attempts),
                len(self.answers),sum(self.answers.values())]


class AdaptiveRoot(MatchingRoot):
    def __init__(self,local,topology):
        super().__init__(local,"matched")
        self.history = Scheduled(topology)

    def merge(self,t,proposals):
        old,edges = self.local.public,self.local.edges
        forward = [[] for _ in range(8)]
        if not t%12:
            check(not any(any(q) for q in proposals),"expired date")
            self.history.close()
            return old.copy(),forward
        bids = {}
        def put(k,v,mask,reply=0):
            check(v<old.get(k,INF) and mask.bit_count() in (1,2),"strict")
            bids[k] = min(bids.get(k,(INF,)),(v,mask.bit_count(),mask,reply))
        for i,(seeds,answers,full) in enumerate(proposals):
            check(len(seeds)<=1 and not set(answers)&set(full),"upload")
            for row in seeds:
                k,*piece = row
                check((i,*piece) not in self.cache[k],"new row")
                self.cache[k].add((i,*piece))
                if self.matched and i and (i,k) not in self.source:
                    if t%12==11:
                        self.terminal += 1
                    else:
                        j = self.history.assign(i,k)
                        self.source[i,k] = t,row
                        forward[j].append(row)
            for k,v in answers.items():
                owner = self.history.current[k,i]
                then,row = self.source[owner,k]
                check(then<t and row[-2]<=v<row[-1],"prior matching")
                self.history.received(k,i,owner)
                put(k,v,(1<<owner)|(1<<i),1)
            for k,v in full.items():
                put(k,v,1<<i)
        for k,v,mask in combine(self.cache,edges,self.local.local):
            if v<old.get(k,INF):
                put(k,v,mask)
        public = old.copy()
        for k,(v,n,mask,aid) in bids.items():
            public[k],self.owners[k] = v,mask
            self.updates += aid
        return public,forward


class Adaptive(Stable):
    def __init__(self,topology,edges,mask):
        super().__init__("matched",edges,mask)
        self.root = AdaptiveRoot(self.local,topology)
