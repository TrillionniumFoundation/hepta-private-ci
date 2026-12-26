"""Apply only already-completed reports at a common decision deadline."""
from bisect import bisect_right
from datetime import datetime
from fractions import Fraction as F
from itertools import product
from ..direct_repeated.study import IDS,ranking,bit,check


def when(episode,key):
    return datetime.fromisoformat(episode[key+"_time"])


def cut(panel,step):
    return min(when(row[step],"start") for row in panel)


def before(tasks):
    return tuple(sorted((when(panel[i][t],"end"),bit(panel[i][t]))
                        for panel in tasks.values() for t in range(4)) for i in IDS)


def rates(training,deadline):
    hit = []
    total = []
    for values in training:
        n = bisect_right(values,(deadline,1))
        total.append(n)
        hit.append(sum(v for _,v in values[:n]))
    return tuple(F(a+1,b+2) for a,b in zip(hit,total,strict=True)),tuple(total)


def route(rate,status):
    return ranking([p if v is None else (p+v)/2 for p,v in zip(rate,status,strict=True)])[0]


def available(panel,path,deadline):
    status = [None]*3
    for t,i in enumerate(path):
        if when(panel[i][t],"end")<=deadline:
            status[i] = bit(panel[i][t])
    return tuple(status)


def variants(rate,status):
    unknown = [i for i,v in enumerate(status) if v is None]
    active = [i for i,v in enumerate(status) if v is not None]
    answers = set()
    for draw in product((0,1),repeat=len(unknown)):
        pending = list(status)
        for i,v in zip(unknown,draw,strict=True):
            pending[i] = v
        answers.add(route(rate,pending))
    discarded = []
    for i in active:
        pending = list(status)
        pending[i] = None
        discarded.append(route(rate,pending))
    return tuple(sorted(answers)),tuple(discarded)


def plan(panel,prior,history):
    # The first deadline is taken literally even if another stored trial began earlier.
    start = cut(panel,0)
    deadline = cut(panel,3)
    first_any = min(cut(panel,t) for t in range(4))
    safe_rate,safe_count = rates(history,first_any)
    nominal,nominal_count = rates(history,start)
    mature,mature_count = rates(history,deadline)
    ordering = {"fixed":ranking(prior),"nominal":ranking(nominal),"early":ranking(safe_rate)}
    choices = {}
    for label,path in ordering.items():
        rate = prior if label=="fixed" else mature
        visible = available(panel,path,deadline)
        paths,skips = variants(rate,visible)
        active = route(rate,visible)
        local = [when(panel[i][t],"end")<=when(panel[i][3],"start") for t,i in enumerate(path)]
        busy = [when(panel[i][t],"start")<=deadline<when(panel[i][t],"end") for t,i in enumerate(path)]
        not_started = [when(panel[i][t],"start")>deadline for t,i in enumerate(path)]
        known = [z is not None for z in visible]
        check(sum(busy)+sum(not_started)+sum(known)==3,"time partition")
        ordered = [panel[i][t] for t,i in enumerate((*path,active))]
        sequential = all(when(a,"end")<=when(b,"start") for a,b in zip(ordered,ordered[1:]))
        overlap = [i for t,i in enumerate(path)
                   if when(panel[i][t],"end")>when(panel[active][3],"start")]
        choices[label] = dict(selected=(*path,active),ignore=(*path,ranking(rate)[0]),late=paths,
                              drop=skips,known=tuple(known),same_teacher=sum(local),busy=sum(busy),
                              future=sum(not_started),sequential=sequential,
                              incomplete_by_selected=len(overlap),leader=path[0])
    return choices,dict(initial=nominal_count,early=safe_count,fourth=mature_count,
                        starts_out_of_order=first_any<start,inverted=start>deadline)


def chronology(tasks):
    entries = [ep for row in tasks.values() for seq in row for ep in seq]
    ordered = comparable = naive = missing = 0
    for ep in entries:
        if ep.get("start_time") is None or ep.get("end_time") is None:
            missing += 1
            continue
        try:
            a,b = when(ep,"start"),when(ep,"end")
            ordered += a<=b
            comparable += 1
            naive += a.tzinfo is b.tzinfo is None
        except (TypeError,ValueError):
            pass
    check(ordered==len(entries),"missing or noncomparable records")
    return dict(total=len(entries),comparable=comparable,missing=missing,naive=naive,ordered=ordered)
