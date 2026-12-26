"""Pay for full route incidence or reuse primary mask changes."""
from collections import Counter
from ..direct_flight.simulator import check
from ..direct_flight_monotone.match import receiver
from ..direct_flight_adapt.topology import SITES,MODES,received

WIDTH = 20*19*3
BYTES = (WIDTH+7)//8
LEGS = tuple((a,b,j) for a in range(20) for b in range(20) if a!=b for j in range(3))
INDEX = {leg:i for i,leg in enumerate(LEGS)}
FEATURES = ("requests","leg","complement","both","present","distinct","assigned","any_pair")


def expose(legs):
    return {INDEX[a,b,j] for a,b,start,end,mask,low,high in legs
            for j in range(3) if mask>>j&1}


def encode(day,slots,dense):
    check(0<=day<11 and all(0<=i<WIDTH for i in slots),"input")
    if dense:
        return bytes([day])+sum(1<<i for i in slots).to_bytes(BYTES,"little")
    return bytes([day])+len(slots).to_bytes(2,"big")+b"".join(i.to_bytes(2,"big") for i in sorted(slots))


def decode(day,data,dense):
    check(data and data[0]==day and 0<=day<11,"session day")
    if dense:
        check(len(data)==1+BYTES,"size")
        x = int.from_bytes(data[1:],"little")
        check(x<1<<WIDTH,"padding")
        slots = set()
        while x:
            lowest = x&-x
            slots.add(lowest.bit_length()-1)
            x ^= lowest
    else:
        check(len(data)>=3 and len(data)==3+2*int.from_bytes(data[1:3],"big"),"count")
        slots = {int.from_bytes(data[j:j+2],"big") for j in range(3,len(data),2)}
    check(encode(day,slots,dense)==data,"canonical")
    return slots,bytes([day])


class History:
    def __init__(self):
        self.data = [Counter() for _ in range(8)]

    def update(self,i,leg):
        a,b,j = leg
        self.data[i][leg] += 1
        self.data[i][a,b,None] += 1

    def activity(self,leg,j):
        return [0]+[self.data[i][(*leg,j)] for i in SITES]

    def score(self,edge,j,wrong):
        a,b = edge
        scores = [0]*6
        for u in range(20):
            if u in edge:
                continue
            x,y = self.activity((a,u),j),self.activity((u,b),j)
            if not any(x) or not any(y):
                continue
            for i in SITES:
                for m in range(6):
                    destination = receiver(i,m)
                    r = 1+destination%7 if wrong else destination
                    scores[m] += x[i]*y[r]+y[i]*x[r]
        return scores


def select(history,edge,j,wrong,day):
    scores = history.score(edge,j,wrong)
    m = max(range(6),key=lambda n:(scores[n],-((n-day)%6)))
    return m,scores[m]>0,scores.count(scores[m])>1


class Ranking:
    def __init__(self,history,edges,mode):
        check(mode in MODES,"mode")
        self.history = history
        self.edges = edges
        self.pooled = mode.startswith("pooled")
        self.wrong = mode.endswith("_wrong")
        self.day = -1
        self.shift = self
        self.cache = {}

    def plan(self,day):
        check(self.day+1==day<12,"calendar")
        self.day = day
        self.cache = {}

    def __getitem__(self,k):
        field = self.edges[k//3],None if self.pooled else k%3
        if field not in self.cache:
            self.cache[field] = select(self.history,*field,self.wrong,self.day)
        return self.cache[field]


class Observation:
    def __init__(self,edges):
        self.edges = edges
        self.routes = set(edges.values())
        self.primary,self.additional = History(),History()
        self.staged = []
        self.diagnostic = Counter()
        self.wire = Counter()

    def update(self,t,up):
        changes = received(t,up)
        for i in SITES:
            mass = changes[i]
            while mass:
                bit = mass&-mass
                k = bit.bit_length()-1
                self.staged.append((i,(*self.edges[k//3],k%3)))
                mass ^= bit

    def close(self,d,cells):
        for i,leg in self.staged:
            self.primary.update(i,leg)
        self.staged.clear()
        if d==11:
            return
        for i in SITES:
            slots = expose(cells[i].legs)
            self.wire["entries"] += len(slots)
            self.wire["writes"] += 2
            for dense,kind in ((False,"list"),(True,"bitmap")):
                packet = encode(d,slots,dense)
                decoded,ack = decode(d,packet,dense)
                check(decoded==slots and ack==bytes([d]),"round-trip")
                self.wire[kind] += len(packet)+len(ack)
            for q in decoded:
                self.additional.update(i,LEGS[q])

    def inspect(self,d,i,k,row):
        _,side,u,*_ = row
        a,b = self.edges[k//3]
        leg,complement = (a,u),(u,b)
        if side:
            leg,complement = complement,leg
        physical = receiver(i,d)
        for key,history in (("primary",self.primary),("all",self.additional)):
            present1 = key=="all" or leg in self.routes
            present2 = key=="all" or complement in self.routes
            for j,mode in ((k%3,"exact"),(None,"pooled")):
                x,y = history.activity(leg,j),history.activity(complement,j)
                active = any(x) and any(y)
                distinct = any(x[s] and y[r] for s in SITES for r in SITES if s!=r)
                assigned = bool(x[i] and y[physical])
                m,hot,tie = select(history,(a,b),j,False,d)
                check(not distinct or hot,"any distinct pair scores")
                if key=="primary":
                    check(not hot and m==d%6,"fixed inactive result")
                items = [1,present1,present2,present1 and present2,active,distinct,assigned,hot]
                for col,val in zip(FEATURES,items,strict=True):
                    self.diagnostic[key,mode,col] += int(val)

    def report(self):
        return {key+"_"+mode:[self.diagnostic[key,mode,c] for c in FEATURES]
                for key in ("primary","all") for mode in ("exact","pooled")}
