from bisect import bisect_left
from datetime import timedelta
from fractions import Fraction as F
from time import perf_counter_ns,process_time_ns
from prefix import root
from ..direct_repeated.study import check,ranking,IDS
from ..direct_queue.replay import usec
from ..direct_needed_bits.certificate import forced
from .wire import Wire
from .code import POLL,PLAIN,REPORT


MODES = ("eager","guard","one","fixed")


def decision(actions,key,seen,pending,eligible,prior,keyed,remaining,anchor):
    if not remaining:
        return anchor
    ids = list(seen)+[seq for i in eligible for seq in pending[i]]
    items = [(j,actions[j][2],1+int(keyed and actions[j][0]==key)) for j in ids]
    return forced(prior,items,seen,remaining,anchor)


def priority(actions,key,seen,pending,eligible,keyed):
    mass = [1]*3
    for seq in seen:
        k,_,i,_,_ = actions[seq]
        mass[i] += 1+int(keyed and k==key)
    def score(i):
        n = sum(1+int(keyed and actions[v][0]==key) for v in pending[i])
        return F(n,n+mass[i]),-i
    return max(eligible,key=score)


def dispatch(group,mode,dates,prior,keyed,anchor):
    check(mode in MODES,"mode")
    actions,seen,pending,receipts = [],{},[[],[],[]],[]
    remaining = 5
    subscriptions = rounds = peak = 0
    polls = []
    for j,(now,k,t,starts,ends) in enumerate(dates):
        eligible = [i for i in IDS if pending[i]]
        asked = []
        if mode=="fixed":
            chosen = ranking(prior)[0] if j<5 else anchor
        else:
            chosen = None if mode=="eager" and eligible else decision(
                actions,k,seen,pending,eligible,prior,keyed,remaining,anchor)
            while chosen is None:
                check(eligible,"no unknowns")
                peers = ([priority(actions,k,seen,pending,eligible,keyed)]
                         if mode=="one" else eligible)
                asked.extend(peers)
                for seq,z in group.fetch(peers,j,pending):
                    check(seq<j and seq not in seen,"record")
                    seen[seq] = z
                    receipts.append((j,seq,z))
                rounds += 1
                eligible = [i for i in eligible if i not in peers]
                chosen = decision(actions,k,seen,pending,eligible,prior,keyed,remaining,anchor)
        remaining -= int(chosen!=anchor)
        check(remaining>=0,"overrides")
        subscribe = remaining>0 and mode!="fixed"
        group.command(chosen,j,REPORT if subscribe else PLAIN)
        if subscribe:
            pending[chosen].append(j)
            subscriptions += 1
        polls.append(len(asked))
        peak = max(peak,sum(map(len,pending)))
        actions.append((k,t,chosen,usec(starts[chosen]-now),usec(ends[chosen]-starts[chosen])))
    peers = [i for i in IDS if pending[i]]
    drain = group.fetch(peers,None,pending)
    receipts.extend((len(dates),s,z) for s,z in drain)
    return actions,receipts,dict(subscriptions=subscriptions,remaining=remaining,
                                 pending_peak=peak,polls=sum(polls),rounds=rounds,
                                 zero_poll=polls.count(0),one_poll=polls.count(1),
                                 multiple=sum(n>1 for n in polls),drain_peers=len(peers))


def timing_profile(actions,receipts,n,dates,lag):
    starts = [v[0] for v in dates]
    expected = {} if lag is None else {
        i:bisect_left(starts,dates[i][4][actions[i][2]]+timedelta(seconds=lag),lo=i+1)
        for i in range(n)}
    check(len(expected)==len(receipts) and set(expected)=={s for _,s,_ in receipts},"final coverage")
    shifts = [j-expected[s] for j,s,z in receipts]
    check(all(a>=0 for a in shifts),"no observation before return")
    return dict(delivered=len(receipts),late=sum(t==len(starts) for t in expected.values()),
                deferred=sum(x>0 for x in shifts),total_deferred_ticks=sum(shifts),
                maximum_deferred=max(shifts,default=0),
                missed_before_last=sum(j==len(starts) and expected[s]<j for j,s,z in receipts),
                lost=n if lag is None else 0)


def trial(mode,dates,tasks,prior,lag,anchor,keyed):
    t0,c0 = perf_counter_ns(),process_time_ns()
    group = Wire(dates,tasks,lag)
    try:
        group.start()
        t1,c1 = perf_counter_ns(),process_time_ns()
        actions,receipts,result = dispatch(group,mode,dates,prior,keyed,anchor)
        t2,c2 = perf_counter_ns(),process_time_ns()
        workers = group.shutdown()
    finally:
        group.close()
    t3,c3 = perf_counter_ns(),process_time_ns()
    timing = dict(setup=t1-t0,replay=t2-t1,teardown=t3-t2,total=t3-t0,cpu=c3-c0,
                  replay_cpu=c2-c1,workers=workers)
    result.update(timing_profile(actions,receipts,result["subscriptions"],dates,lag))
    counts = dict(group.sizes)
    down = sum(v for k,v in counts.items() if k.startswith("out_"))
    up = sum(v for k,v in counts.items() if k.startswith("in_"))
    overhead = 33
    actions_size = counts["out_assign"]
    signals = 2*(result["polls"]+result["drain_peers"])
    escape_poll = counts.get("out_poll",0)-result["polls"]
    payload = down+up-overhead-actions_size-signals-escape_poll
    check(actions_size-len(actions)+escape_poll==group.escapes and payload>=0,"billing")
    result.update(total=down+up,forward=down,backward=up,bytes=counts,frames=dict(group.frames),
                  assignment=actions_size,control=overhead+signals+escape_poll,extra_command=group.escapes,
                  payload=payload,actions=root(actions),delivered_values=root(sorted((j,z) for _,j,z in receipts)),
                  receipt_clock=root(receipts))
    return result,timing
