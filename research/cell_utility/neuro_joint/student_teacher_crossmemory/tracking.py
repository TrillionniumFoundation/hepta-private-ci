"""Keep the already-approved structural prefix. No new message fields are forwarded."""
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from prefix import ACTIONS,root
from ..student_teacher_crossturn import adapter as h

check = h.check


@dataclass(frozen=True)
class State:
    c:int
    history:int
    roles:bytes
    local:bytes


@dataclass(frozen=True)
class Label:
    context:State
    truth:int
    prediction:object


class Tracker:
    def __init__(self,domain,predict):
        self.domain = domain
        self.predict = predict
        self.roles = bytearray()
        self.local = bytearray()
        self.last = 5
        self.mark = 0
        self.n = 0
        self.current = self.prompt = None
        self.actions = []

    def take(self,frame,last_result):
        kind = frame["kind"]
        if kind=="result":
            tag = 32+frame["slot"]
            self.roles.append(tag)
            self.local.append(tag)
            if last_result:
                check(self.prompt is None and self.current is not None)
                x,prior = self.current
                context = State(x,prior,bytes(self.roles),bytes(self.local))
                self.prompt = context,self.predict(context)
                self.current = None
            return
        check(self.current is None)
        if kind=="user":
            check(not frame["mask"] and self.prompt is None)
            self.mark |= 4
            self.local.append(0)
            self.roles.append(0)
            return
        check(kind in ("calls","reply"))
        name = ACTIONS[self.domain][frame["first"]] if kind=="calls" else "reply"
        role = h.METHOD.get(name)
        if self.prompt is not None:
            state,forecast = self.prompt
            truth = (0 if role is None else 1 if role!=h.EFFECT else
                     3 if name=="transfer_to_human_agents" else 2)
            self.actions.append(Label(state,truth,forecast))
            self.prompt = None
        if role is None:
            check(name=="reply")
            self.roles.append(1)
            self.local.append(1)
        else:
            count = frame["count"]
            self.roles.extend((2+role,count))
            self.local.extend((2+frame["first"],count))
            x = role*6+3*int(count>1)+min(self.n,2)
            self.current = x,x*48+8*self.last+self.mark
            self.mark = (self.mark&3) | (2 if role==h.DETAIL else 1 if role==h.EFFECT else 0)
            self.last = role
            self.n += 1


def replay(repo,d,learning,predict):
    eps,allowed,test = h.inventory(repo,d)
    members = allowed if learning else test
    slots = h.records(eps,members,d,learning)
    output = []
    counts = Counter()
    with TemporaryDirectory() as temp,closing(h.Controller(
            Path(temp)/"host.db",d,create=True,clock=lambda:1)) as host:
        endpoint = h.Endpoint(host,{"sim_"+n:n for n in ACTIONS[d][1:]})
        grants = {}
        for key,episodes in slots:
            uid = members[key[0]]
            owner = root(["matched-service-history",d,uid])
            if owner not in grants:
                grants[owner] = endpoint.grant(owner,h.LEARN if learning else h.SHADOW,
                                                until=99,approved=True)
            group = []
            for teacher,episode in zip(h.TEACHERS,episodes,strict=True):
                flags = {"learn" if learning else "shadow":grants[owner]}
                channel = endpoint.start(owner,root([key[0],teacher]),key[1],**flags)
                agent = object()
                sender = h.Exporter(channel,agent)
                tracker = Tracker(d,predict)
                try:
                    for msg in episode["messages"]:
                        if msg["role"]=="user":
                            check(not msg.get("tool_calls"))
                            sender.user(None,accepted=True)
                        elif msg["role"]=="assistant":
                            sender.turn(lambda:h.project_turn(agent,msg),accepted=True)
                        else:
                            check(msg["role"]=="tool" and msg["requestor"]=="assistant")
                            sender.result(lambda:h.fixture(agent,"tool_output",msg["id"]),accepted=True)
                        channel.check()
                        raw = channel._last
                        counts["frame_bytes"] += len(raw)
                        counts["frames"] += 1
                        tracker.take(h.decode(raw),channel.phase=="assistant")
                    check(tracker.prompt is None and tracker.current is None)
                    result = sender.finish(success=learning and episode["reward_info"]["reward"]==1)
                    check(result==("learned" if learning else "observed"))
                    counts["episodes"] += 1
                    counts["steps"] += len(tracker.actions)
                    counts["max_sequence_bytes"] = max(counts["max_sequence_bytes"],len(tracker.local))
                    group.append(tracker.actions)
                finally:
                    sender.abort()
            output.append((key,uid,group))
        for consent in grants.values():
            host.revoke(consent)
        check(not any(row[-1] for row in endpoint.ledger()))
    return output,counts
