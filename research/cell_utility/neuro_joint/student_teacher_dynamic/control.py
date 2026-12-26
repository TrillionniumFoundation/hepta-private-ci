"""A trusted coordinator using only device messages for fitting."""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
import json

from prefix import encoded,root
from stream_owner import require
from .rolling import d

q,m,l = d.q,d.m,d.m.l


def packet(slot,raw):
    source,name,states = raw
    require(type(source) is int and source==slot and name in l.SOURCES,"packet origin")
    records = []
    for key,pairs in states:
        values = [F(0)]*l.WIDTH
        for j,value in pairs:
            require(m.s.number(j,l.WIDTH) and type(value) is str,"moment")
            values[j] = F(value)
        records.append((key,tuple(values)))
    item = l.Update(source,name,tuple(records))
    require(item.wire()==encoded(raw),"complete packet")
    return item


def request(bank,slot):
    others = {k:v for k,v in bank.active.items() if k[0]!=slot}
    fold = l.Ledger(others)
    for part in others.values():
        require(fold.receive(part),"fold packet")
    programs = l.model(fold.tables())
    return m.projection((p for k,p in bank.active.items() if k[0]==slot),programs)


def wire(data):
    return len(encoded(data))+1


@dataclass(frozen=True)
class Record:
    version:str
    epoch:int
    request:tuple
    raw:tuple
    reply:dict


class Hub:
    def __init__(self,consumer):
        self.consumer = consumer
        self.bank = l.Ledger(())
        self.links = {}
        self.records = {}
        self.epoch = 0
        self.ready = False
        self.common = q.universal()[0]
        self.waited = set()
        self.traffic = Counter()
        self.cost = Counter()
        self.storage = 0

    def pause(self):
        self.ready = False
        self.epoch += 1
        require(self.consumer.exchange("control",["pause",self.epoch])==["paused",self.epoch],"invalidation")
        require(self.consumer.exchange("check",["predict",self.epoch-1])==["denied"],"stale consumer")

    def enroll(self,i,link):
        self.ready = False
        require(i not in self.links,"active participant")
        status,updates = link.exchange("enrolment",["enroll",True,True,True,True,True])
        require(status=="enrolled" and updates,"authorized records")
        for raw in updates:
            update = packet(i,raw)
            self.bank.allowed.add((i,update.source))
            require(self.bank.receive(update),"fresh source contribution")
        self.links[i] = link

    def withdraw(self,i):
        self.ready = False
        link = self.links.pop(i)
        require(link.exchange("control",["revoke"])==["closed"],"device withdrawal")
        require(link.exchange("check",["audit"])==["denied"],"withdrawn participant")
        link.close()
        victims = [k for k in self.bank.active if k[0]==i]
        self.bank.withdraw(victims)
        self.records.pop(i)
        require(not any(k[0]==i for k in self.bank.active),"removed contributions")

    def refresh(self,op):
        pending = {}
        blocked = None
        for i,link in sorted(self.links.items()):
            raw = request(self.bank,i)
            projected = q.index(raw,self.common)
            record = self.records.get(i)
            if record is None:
                pending[i] = ["open",self.epoch,projected],projected,raw,None
            elif record.request!=projected:
                header = [i,record.version,record.epoch,self.epoch]
                patch = json.loads(d.message(header,record.request,projected))
                pending[i] = ["edit",patch],projected,raw,header
                if op not in self.waited and blocked is None:
                    blocked = i
            else:
                self.records[i] = Record(record.version,record.epoch,projected,raw,record.reply)
                self.cost["reuse"] += 1
        if blocked is not None:
            require(self.links[blocked].exchange("control",["availability",False])==
                    ["availability",False],"simulate device offline")
        for i,(msg,*_) in pending.items():
            self.links[i].send("retry" if i==blocked else "calibration",msg)
        missing = set(pending)
        peak = len(pending)
        for i,(msg,projected,raw,header) in pending.items():
            value = self.links[i].receive()
            if i==blocked:
                require(value==["offline"],"wait for reactivation")
                continue
            self.apply(i,value,projected,raw,header)
            missing.remove(i)
        if blocked is not None:
            require(missing=={blocked} and self.consumer.exchange(
                    "check",["predict",self.epoch])==["denied"],"incomplete publication")
            link = self.links[blocked]
            require(link.exchange("control",["availability",True])==["availability",True],"reactivate")
            msg,projected,raw,header = pending[blocked]
            self.apply(blocked,link.exchange("calibration",msg),projected,raw,header)
            missing.remove(blocked)
            self.waited.add(op)
        require(not missing and self.records.keys()==self.links.keys(),"complete active set")
        self.ready = True
        self.cost["peak_pending"] = max(peak,self.cost["peak_pending"])
        return len(pending),blocked is not None

    def apply(self,i,value,projected,raw,header):
        if header is None:
            status,version,epoch,entries = value
            require(status=="opened" and epoch==self.epoch and type(version) is str and len(version)==32,
                    "opened device")
            reply = d.apply({},encoded([[],entries]),[])
            self.cost["opened"] += 1
        else:
            status,data = value
            require(status=="updated","updated device")
            version = self.records[i].version
            reply = d.apply(self.records[i].reply,encoded(data),header)
            self.cost["edited"] += 1
        self.records[i] = Record(version,self.epoch,projected,raw,reply)

    def audit(self):
        for link in self.links.values():
            link.send("check",["audit"])
        memory = 0
        for i,link in self.links.items():
            state,details,cost = link.receive()
            require(state=="verified" and details["digest"]==root(d.pack(self.records[i].reply)),"local audit")
            self.cost.update(cost)
            self.cost["checks"] += 1
            self.cost["checkpoint_checks"] += details["checkpoints"]
            memory += details["bytes"]
        self.storage = max(self.storage,memory)

    def publish(self):
        require(self.ready,"incomplete version")
        policies = l.model(self.bank.tables())
        fit = m.combine({i:v.reply for i,v in self.records.items()})
        wire_model = {str(k):v for k,v in policies.items()}
        value = self.consumer.exchange("publication",["publish",self.epoch,wire_model,fit])
        require(value==["active",self.epoch,root([wire_model,fit])],"publication receipt")
        self.ready = False
        return policies,fit

    def compare_traffic(self,previous):
        """Count hypothetical complete replacements with the same framing and version headers."""
        for i,current in self.records.items():
            old = previous.get(i)
            if old is None:
                total = wire(["open",self.epoch,current.request])+wire(
                    ["opened",current.version,self.epoch,d.correction({},current.reply)])
                for name in ("all","literal","public","incremental"):
                    self.traffic[name] += total
                continue
            header = [i,old.version,old.epoch,self.epoch]
            complete = wire(["edit",[header,current.request]])+wire(
                ["updated",[header,d.correction({},current.reply)]])
            self.traffic["all"] += complete
            if old.raw!=current.raw:
                self.traffic["literal"] += complete
            if old.request!=current.request:
                self.traffic["public"] += complete
                payload = json.loads(d.message(header,old.request,current.request))
                self.traffic["incremental"] += wire(["edit",payload])+wire(
                    ["updated",[header,d.correction(old.reply,current.reply)]])
