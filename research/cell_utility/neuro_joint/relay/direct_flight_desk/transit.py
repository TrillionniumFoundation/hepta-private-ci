"""Overlay routing on the one exact public exercise trace, counting all controls."""
from ..direct_flight.simulator import check
from ..direct_flight.run import elapsed,tick
from ..direct_flight_mesh.model import INF
from ..direct_flight_meter.codec import SUPPORT
from ..direct_flight_windowcode.codec import frame,decode,pack
from ..direct_flight_withdraw.protocol import transaction
from ..direct_flight_deadline.retire import Broker
from ..direct_flight_finalize.end import Final
from .wire import Confirmation,recover,schedule,resolve

KINDS = ("next","now","late","stale","missing","wrong")
FIELDS = ("events","bytes","writes","invitations","wasted","saved_corrections",
          "response_bytes","ack_bytes","map_writes","accepted","terminal","consecutive")


def directory(table):
    # Called at the trusted peer with only its locally reconstructed final prices.
    return lambda t,learned,kind:schedule(t,learned,table,kind)


def deliveries(t,edges,due,offers,forward,down,final):
    """Create canonical broadcast copies. They are sent to the selected desk."""
    result = {}
    for i in range(1,8):
        _,reply,full = offers[i]
        own = full|reply
        missing = {k:v for k,v in final.items() if v<own.get(k,INF)}
        if t%12:
            body = frame(t,edges,False,forward[i],{},missing,down[i],due)
            new,aid,correction,delta = decode(t,edges,False,body,due)
            check((new,aid,delta)==(tuple(sorted(forward[i])),{},down[i]),"unchanged context")
        else:
            check(not final and not forward[i],"terminal")
            body = SUPPORT.encode(t,down[i])
            correction = {}
        learned = recover(full,reply,correction)
        check(learned==final,"active keys from full recipient")
        result[i] = own,missing,learned,body
    return result


