"""Local Python worker and read-only consumer. The pipes carry canonical bounded JSON."""
from collections import Counter
import json
from pathlib import Path
import sys

from prefix import encoded,root
from stream_owner import require
from .rolling import Rolling,d

q,m,s = d.q,d.m,d.m.s
LIMIT = 1024*1024


def unpack(trial):
    for seq,(kind,view,calls,feedback,slot) in enumerate(trial):
        observation = None if view is None else s.View(view[0],tuple(view[1]),tuple(view[2]),view[3])
        answer = None if feedback is None else s.Outcome(tuple(feedback[0]),feedback[1])
        yield s.Frame(seq,kind,observation,tuple(calls),answer,slot)


def requests(raw,states,classes):
    req = tuple((key,tuple(codes)) for key,codes in raw)
    require(tuple(k for k,_ in req)==states and all(
            len(codes)==4 and all(s.number(i,10) for i in codes) for _,codes in req),"device scope")
    require(q.index(req,classes)==req,"canonical request")
    return req


class Device:
    def __init__(self,path,slot):
        self.path,self.device = path,m.Device(slot)
        self.ticket = self.cache = None
        self.online = True
        self.cost = Counter()
        self.states = ()

    def handle(self,op,*args):
        if op=="enroll":
            require(len(args)==5 and all(x is True for x in args),"independent simulated grants")
            self.ticket = self.device.grant(positions=True,retain=True,aggregate=True,calibrate=True)
            trials = json.loads(self.path.read_bytes())
            for teacher,task,trial,success,trace in trials:
                used = self.device.record(self.ticket,teacher,task,trial,lambda:unpack(trace),
                                          lambda:success,approved=True)
                self.cost["accepted" if used else "failed"] += 1
                self.cost["turns"] += used
            packets = self.device.seal(self.ticket)
            self.states = tuple(sorted({k for p in packets for k,_ in p.states if "." in k}))
            return ["enrolled",[json.loads(p.wire()) for p in packets]]
        self.device.valid(self.ticket,"sealed")
        if op=="revoke":
            self.device.revoke(self.ticket)
            if self.cache is not None:
                self.cache.close()
                require(not self.cache.reply and not self.cache.index and not self.cache.checkpoints,"cache")
            self.ticket = self.cache = None
            self.cost.clear()
            self.states = ()
            require(not self.device.local and not self.device.seen,"withdrawal")
            return ["closed"]
        if op=="availability":
            require(len(args)==1 and type(args[0]) is bool,"availability")
            self.online = args[0]
            return ["availability",self.online]
        if not self.online:
            return ["offline"]
        if op=="open":
            epoch,raw = args
            require(self.cache is None,"already initialized")
            common,_ = q.universal()
            req = requests(raw,self.states,common)
            self.cache = Rolling(self.device,self.ticket,req,epoch,common,approved=True)
            return ["opened",self.cache.version,epoch,d.correction({},self.cache.reply)]
        require(self.cache is not None,"model absent")
        if op=="edit":
            raw, = args
            header,_ = raw
            epoch = header[-1]
            response,counts = self.cache.run(encoded(raw),epoch)
            self.cost.update(counts)
            return ["updated",json.loads(response)]
        if op=="audit":
            result = self.cache.audit()
            totals = dict(self.cost)
            self.cost.clear()
            return ["verified",result,totals]
        raise ValueError("unknown command")


def predict(episodes,models,fit):
    """Frame-only local actor. Compute each choice before feedback from that assistant."""
    records,counts,reasons = [],Counter(),Counter()
    for trial in episodes:
        actor = s.Actor(models,{m.c.MAIN:fit})
        observed = []
        for frame in trial:
            if frame.kind=="assistant":
                hint = actor.forecast()
                observed.append((hint.indices,hint.reason))
                reasons[hint.reason] += 1
                target = frame.observed.target(len(actor.view.roster),tuple(s.ACTIONS_R[i] for i in frame.calls))
                selected = frozenset(hint.indices)
                counts["turns"] += 1
                counts["proposed"] += len(selected)
                counts["hit"] += int(bool(target) and selected==target)
                counts["missing"] += len(target-selected)
                counts["extra"] += len(selected-target)
                actor.answer(frame.calls,frame.observed)
            else:
                actor.observe(frame.kind,frame.view)
        records.append(observed)
    return dict(digest=root(records),totals=counts,reasons=reasons,episodes=len(records))


class Consumer:
    def __init__(self,path):
        self.path,self.epoch = path,0
        self.episodes = self.active = None
        self.closed = False

    def handle(self,op,*args):
        require(not self.closed,"closed")
        if op=="approve":
            require(len(args)==1 and args[0] is True and self.episodes is None,"read-only approval")
            self.episodes = tuple(tuple(unpack(t)) for t in json.loads(self.path.read_bytes()))
            return ["approved"]
        require(self.episodes is not None,"approval absent")
        if op=="revoke":
            self.closed = True
            self.episodes = self.active = None
            return ["closed"]
        require(args and type(args[0]) is int,"epoch")
        epoch = args[0]
        if op=="pause":
            require(epoch==self.epoch+1,"next epoch")
            self.epoch,self.active = epoch,None
            return ["paused",epoch]
        require(epoch==self.epoch and epoch>0,"current epoch")
        if op=="publish":
            require(self.active is None and len(args)==3,"one immutable publication")
            _,policies,fit = args
            require(set(policies)==set(map(str,range(1,8))) and all(
                    name in m.RULES for table in policies.values() for name in table.values()),"rule set")
            self.active = ({int(k):v for k,v in policies.items()},fit)
            return ["active",epoch,root([policies,fit])]
        if op=="predict":
            require(self.active is not None,"publication paused")
            return ["scored",epoch,predict(self.episodes,*self.active)]
        raise ValueError("not a consumer command")


def serve(endpoint):
    while True:
        raw = sys.stdin.buffer.readline(LIMIT+1)
        if not raw:
            break
        require(len(raw)<=LIMIT and raw.endswith(b"\n"),"wire length")
        data = json.loads(raw)
        require(encoded(data)+b"\n"==raw and type(data) is list,"wire")
        if data==["exit"]:
            break
        try:
            answer = endpoint.handle(*data)
        except (PermissionError,ValueError):
            answer = ["denied"]
        packet = encoded(answer)+b"\n"
        require(len(packet)<=LIMIT,"reply size")
        sys.stdout.buffer.write(packet)
        sys.stdout.buffer.flush()


if __name__=="__main__":
    mode,path,*slot = sys.argv[1:]
    require(mode in ("device","consumer"),"role")
    serve(Device(Path(path),int(slot[0])) if mode=="device" else Consumer(Path(path)))
