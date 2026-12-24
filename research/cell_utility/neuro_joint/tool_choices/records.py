"""Assistant-visible prefixes, ordered method tuples and held-out support checks."""
from dataclasses import dataclass

import numpy as np

import prefix
from transfer_domain import freeze
from transfer_domain.visibility import agent_view
from ..amplitude import signals as s,optimizer as opt


def aligned(domain,teacher,ep):
    # Current calls label this row only. Prefix.project constructs the concrete
    # features before observing that action, including any earlier parallel bit.
    specific=list(prefix.project(domain,teacher,ep))
    coarse=list(freeze.project(ep,freeze.empty_audit()))
    actions=[]
    previous=last=None
    parallel=False
    missed=0
    catalog=prefix.ACTIONS[domain]
    for message in ep["messages"]:
        role=message["role"]
        if role=="assistant":
            tools=tuple(catalog.index(call["name"]) for call in (message.get("tool_calls") or []))
            s.check(all(i>0 for i in tools))
            first=tools[0] if tools else 0
            if previous in ("user","tool"):
                idx=len(actions)
                item=specific[idx]
                summary,label=coarse[idx]
                s.check(item.y==first and item.parallel==(len(tools)>1) and
                        int(bool(tools))==label and item.x[0]==summary[0]==int(previous=="tool"))
                s.check(item.x[5]==summary[3]==parallel)
                s.check(tuple(int(last==i) for i in range(16))==item.x[8:24])
                actions.append(tools)
            else:
                missed+=1
            last=first
            parallel=len(tools)>1
        previous=role
    s.check(len(actions)==len(specific)==len(coarse))
    packet=dict(scope=prefix.root(["exact-ordered-action",domain,specific[0].source,teacher,ep["trial"]]),
                features=[entry.x for entry in specific]) if actions else None
    return packet,[x for x,_ in coarse],actions,missed


@dataclass(frozen=True)
class Archive:
    packets:list
    structure:np.ndarray
    labels:list
    owners:np.ndarray
    tasks:np.ndarray
    trials:np.ndarray
    successes:np.ndarray
    complete:np.ndarray
    skipped:int
    empty:int

    def metadata(self):
        return dict(steps=len(self.labels),tasks=len(np.unique(self.tasks)),episodes=len(self.packets),
                    calls=sum(bool(t) for t in self.labels),parallel=sum(len(t)>1 for t in self.labels),
                    missing_labels=self.skipped,empty=self.empty,teacher_success=int(self.successes.sum()))


def read(archive,domain,training):
    packets,structure,labels,tasks,trials,owners,successes,complete=[],[],[],[],[],[],[],[]
    skipped=empty=0
    for teacher in (freeze.TEACHERS if training else ("o4",)):
        ids,episodes=prefix.read(archive,domain,teacher)
        allowed=set(prefix.split(ids)[0 if training else 1])
        selected=[ep for ep in episodes if prefix.task_root(domain,ep["task_id"]) in allowed and
                  (not training or ep["reward_info"]["reward"]==1)]
        for ep in agent_view(selected):
            item,coarse,actions,missed=aligned(domain,teacher,ep)
            skipped+=missed
            if not actions:
                empty+=1
                continue
            owner=prefix.task_root(domain,ep["task_id"])
            tasks.extend([owner]*len(actions))
            owners.append(owner)
            trials.extend([len(packets)]*len(actions))
            packets.append(item)
            structure.extend(coarse)
            labels.extend(actions)
            successes.append(ep["reward_info"]["reward"]==1)
            complete.append(not missed)
    n=len(labels)
    s.check(n==len(tasks)==len(trials)==len(structure))
    return Archive(packets,np.asarray(structure,dtype=float),labels,np.array(owners),np.array(tasks),
                   np.array(trials),np.array(successes),np.array(complete),skipped,empty)


def catalog(domain,training):
    return [()]+[(i,) for i in range(1,len(prefix.ACTIONS[domain]))]+sorted({t for t in training.labels if len(t)>1})


def channels(binary,archive,edges):
    rust,receipts,elapsed=s.decode(binary,archive.packets,edges)
    obs=s.simple(archive.packets)
    v=opt.Inputs(obs["raw"]/s.Q,obs["lag"]/s.Q,obs["ema"]/s.Q,rust[s.MAIN]/s.Q)
    return dict(batch=v,coarse=archive.structure,home=rust["home"]/s.Q),dict(
                   native_ms=elapsed,config=receipts[s.MAIN]["config"],edges=sum(x is not None for x in edges))
