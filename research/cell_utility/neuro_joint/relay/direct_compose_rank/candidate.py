"""Post-call, pre-score features for simulated trajectory choice."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from struct import pack,unpack

from prefix import encoded,read,root,split,task_root
from ..direct_compose_state.replay import collect
from ..direct_repeated.study import TEACHERS,check


@dataclass(frozen=True)
class Candidate:
    count: int
    rows: int
    observed: bool
    replayed: bool
    delta: bytes

    @property
    def bad(self):
        return self.observed or self.replayed


def visible(messages):
    return [{k:v for k,v in m.items() if k in ("role","tool_calls","error","execution_status","id","requestor")}
            for m in messages]


def describe(engine,domain,messages):
    path = collect(domain,None,{"messages":messages})
    check(not path.problems,"unsupported path")
    run = engine.replay(path.writes)
    return Candidate(len(path.writes),len(run.end),any(path.responses),any(run.errors),encoded(run.end))


def frame(c,kind):
    flags = int(c.observed)+2*int(c.replayed)
    metadata = pack(">BBB",c.count,c.rows,flags)
    if kind=="local":
        return metadata
    if kind=="digest":
        return metadata+sha256(c.delta).digest()
    check(kind=="exact","encoding")
    return metadata+pack(">I",len(c.delta))+c.delta


def decode(raw,kind):
    check(len(raw)>=3,"frame")
    n,r,flags = unpack(">BBB",raw[:3])
    check(flags<4,"flags")
    if kind=="local":
        check(len(raw)==3,"local")
        key = b""
    elif kind=="digest":
        check(len(raw)==35,"digest")
        key = raw[3:]
    else:
        check(kind=="exact" and len(raw)>=7 and len(raw)==7+unpack(">I",raw[3:7])[0],"exact")
        key = raw[7:]
    return Candidate(n,r,bool(flags&1),bool(flags&2),key)


def census(group,stats):
    stats["groups"] += 1
    stats["calls"] += len(group)
    stats["writes"] += sum(t.count for t in group)
    stats["observed_error"] += sum(t.observed for t in group)
    stats["replayed_error"] += sum(t.replayed for t in group)
    stats["classes/"+str(len(set(t.delta for t in group)))] += 1
    for kind in ("local","digest","exact"):
        frames = [frame(t,kind) for t in group]
        copied = [decode(v,kind) for v in frames]
        stats[kind+"/payload"] += sum(map(len,frames))
        stats[kind+"/peak"] = max(stats[kind+"/peak"],sum(map(len,frames)))
        if kind=="local":
            check(all((t.count,t.rows,t.observed,t.replayed)==(c.count,c.rows,c.observed,c.replayed)
                  for t,c in zip(group,copied,strict=True)),"metadata")
        else:
            check(all((a.delta==b.delta)==(c.delta==d.delta)
                      for a,c in zip(group,copied,strict=True) for b,d in zip(group,copied,strict=True)),"partition")
    stats["exact_length"] += 12
    stats["reply"] += 3


def panel(archive,domain,engine,reverse):
    roster = {}
    train = None
    y = {}
    for name in (TEACHERS[::-1] if reverse else TEACHERS):
        keys,episodes = read(archive,domain,name)
        if train is None:
            train,held = split(keys)
        check(keys==train+held,"shared tasks")
        for ep in episodes:
            key = task_root(domain,ep["task_id"])
            idx = (key,ep["trial"],name)
            check(idx not in roster,"unique")
            roster[idx] = describe(engine,domain,visible(ep["messages"]))
            if key in train:
                y[idx] = int(ep["reward_info"]["reward"]==1)
    groups,labels = {},{}
    stats = {}
    for sample,keys in (("train",train),("held",held)):
        count = Counter()
        for key in keys:
            for trial in range(4):
                group = tuple(roster[key,trial,name] for name in TEACHERS)
                census(group,count)
                groups[key,trial] = group
                if sample=="train":
                    labels[key,trial] = tuple(y[key,trial,name] for name in TEACHERS)
        stats[sample] = dict(keys=root(keys),counts=count)
    check(len(groups)*3==len(roster) and len(labels)*3==len(y),"coverage")
    return groups,labels,stats
