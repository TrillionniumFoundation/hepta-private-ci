"""Offline timekeeper, independent of the reward-state update."""
from collections import Counter
from datetime import timedelta
from heapq import heappush,heappop
from itertools import product
from prefix import root
from ..direct_repeated.study import bit,check,IDS,TEACHERS,ranking
from ..direct_calendar_teacher.observed import when
from .state import State,announce,confirm,receive


LAGS = (0,60,600,3600,None)
OFFSETS = tuple(product((-1,0,1),repeat=3))
ZERO = (0,0,0)


def usec(delta):
    return (86400*delta.days+delta.seconds)*1000000 + delta.microseconds


def calendar(tasks,offset):
    dates = []
    for k,table in tasks.items():
        for t in range(4):
            start,end = [tuple(when(table[i][t],event)+timedelta(hours=offset[i]) for i in IDS)
                         for event in ("start","end")]
            check(all(a<=b and a.tzinfo is b.tzinfo is None for a,b in zip(start,end,strict=True)),
                  "invalid local clock")
            dates.append((min(start),k,t,start,end))
    return sorted(dates)


def settings(rate,offset):
    if offset==ZERO:
        for k,idx in (*zip(TEACHERS,IDS,strict=True),("leader",ranking(rate)[0])):
            yield k,None,False,None,idx
    for warm,prior in (("cold",None),("warm",rate)):
        for mode,keyed in (("global",False),("keyed",True)):
            for lag in LAGS if offset==ZERO else (0,):
                yield f"{warm}/{mode}/{lag}",prior,keyed,lag,None


def route(tasks,held,dates,prior,keyed,lag,fixed=None):
    # Only the timekeeper handles future clocks, trial indices and task roles.
    state = State(prior)
    pending,actions,events = [],[],[]
    views,dispatch = Counter(),Counter()
    arrival_log,placement_log = [],[]
    counters = {name:Counter() for name in ("train","held")}
    index = {k:j for j,k in enumerate(sorted(tasks))}
    issued = set()
    high = ties = simultaneous = 0
    previous = None
    for seq,(now,k,t,start,end) in enumerate(dates):
        check(previous is None or previous<=now,"order")
        simultaneous += now==previous
        previous = now
        check((k,t) not in issued,"duplicate issue")
        issued.add((k,t))
        role = "held" if k in held else "train"
        stats = counters[role]
        before = len(arrival_log)
        while pending and pending[0][0]<=now:
            at,s,key,trial,teacher,request = heappop(pending)
            check(s<seq,"future assignment")
            ties += at==now
            # No label access occurs before the recorded end plus the extra delay.
            raw = confirm(request,bit(tasks[key][teacher][trial]))
            z = receive(request,raw)
            check(request==announce(s,teacher),"dispatch receipt")
            state.observe(key if keyed else None,teacher,z)
            events.append((1,index[key],teacher,z))
            views[key] += 1
            source = "held" if key in held else "train"
            counters[source]["reported"] += 1
            counters[source]["fourth_reported"] += trial==3
            stats["new_from_"+source] += 1
            arrival_log.append((seq,s,at.isoformat(),raw.hex()))
        n = len(arrival_log)
        m = n-before
        stats["calls"] += 1
        stats["new"] += m
        stats["visible_sum"] += n
        stats["no_reports_yet"] += n==0
        stats["no_new"] += m==0
        stats["prior_same_task"] += views[k]
        stats["any_prior_same_task"] += views[k]>0
        stats["pending_sum"] += seq-n
        stats["by_nominal_fourth"] += t==3 and views[k]>0
        stats["visible_by_nominal_fourth"] += views[k] if t==3 else 0
        stats["visible_by_last"] += views[k] if dispatch[k]==3 else 0
        stats["on_nominal_fourth"] += m if t==3 else 0
        stats["max_new"] = max(stats["max_new"],m)
        stats["max_visible"] = max(stats["max_visible"],n)
        i = state.action(k if keyed else None) if fixed is None else fixed
        req = announce(seq,i)
        stats["chosen_"+TEACHERS[i]] += 1
        placement_log.append((k,t,now.isoformat(),req.hex(),m,n,views[k]))
        events.append((0,index[k],i,-1))
        actions.append((k,t,i,usec(start[i]-now),usec(end[i]-start[i])))
        dispatch[k] += 1
        high = max(high,seq+1-n)
        if lag is not None:
            heappush(pending,(end[i]+timedelta(seconds=lag),seq,k,t,i,req))
    total,visible = len(actions),len(arrival_log)
    check(total==4*len(dispatch) and set(dispatch.values())=={4},"task completeness")
    late = len(pending)
    missing = total if lag is None and fixed is None else 0
    absent = total if fixed is not None else 0
    check(visible+late+missing+absent==total,"reply partition")
    check(sum(stats["new"] for stats in counters.values())==visible,"new receipts")
    check(sum(state.count)==visible,"reported counts")
    check(all(x[0]>previous or (x[0]==previous and x[1]==total-1) for x in pending),"post-horizon")
    for role in counters:
        stats = counters[role]
        stats["late"] = stats["calls"]-stats["reported"] if lag is not None else 0
        stats["missing"] = stats["calls"] if missing else 0
    info = dict(issued=total,consumed=visible,late=late,missing=missing,not_solicited=absent,
                peak_unreported=high,receipt_at_release=ties,release_ties=simultaneous,
                placement=root(placement_log),receipts=root(arrival_log),stream=root(events),
                request_bytes=2*total,visible_bytes=2*visible,late_bytes=2*late,
                extra_key_once=32*len(dispatch) if keyed else 0,
                extra_key_each=32*total if keyed else 0,
                train=dict(counters["train"]),held=dict(counters["held"]))
    return info,actions,events


def decide(train,held,rate):
    union = train|held
    check(len(union)==len(train)+len(held),"task split")
    cases,clocks = {},{}
    for offset in OFFSETS:
        dates = calendar(union,offset)
        compact = [row for row in dates if row[1] in held]
        entries,paths = {},{}
        for name,prior,keyed,lag,fixed in settings(rate,offset):
            profile,actions,events = route(union,held,dates if prior is None else compact,prior,keyed,lag,fixed)
            entries[name] = profile
            paths[name] = (actions,events)
        clocks[offset] = entries
        cases[offset] = paths
    frozen = dict(main=clocks[ZERO],sensitivity=root([[o,clocks[o]] for o in OFFSETS]))
    return frozen,cases
