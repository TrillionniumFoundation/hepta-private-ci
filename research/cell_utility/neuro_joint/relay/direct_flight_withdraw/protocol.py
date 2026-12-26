"""Repeated logical counterfactuals. A single tape is shared, states and messages are not."""
from types import SimpleNamespace
from ..direct_flight.simulator import check,digest
from ..direct_flight_evidence.evidence import WORD,BIT
from ..direct_flight_meter.codec import SUPPORT,narrow
from ..direct_flight_hintcode.codec import frame,decode
from ..direct_flight_hint.history import price
from ..direct_flight_links.graph import History,ring
from ..direct_flight_mesh.model import Root,METHODS,INF
from ..direct_flight_phase.command import issue

SILENT,DECLARED = "silent","declared"
FIELDS = ("awards","lost","saved","gained","other_lost","redirected","hit","two","inquiries",
          "wasted","changed","partial_up","partial_down","complete_up","complete_down",
          "control","writes","setup","gross","net","net8","net32")


def status(stopped):
    check(stopped in range(8),"withdrawn")
    consumed = 0
    excluded = set()
    for i in range(1,8):
        packet = bytes([int(stopped==i)])
        if packet[0]:
            excluded.add(i)
        ack = bytes([packet[0]])
        check(ack==packet,"session status")
        consumed += len(packet)+len(ack)
    return excluded,consumed


class Reroute(History):
    def __init__(self,key,excluded):
        super().__init__(key)
        check(self.rule in ("learn","rolling") and self.k==2,"two peers")
        self.excluded = excluded

    def recipients(self,owner,slot):
        default = [i for i in ring(owner,self.date) if i not in self.excluded]
        order = (sorted(default,key=lambda i:-self.score(owner,i))
                 if self.rule=="learn" else default)
        chosen = order[:2]
        check(len(chosen)==2,"sufficient destinations")
        self.changed += len(set(chosen)-set(default[:2]))
        self.issued += 1
        for i in chosen:
            check((slot,i) not in self.current,"one assignment")
            self.current[slot,i] = owner
        return chosen


def transaction(e,k,direct,price,mask):
    t,b = 1+e//32,e%8
    check(mask.bit_count() in (1,2) and not mask>>b&1,"external")
    ack,success = WORD.pack(e),BIT.pack(e,1)
    frames = []
    if b:
        frames.extend([issue(b,t,"request",e,k,direct),issue(b,t,"decision",e,mask),ack,success,ack])
    for i in range(1,8):
        if mask>>i&1:
            frames.extend([issue(i,t,"invite",e,k,price),success,ack,issue(i,t,"result",e,1),ack])
    return sum(map(len,frames)),len(frames)


def measure(t,edges,up,parts,reply,full,mask):
    if not (parts or reply or full):
        return 0,0
    raw,count = frame(t,edges,True,up,parts,reply,full,mask)
    whole = len(narrow(full))
    check(len(raw)==len(SUPPORT.encode(t,mask))+count+whole,"exact prices")
    check(decode(t,edges,True,up,raw)==(tuple(sorted(parts)),reply,full,mask),"reconstruction")
    return count,whole


def delta(old,new,stopped):
    prior,actual = dict(old),dict(new)
    held = {e for e,m in old if m>>stopped&1}
    gone = set(prior)-set(actual)
    changed = {e for e in set(prior)&set(actual) if prior[e]!=actual[e]}
    check(not any(m>>stopped&1 for m in actual.values()),"no sale by removed party")
    return [len(held),len(gone),len(held&set(actual)),len(set(actual)-set(prior)),
            len(gone-held),len(changed)]


