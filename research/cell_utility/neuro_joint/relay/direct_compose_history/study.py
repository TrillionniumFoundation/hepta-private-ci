"""One request list, causal per-sender histories, independent fault probes."""
from collections import Counter
from random import Random
from ..direct_repeated.study import check
from ..direct_compose_exit.force import Controller
from ..direct_compose_exit.schedule import cohort
from ..direct_compose_needed.replay import ordering,provider
from ..direct_compose_needed.request import dispatch
from .codec import Link,MODES,tally,isolated

POLICIES = ("task","trial","frame")
FAULTS = ("ack","receipt","missing","twice","unconfirmed")


def requests(archive,d,engine,rank,plans,previous,reverse):
    groups = cohort(archive,d,engine,False,reverse)
    ctrl = Controller(rank)
    rule = "state_normal"
    order = ordering(plans["rules"][rule]["optimum"],ctrl.order,"fixed")
    rows = []
    totals = Counter()
    for (key,t),group in groups.items():
        ask = provider(group)
        payloads = []
        def fetch(i,kind):
            packet = ask(i,kind)
            if kind=="raw":
                payloads.append((i,packet))
            return packet
        _,_,bill = dispatch(ctrl,rule,"attached",order,fetch)
        totals.update(bill)
        check(len({i for i,_ in payloads})==len(payloads),"one per sender")
        rows.append((key,payloads,bill["bytes"]-bill["delta"]))
    check(totals==Counter(previous["rules"][rule]["previous"]),"query costs")
    return rows


def experiment(rows,mode,policy,audit=False):
    channels = tuple(Link() for _ in range(3))
    previous = None
    seen = set()
    cost = Counter()
    strata = {"first":Counter(),"later":Counter()}
    faults = {kind:Counter() for kind in FAULTS}
    for key,frames,fixed in rows:
        label = "later" if key in seen else "first"
        before = tally(cost)
        if previous!=key or policy=="trial":
            for channel in channels:
                channel.reset(cost)
            check(all(not c.tx and not c.rx for c in channels),"task reset")
        seen.add(key)
        previous = key
        cost["previous_control"] += fixed
        for i,value in frames:
            channel = channels[i]
            if policy=="frame":
                channel.reset(cost)
            cost["available"] += bool(channel.tx)
            if audit:
                for kind in FAULTS:
                    other = isolated(channel,value,mode,kind)
                    faults[kind]["frame_bytes"] += tally(other)
                    faults[kind]["confirmed"] += other["confirmed"]
                    faults[kind]["attempts"] += other["attempts"]
                    faults[kind]["negative_bytes"] += other["refuse"]
                    faults[kind]["ack_and_receipt"] += other["ack"]+other["receipt"]
                    faults[kind]["commit"] += other["commit"]
                    faults[kind]["recovery_reset"] += other["reset"]+other["reset_echo"]
            check(channel.send(value,mode,cost),"complete")
        strata[label]["groups"] += 1
        strata[label]["frames"] += len(frames)
        strata[label]["all_bytes"] += tally(cost)-before+fixed
    cost["all_bytes"] = tally(cost)+cost["previous_control"]
    cost["tail_bytes"] = sum(len(c.rx) for c in channels)
    check(cost["all_bytes"]==sum(row["all_bytes"] for row in strata.values()),"group sum")
    out = dict(cost=cost,strata=strata)
    if audit:
        for k,v in faults.items():
            v["isolated_total"] = cost["previous_control"]+cost["reset"]+cost["reset_echo"]+v["frame_bytes"]
        out["faults"] = faults
    return out


def analyze(rows,previous):
    out = {}
    for policy in POLICIES:
        table = out[policy] = {}
        for mode in MODES:
            primary = policy=="task" and mode=="history"
            result = experiment(rows,mode,policy,primary)
            shuffled = []
            for seed in range(16):
                cases = rows.copy()
                Random(997+seed).shuffle(cases)
                cost = experiment(cases,mode,policy)["cost"]
                shuffled.append((cost["all_bytes"],cost["available"],cost["resets"]))
            result["randomized"] = shuffled
            table[mode] = result
    old = previous["rules"]["state_normal"]["modes"]["zlib"]
    check(old["counts"]["payload"]==out["task"]["zlib"]["cost"]["payload"]+
          out["task"]["zlib"]["cost"]["confirmed"]*4,"independent zlib payload")
    return dict(original=old["first"],policies=out)