class Channel:
    def __init__(self,i,kind):
        self.i,self.kind = i,kind
        self.status = Confirmation(kind!="now")
        self.trailing = b""
        self.consecutive = self.saved = self.sent = self.writes = self.confirm = 0
        self.received = {}
        self.time = [0,0]

    def send_first(self,t,body):
        # A status follows a complete self-delimiting frame on a reliable stream.
        raw = body+self.trailing
        self.confirm += len(raw)-len(body)
        due = self.status.due
        if due is not None:
            check(due==t and len(raw)==len(body)+1,"next regular downlink")
            self.status.accept(t,raw[-1:])
            self.trailing = b""
        else:
            check(raw==body,"unplanned receipt")
        return due is not None

    def step(self,t,edges,due,final,owners,delivery,forward,down,endpoint):
        _,_,learned,body = delivery[self.i]
        after = self.send_first(t,body)
        if not learned:
            check(not final,"no response expected")
            return
        self.consecutive += int(after)
        start = tick()
        self.status.open(t)
        packet = endpoint(t,learned,self.kind)
        targets,ack = resolve(t,final,packet,self.kind=="late")
        w,c = elapsed(start)
        self.time[0] += w
        self.time[1] += c
        self.sent += len(packet or b"")
        self.writes += int(packet is not None)
        if self.kind=="now":
            self.status.accept(t,ack)
            self.writes += 1
            self.confirm += len(ack)
        else:
            self.trailing = ack
        day = (t-1)//12
        for k in final:
            self.received[day,k] = 1 | (1<<self.i)
        for j,(own,missing,_,broadcast) in delivery.items():
            if j==self.i:
                continue
            subset = {k:v for k,v in missing.items()
                      if not targets or targets[k]==j or owners[k]>>j&1}
            raw = frame(t,edges,False,forward[j],{},subset,down[j],due)
            pieces,aid,prices,mask = decode(t,edges,False,raw,due)
            check((pieces,aid,prices,mask)==(tuple(sorted(forward[j])),{},subset,down[j]),"actual message")
            diff = len(broadcast)-len(raw)
            check(diff==len(pack(missing,due))-len(pack(prices,due)),"unchanged nonprices")
            self.saved += diff
            known = own|prices
            for k,v in final.items():
                if known.get(k)==v:
                    self.received[day,k] |= 1<<j
        for k in final:
            informed = self.received[day,k]
            check(owners[k]&~informed==0,"every winning seller")
            check(informed>>targets[k]&1 if targets else informed==255,"chosen address")

    def close(self,full,sales,events):
        self.status.end()
        check(not self.trailing and self.confirm==self.status.delivered,"receipts charged")
        result = full.copy()
        result[1] += self.sent+self.confirm-self.saved
        result[2] += self.writes
        for e,k,amount,writes in sales:
            if not self.received[e//384,k]>>(e%8)&1:
                check(self.kind=="wrong","missing buyer")
                result[0] &= ~(1<<events.index(e))
                result[1] -= amount
                result[2] -= writes
        return result+[self.saved,self.sent,self.confirm,self.writes,self.status.confirmed,
                       self.status.terminal,self.consecutive]


class Sender(Broker):
    def __init__(self,local,key,parent):
        super().__init__(local,key)
        self.parent = parent

    def merge(self,t,offers):
        public,forward = super().merge(t,offers)
        due,edges = self.next_window,self.local.edges
        final = {k:v for k,v in public.items() if k in due}
        d = deliveries(t,edges,due,offers,forward,self.parent.down,final)
        for link in self.parent.links.values():
            link.step(t,edges,due,final,self.owners,d,forward,self.parent.down,self.parent.remote)
        return public,forward


class Simulation(Final):
    def __init__(self,edges,key,reverse):
        super().__init__(edges,key,"broadcast")
        self.root = Sender(self.local,key,self)
        cases = [(i,r) for i in range(1,8) for r in KINDS]
        self.links = {k:Channel(*k) for k in (cases[::-1] if reverse else cases)}
        self.receipts = []

    def step(self,t,orders,books,root,up,down,reverse):
        prior = len(self.root.sales)
        before = {} if t%12==1 else self.local.public.copy()
        self.down = down
        super().step(t,orders,books,root,up,down,reverse)
        by_event = {e:(k,direct) for e,k,direct,local,paid in orders}
        for e,mask in self.root.sales[prior:]:
            k,direct = by_event[e]
            self.receipts.append((e,k,*transaction(e,k,direct,before[k],mask)))

    def collect(self,events,source,old,lookup,clocks):
        full = source["broadcast"]["record"]
        unicast = source["buyer"]["record"]
        check(self.extract(events)==source["broadcast"]["old"],"identical full control")
        check(len(self.receipts)==full[0].bit_count() and
              sum(r[2] for r in self.receipts)==self.control,"same sales")
        info = lookup["ask"]["info"]
        count = info.get("queries",0)
        external = unicast.copy()
        external[1] += sum(info.get(k,0) for k in ("request","response","ack"))
        external[2] += info.get("writes",0)
        out = {}
        for kind in KINDS:
            items = []
            for i in range(1,8):
                link = self.links[i,kind]
                row = link.close(full,self.receipts,events)
                check(link.confirm==count and len(row)==len(FIELDS),"required statuses")
                check(link.sent==(0 if kind=="missing" else info.get("response",0)),"same reply")
                if kind in ("next","now"):
                    check(row[0]==full[0] and row[1]-row[6]-row[7]>=unicast[1],"receivable prices")
                if kind in ("late","stale","missing"):
                    check(row[0]==full[0] and not row[5] and not row[9],"fallback")
                if kind=="wrong":
                    wrong = old["wrong"]["record"][0]
                    rescued = sum(1<<events.index(e) for e,k,v,w in self.receipts if e%8==i)
                    check(row[0]==wrong|rescued,"only scheduler rescues a misaddress")
                items.append(row)
            out[kind] = items
            clocks.setdefault(kind,[]).append(
                [sum(self.links[i,kind].time[j] for i in range(1,8)) for j in range(2)])
        return dict(full=full,unicast=unicast,external=external,methods=out)
