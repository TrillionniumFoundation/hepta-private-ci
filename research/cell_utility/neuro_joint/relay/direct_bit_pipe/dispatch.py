from datetime import timedelta
from heapq import heappush,heappop
from time import perf_counter_ns,process_time_ns
from prefix import root
from ..direct_repeated.study import check,ranking
from ..direct_queue.replay import usec
from ..direct_queue.state import announce,receive
from ..direct_needed_bits.certificate import forced
from ..direct_bit_cover.query import next_bit
from .channel import Channels,packet,query


def dispatch(channel,dates,prior,lag,anchor,keyed):
    mode = channel.mode
    static = mode in ("counter","counter_sync")
    remaining = 5
    actions,queries,known,seen,due = [],[],{},set(),[]
    subscriptions = 0
    def accept(receipts):
        for i,raw in receipts:
            code = int.from_bytes(raw,"big")
            seq,j = divmod(code if mode=="ready" else code//2,3)
            check(i==j and seq<len(actions) and actions[seq][2]==i and seq not in seen,"return")
            seen.add(seq)
            if mode!="ready":
                known[seq] = receive(announce(seq,i),raw)
    for j,(now,k,t,starts,ends) in enumerate(dates):
        if mode!="counter":
            accept(channel.pulse())
        if mode=="known":
            while due and due[0][0]<=now:
                _,seq = heappop(due)
                seen.add(seq)
        if static:
            chosen = ranking(prior)[0] if j<5 else anchor
        else:
            items = [(s,actions[s][2],1+int(keyed and k==actions[s][0])) for s in sorted(seen)]
            chosen = forced(prior,items,known,remaining,anchor)
            while chosen is None:
                check(mode in ("ready","known"),"incomplete push")
                seq = next_bit(prior,items,known)
                teacher = actions[seq][2]
                channel.send(teacher,"ask",query(seq,teacher))
                raw = channel.read(teacher,"reply",2)
                z = known[seq] = receive(announce(seq,teacher),raw)
                queries.append((j,seq,z))
                chosen = forced(prior,items,known,remaining,anchor)
        remaining -= int(chosen!=anchor)
        check(remaining>=0,"counter exhausted")
        subscribe = mode=="push" or (not static and remaining!=0)
        subscriptions += int(subscribe)
        channel.send(chosen,"assign",packet(j,chosen,subscribe))
        actions.append((k,t,chosen,usec(starts[chosen]-now),usec(ends[chosen]-starts[chosen])))
        if mode=="known" and subscribe and lag is not None:
            heappush(due,(ends[chosen]+timedelta(seconds=lag),j))
    late = []
    if mode!="counter":
        late = channel.pulse(True)
        accept(late)
    if mode in ("ready","push","stop"):
        check(len(seen)==(0 if lag is None else subscriptions),"drain count")
    return dict(actions=root(actions),questions=root(queries),purchased=len(queries),
                subscriptions=subscriptions,late_frames=len(late),lost_attempts=(
                    subscriptions if lag is None and mode in ("ready","push","stop") else 0))


def trial(mode,dates,tasks,prior,lag,anchor,keyed):
    t0,c0 = perf_counter_ns(),process_time_ns()
    group = Channels(mode,dates,tasks,lag)
    try:
        group.start()
        t1,c1 = perf_counter_ns(),process_time_ns()
        result = dispatch(group,dates,prior,lag,anchor,keyed)
        t2,c2 = perf_counter_ns(),process_time_ns()
        worker = group.shutdown()
    finally:
        group.close()
    t3,c3 = perf_counter_ns(),process_time_ns()
    wall = dict(start_ns=t1-t0,replay_ns=t2-t1,end_ns=t3-t2,total_ns=t3-t0)
    cpu = dict(start_ns=c1-c0,replay_ns=c2-c1,end_ns=c3-c2,total_ns=c3-c0,worker_ns=worker)
    counts = dict(group.sizes)
    fwd = sum(v for k,v in counts.items() if k.startswith("out_"))
    back = sum(v for k,v in counts.items() if k.startswith("in_"))
    transfer = sum(counts.get(k,0) for k in ("out_assign","out_ask","in_push","in_reply","in_ready"))
    check(counts["out_assign"]==2*len(dates),"assignment frame")
    check(fwd+back-transfer==33+(0 if mode=="counter" else 6*(1+len(dates))),"clock layers")
    result.update(bytes=counts,frames=dict(group.frames),forward=fwd,backward=back,
                  application=transfer,control=fwd+back-transfer)
    return result,dict(wall=wall,dispatcher=cpu)