class Counterfactual:
    def __init__(self,key,edges,stopped=None,mode=SILENT):
        check(key in METHODS and mode in (SILENT,DECLARED),"registered")
        self.local = SimpleNamespace(gate=key=="gate",edges=edges)
        self.root = Root(self.local,key)
        self.stopped = stopped
        self.setup = 0
        if mode==DECLARED and not self.local.gate:
            excluded,self.setup = status(stopped)
            self.root.history = Reroute(key,excluded)
        self.control = self.writes = self.wasted = 0
        self.price_bytes = [0,0,0,0]
        self.prices,self.owners = [],[]
        self.sent = self.answers = 0

    def offer(self,i,book):
        if i==self.stopped:
            return (),{},{}
        old = self.local.public
        full = {k:v for k,v in book.full.items() if v<old.get(k,INF)}
        if self.local.gate:
            return (),{},full
        chosen = ()
        for row in book.parts:
            k = row[0]
            if (row not in self.known[i] and
                    row[-1]<=min(old.get(k,INF),book.own.get(k,INF))):
                chosen = (row,)
                self.known[i].add(row)
                break
        aid = {}
        for k,row in self.seen[i].items():
            v = price(row,self.local.edges,book.index)
            if v<min(old.get(k,INF),full.get(k,INF)):
                aid[k] = v
                full.pop(k,None)
        return chosen,aid,full

    def step(self,t,orders,books,root_cell,up,down,reverse):
        cells = range(7,-1,-1) if reverse else range(8)
        if t%12==1:
            self.known = [set() for _ in range(8)]
            self.seen = [{} for _ in range(8)]
            self.local.public = {}
        self.local.local = None if self.stopped==0 else root_cell
        self.root.open(t)
        old = self.local.public
        for e,k,direct,local,paid in sorted(orders):
            if old.get(k,INF)<direct<=local:
                mask = self.root.award((e,k,direct))
                check(paid,"outside historic positives")
                amount,writes = transaction(e,k,direct,old[k],mask)
                self.control += amount
                self.writes += writes
                self.root.sales.append([e,mask])
        proposals = [((),{},{}) for _ in cells]
        if t%12:
            for i in cells:
                proposals[i] = self.offer(i,books[i])
                if i:
                    amounts = measure(t,self.local.edges,True,*proposals[i],up[i])
                    self.sent += len(proposals[i][0])
                    self.answers += len(proposals[i][1])
                    self.price_bytes[0] += amounts[0]
                    self.price_bytes[2] += amounts[1]
        public,forward = self.root.merge(t,proposals)
        for i in cells:
            if not i:
                continue
            _,aid,full = proposals[i]
            known = old | full | aid
            missing = {k:v for k,v in public.items() if v<known.get(k,INF)}
            check(known | missing == public,"strict correction")
            amounts = measure(t,self.local.edges,False,forward[i],{},missing,down[i])
            self.price_bytes[1] += amounts[0]
            self.price_bytes[3] += amounts[1]
            self.wasted += len(forward[i]) if i==self.stopped else 0
            for row in forward[i]:
                check(row[0] not in self.seen[i],"once")
                self.seen[i][row[0]] = row
        self.local.public = public
        if self.stopped is None:
            self.prices.append(public.copy())
            self.owners.append(self.root.owners.copy())

    def totals(self):
        graph = self.root.history.summary()
        sales = self.root.sales
        partial_up,partial_down,up,down = self.price_bytes
        wire = sum(self.price_bytes)+self.control
        value = 1000*len(sales)-wire
        return [len(sales),sum(m.bit_count()==2 for e,m in sales),self.sent,self.answers,
                up,down,self.control,self.writes,partial_up,partial_down,wire,value,
                value-8*self.writes,value-32*self.writes,self.root.terminal,self.root.updates]+graph

    def baseline(self,reference):
        check(self.stopped is None and self.root.sales==reference["sales"],"sales")
        check(self.totals()==reference["counts"],"prices counts traffic controls")
        check(digest(self.prices)==reference["prices"] and digest(self.owners)==reference["owners"],
              "public and ownership")

    def record(self,reference):
        p = self.totals()
        result = delta(reference["sales"],self.root.sales,self.stopped)
        check(len(reference["sales"])-result[1]+result[3]==p[0],"coverage")
        result += [p[0],p[1],p[17],self.wasted,p[21],*self.price_bytes,self.control,self.writes,self.setup,p[11]]
        result += [p[j]-self.setup*(fee+1) for j,fee in enumerate((0,8,32),11)]
        check(len(result)==len(FIELDS),"withdrawal schema")
        return result
