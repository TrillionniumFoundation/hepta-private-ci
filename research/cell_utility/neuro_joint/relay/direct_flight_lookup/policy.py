from collections import Counter
from ..direct_flight.simulator import check
from ..direct_flight.run import tick,elapsed
from ..direct_flight_mesh.model import INF
from ..direct_flight_deadline.retire import Broker,KEYS
from ..direct_flight_finalize.end import Final
from .address import Window,lookup,bound,size,length

MODES = ("broadcast","buyer","ask","safe0","safe8","safe32","stale","late","missing","wrong")


class Router(Broker):
    def __init__(self,local,key,agent):
        super().__init__(local,key)
        self.agent = agent

    def merge(self,t,offers):
        public,forward = super().merge(t,offers)
        current = {k:v for k,v in public.items() if k in self.next_window}
        if current:
            self.agent.dispatch(t,current,self.owners,offers)
        return public,forward


class Lookup(Final):
    def __init__(self,edges,key,rule):
        check(rule in MODES,"known policy")
        super().__init__(edges,key,"wrong" if rule=="wrong" else "broadcast")
        self.lookup_mode = rule
        self.root = Router(self.local,key,self)
        self.bill = Counter()
        self.window = Window()
        self.clock = Counter()

    def plan(self,t,consumed,future,scheduler):
        self.targets = {}
        self.resolver = scheduler
        self.observe(t,consumed,future)

    def time(self,k,start):
        w,c = elapsed(start)
        self.clock[k+"_wall"] += w
        self.clock[k+"_cpu"] += c

    def dispatch(self,t,prices,owners,offers):
        start = tick()
        counts,need = [],[]
        for i in range(1,8):
            _,reply,full = offers[i]
            known = reply|full
            missing = [k for k,v in prices.items() if known.get(k,INF)>v]
            counts.append(len(missing))
            need.append(sum((owners[k]>>i)&1 for k in missing))
        n = len(prices)
        before,upper,margin = bound(counts,need,n)
        self.time("bound",start)
        self.bill["eligible"] += 1
        self.bill["quotes"] += n
        self.bill["full"] += before
        self.bill["upper"] += upper
        self.bill["minimum"] += margin
        if self.lookup_mode=="broadcast":
            return
        if self.lookup_mode.startswith("safe") and margin<=3*int(self.lookup_mode[4:]):
            return
        start = tick()
        agenda = sorted(self.root.next_window)
        if self.lookup_mode=="buyer":
            self.targets = self.resolver(None,agenda,prices)
        else:
            packet = self.window.start(t,agenda,prices)
            reply = self.resolver(packet,agenda,prices)
            self.targets,ack = self.window.finish(t,reply,self.lookup_mode=="late")
            self.bill["request"] += len(packet)
            self.bill["response"] += len(reply or b"")
            self.bill["ack"] += len(ack)
            self.bill["writes"] += 1+int(reply is not None)+int(bool(ack))
            self.bill["queries"] += 1
            self.bill["queried"] += n
            check(self.lookup_mode=="missing" or len(packet)+len(reply)+len(ack)==size(n),"price")
            check(bool(self.targets)==(ack==bytes([t])),"accepted")
            if not self.targets:
                check(self.lookup_mode in ("missing","stale","late"),"registered failure")
                self.bill["fallback"] += 1
        self.time("lookup",start)
        if self.targets:
            check(set(self.targets)==set(prices),"complete reply")
            accepted = 0
            for i in range(1,8):
                _,reply,full = offers[i]
                known = reply|full
                slots = [k for k,v in prices.items()
                         if known.get(k,INF)>v and (owners[k]>>i&1 or self.targets[k]==i)]
                accepted += length(len(slots))
            check(accepted<=upper,"upper bound")
            self.bill["saved"] += before-accepted

    def record(self,events):
        base = self.extract(events)
        check(base[1]==sum(self.price_bytes)+self.control,"base cost")
        more = self.bill["request"]+self.bill["response"]+self.bill["ack"]
        row = base.copy()
        row[1] += more
        row[2] += self.bill["writes"]
        check(self.bill["full"]-self.price_bytes[3]==self.bill["saved"],"actual corrections")
        return dict(record=row,base=base,info=dict(self.bill),
                    target_only=self.info["target_only"],missed=self.info["missed"])


def resolver(rule,t,sinks):
    def answer(packet,agenda,prices):
        if packet is None:
            check(rule=="buyer","preloaded only")
            return {k:sinks[k] for k in prices}
        if rule=="missing":
            return None
        raw = lookup(t,agenda,packet,sinks,rule=="wrong")
        if rule=="stale":
            raw = bytes([t-1])+raw[1:]
        return raw
    return answer
