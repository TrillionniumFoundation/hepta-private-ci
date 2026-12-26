"""Dynamic coordinator with exact integer tables and staged viewer publication."""
from collections import Counter
from contextlib import closing,contextmanager
import json
from time import perf_counter,process_time

from stream_owner import require
from ..student_teacher_dynamic import control,transport
from ..student_teacher_integer.table import Table
from .channel import Feed

q,d,m = control.q,control.d,control.m


class Clock:
    def __init__(self):
        self.wall,self.cpu = Counter(),Counter()

    @contextmanager
    def phase(self,label):
        wall,cpu = perf_counter(),process_time()
        try:
            yield
        finally:
            self.wall[label] += perf_counter()-wall
            self.cpu[label] += process_time()-cpu

    def report(self):
        def milliseconds(counter):
            return {k:round(1000*v,4) for k,v in counter.items()}
        return dict(wall_ms=milliseconds(self.wall),coordinator_cpu_ms=milliseconds(self.cpu))


class Fast(control.Hub):
    def __init__(self,stack,traffic,path):
        super().__init__(None)
        self.bank = Table()
        self.feed = Feed(stack,traffic,path)
        self.tally,self.stack = traffic,stack

    def change(self,op,i,path,clock):
        self.ready = False
        self.epoch += 1
        with clock.phase("viewer_control"):
            self.feed.pause(op)
            require(self.feed.epoch==self.epoch,"coordinator version")
        if op=="join":
            require(i not in self.links,"fresh slot")
            with clock.phase("device_training"):
                link = self.stack.enter_context(closing(transport.Pipe(self.tally,"device",path,i)))
                status,packets = link.exchange("enrolment",["enroll",True,True,True,True,True])
                require(status=="enrolled","device records")
                path.unlink()
            with clock.phase("table_update"):
                self.bank.add(i,[control.packet(i,p) for p in packets])
                self.links[i] = link
        else:
            require(op=="withdraw","known operation")
            with clock.phase("device_close"):
                link = self.links.pop(i)
                require(link.exchange("control",["revoke"])==["closed"],"device withdrawal")
                require(link.exchange("checks",["audit"])==["denied"],"withdrawn device")
                link.close()
            with clock.phase("table_update"):
                self.bank.remove(i)
                self.records.pop(i)
        require(self.bank.by_owner.keys()==self.links.keys(),"slot inventory")

    def prepare(self):
        pending = {}
        for i in sorted(self.links):
            raw = self.bank.ask(i)
            projected = q.index(raw,self.common)
            entry = self.records.get(i)
            if entry is None:
                pending[i] = ["open",self.epoch,projected],projected,raw,None
            elif entry.request!=projected:
                header = [i,entry.version,entry.epoch,self.epoch]
                data = json.loads(d.message(header,entry.request,projected))
                pending[i] = ["edit",data],projected,raw,header
            else:
                self.records[i] = control.Record(entry.version,entry.epoch,projected,raw,entry.reply)
                self.cost["reuse"] += 1
        self.cost["peak_pending"] = max(len(pending),self.cost["peak_pending"])
        return pending

    def refresh(self,op,clock):
        with clock.phase("coordinator_queries"):
            pending = self.prepare()
            blocked = next((i for i,v in pending.items() if v[-1] is not None and op not in self.waited),None)
        if blocked is not None:
            with clock.phase("offline_control"):
                require(self.links[blocked].exchange("control",["availability",False])==
                        ["availability",False],"simulate offline")
        with clock.phase("device_calibration"):
            for i,(msg,*_) in pending.items():
                self.links[i].send("offline" if i==blocked else "calibration",msg)
            replies = {i:self.links[i].receive() for i in pending}
        if blocked is not None:
            with clock.phase("offline_control"):
                require(replies[blocked]==["offline"],"missed calibration")
                self.feed.suspended()
                link = self.links[blocked]
                require(link.exchange("control",["availability",True])==["availability",True],"restored")
            with clock.phase("device_calibration"):
                replies[blocked] = link.exchange("calibration",pending[blocked][0])
                self.waited.add(op)
        with clock.phase("coordinator_apply"):
            for i,value in replies.items():
                self.apply(i,value,*pending[i][1:])
            require(self.records.keys()==self.links.keys(),"complete responses")
            self.ready = True
        return len(pending),blocked is not None

    def publish(self,clock):
        require(self.ready,"missing updates")
        with clock.phase("coordinator_model"):
            policies = self.bank.models()
            fit = m.combine({i:row.reply for i,row in self.records.items()})
            model = [{str(k):v for k,v in policies.items()},fit]
        fault = {8:"undelivered",11:"restart",16:"lost_receipt"}.get(self.epoch)
        if fault=="restart":
            with clock.phase("viewer_restart"):
                self.feed.restart()
        with clock.phase("publication"):
            observation = self.feed.offer(model,drop=fault=="undelivered",lose_receipt=fault=="lost_receipt")
            self.ready = False
        return (policies,fit),model,observation,fault

    def predict(self):
        state,epoch,reply = self.feed.client.exchange("predictions",["predict",self.epoch])
        require(state=="scored" and epoch==self.epoch,"consumer response")
        return reply
