from time import perf_counter_ns,process_time_ns
from prefix import root
from ..direct_repeated.study import check
from ..direct_queue.replay import usec
from ..direct_needed_bits.certificate import forced
from .wire import Wire,ASSIGN


def terms(actions,key,seqs,keyed):
    return [(s,actions[s][2],1+int(keyed and actions[s][0]==key)) for s in seqs]


def schedule(group,dates,prior,anchor,keyed,fold,lag):
    history,actions,received = {},[],[]
    pending = [[],[],[]]
    remaining = 5
    subscriptions = piggyback = peak = 0
    for j,(now,k,t,starts,ends) in enumerate(dates):
        before = None
        if fold:
            # All earlier subscribed requests have either returned or are pending.
            # Maximizing interval endpoints over bits also covers absent arrivals.
            terms_all = terms(actions,k,range(subscriptions),keyed) if remaining else []
            before = forced(prior,terms_all,history,remaining,anchor)
        inline = before is not None
        inline_sub = remaining-int(before!=anchor)>0 if inline else None
        answers = group.pulse(pending,before,inline_sub)
        for seq,z in answers:
            check(seq not in history and seq<j,"prior selection")
            history[seq] = z
            received.append((j,seq,z))
        realized = terms(actions,k,history,keyed) if remaining else []
        i = forced(prior,realized,history,remaining,anchor)
        check(i is not None,"complete responses")
        remaining -= int(i!=anchor)
        subscribe = remaining>0
        if inline:
            check((before,inline_sub)==(i,subscribe),"early decision")
            piggyback += 1
        else:
            group.send(i,"assign",ASSIGN[subscribe])
        if subscribe:
            pending[i].append(j)
            subscriptions += 1
        actions.append((k,t,i,usec(starts[i]-now),usec(ends[i]-starts[i])))
        peak = max(peak,max(map(len,pending)))
    late = group.pulse(pending,drain=True)
    received.extend((len(dates),s,z) for s,z in late)
    check(len(received)==(subscriptions if lag is not None else 0),"finite returns")
    return dict(actions=root(actions),receipts=root(received),subscribed=subscriptions,peak=peak,
                bundled=piggyback,delivered=len(received),late=len(late),
                lost=subscriptions if lag is None else 0)


def trial(mode,dates,tasks,prior,lag,anchor,keyed):
    begin,ca = perf_counter_ns(),process_time_ns()
    group = Wire(mode=="group",dates,tasks,lag)
    try:
        group.start()
        start,cb = perf_counter_ns(),process_time_ns()
        result = schedule(group,dates,prior,anchor,keyed,mode!="single",lag)
        end,cc = perf_counter_ns(),process_time_ns()
        child = group.shutdown()
    finally:
        group.close()
    finish,cd = perf_counter_ns(),process_time_ns()
    timing = dict(setup=start-begin,replay=end-start,teardown=finish-end,total=finish-begin,
                  cpu=cd-ca,replay_cpu=cc-cb,workers=child)
    words = dict(group.sizes)
    forward = sum(v for k,v in words.items() if k.startswith("out_"))
    backward = sum(v for k,v in words.items() if k.startswith("in_"))
    control = 33+6*(len(dates)+1)
    separate = len(dates)-result["bundled"]
    returns = forward+backward-control-separate
    check(returns>=0 and words.get("out_assign",0)==separate,"framing")
    result.update(bytes=words,frames=dict(group.frames),forward=forward,backward=backward,
                  control=control,separate=separate,payload=returns,total=forward+backward)
    return result,timing
