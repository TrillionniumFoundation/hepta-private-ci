from datetime import timedelta
from heapq import heappop,heappush
from prefix import root
from ..direct_repeated.study import check,bit,ranking
from ..direct_queue.replay import usec,LAGS
from ..direct_queue.state import announce,confirm,receive
from .certificate import forced,smallest,pivotal


def start_bound(dates,leader,anchor,lag):
    # March the record clock with no labels. Stop as soon as one can be observed.
    ready = None
    initial = 0
    for now,_,_,_,finishes in dates:
        if ready is not None and ready<=now:
            break
        chosen = leader if initial<5 else anchor
        if lag is not None:
            at = finishes[chosen]+timedelta(seconds=lag)
            ready = at if ready is None else min(ready,at)
        initial += 1
    margin = usec(min(v[4][leader] for v in dates[:4])-dates[4][0])
    return dict(without_receipts=initial,saturates=leader!=anchor and initial>=5,
                fifth_slack_us_without_lag=margin)


def ask(tasks,dates,prior,anchor,keyed,lag,latest):
    heap,seen,known = [],[],{}
    actions,context,orders = [],[],[]
    issued,remaining,exhausted = {},5,None
    for j,(now,k,t,starts,ends) in enumerate(dates):
        while heap and heap[0][0]<=now:
            _,seq = heappop(heap)
            seen.append(seq)
        items = [(s,issued[s][2],1+int(keyed and k==issued[s][0])) for s in seen]
        context.append((remaining,items))
        chosen = forced(prior,items,known,remaining,anchor)
        while chosen is None:
            check(remaining>0,"no query after cap")
            target = next(s for s in (reversed(seen) if latest else seen) if s not in known)
            key,trial,i = issued[target]
            query = announce(target,i)
            response = confirm(query,bit(tasks[key][i][trial]))
            check(target<j and target not in known,"no duplicates")
            known[target] = receive(query,response)
            orders.append((j,target,query.hex(),response.hex()))
            chosen = forced(prior,items,known,remaining,anchor)
        actions.append((k,t,chosen,usec(starts[chosen]-now),usec(ends[chosen]-starts[chosen])))
        if chosen!=anchor:
            remaining -= 1
            if remaining==0:
                exhausted = j
        issued[j] = (k,t,chosen)
        if lag is not None:
            heappush(heap,(ends[chosen]+timedelta(seconds=lag),j))
    n,m = len(actions),len(orders)
    # The triggering action itself also needs no report once chosen.
    subscribed = n if exhausted is None else exhausted
    check(all(seq<subscribed for _,seq,_,_ in orders),"subscription")
    check(m<=len(seen) and m==len(known) and remaining>=0,"ledger")
    counts = dict(calls=n,purchases=m,returned=len(seen),arrived_unused=len(seen)-m,late=len(heap),
                  forever_lost=n if lag is None else 0,subscribe_until=subscribed,after_cap=0,
                  dispatch=2*n,full_attempts=2*n,stop_attempts=2*subscribed,queries=2*m,replies=2*m,
                  free_schedule=4*m,ready_ordered=4*m+n,ready_identified=4*m+2*n,
                  ready_ordered_stop=4*m+subscribed,ready_identified_stop=4*m+2*subscribed,
                  key_once=32*len(tasks) if keyed else 0)
    certificate = dict(actions=root(actions),arrivals=root(context),purchases=root(orders),counts=counts)
    return certificate,(actions,context,orders)


def audit(tasks,prior,anchor,trace):
    actions,context,orders = trace
    minimum,pivots,positions = [],set(),0
    bought = {item[1] for item in orders}
    available = {}
    used = 0
    for j,(remaining,items) in enumerate(context):
        for seq,_,_ in items:
            if seq not in available:
                k,t,i,_,_ = actions[seq]
                available[seq] = bit(tasks[k][i][t])
        truth = forced(prior,items,available,remaining,anchor)
        check(truth==actions[j][2],"exact full-information assignment")
        minimum.append(smallest(prior,items,available,remaining,anchor))
        while used<len(orders) and orders[used][0]<=j:
            used += 1
        check(used>=minimum[-1],"lower bound")
        flips = pivotal(prior,items,available,remaining,anchor)
        positions += len(flips)
        pivots.update(flips)
    check(pivots<=bought,"unread pivotal label")
    return dict(max_certificate=max(minimum),sum_if_forget=sum(minimum),unconditional=minimum.count(0),
                unique_pivots=len(pivots),flip_positions=positions,used=len(orders),
                offline_lower=max(len(pivots),max(minimum)),pivots=root(sorted(pivots)),minima=root(minimum))


def choose(tasks,dates,rate,anchor):
    timing = {str(lag):start_bound(dates,ranking(rate)[0],anchor,lag) for lag in LAGS}
    frozen = dict(timing=timing,profiles={})
    active = {}
    for lag in LAGS:
        for mode,keyed in (("global",False),("keyed",True)):
            one = None
            for policy,latest in (("first",False),("last",True)):
                key = f"{mode}/{lag}/{policy}"
                freeze,trace = ask(tasks,dates,rate,anchor,keyed,lag,latest)
                frozen["profiles"][key] = freeze
                active[key] = trace
                if one is None:
                    one = freeze
                check(one["actions"]==freeze["actions"] and one["arrivals"]==freeze["arrivals"],
                      "same selected transitions")
    return frozen,active
