from datetime import timedelta
from fractions import Fraction as F
from heapq import heappush,heappop
from prefix import root
from ..direct_repeated.study import check,bit,ranking,IDS
from ..direct_queue.replay import usec
from ..direct_queue.state import announce,confirm,receive
from ..direct_needed_bits.certificate import forced,bounds,beats


def next_bit(prior,items,known):
    # Largest removable interval on a teacher still able to win.
    lo,hi = bounds(prior,items,known)
    rival = ranking(lo)[0]
    involved = {i for i in IDS if i==rival or beats(i,hi[i],rival,lo[rival])}
    mass = [1]*3
    for _,i,w in items:
        mass[i] += w
    return max((F(w,mass[i]),hi[i]-lo[i],-seq,seq)
               for seq,i,w in items if seq not in known and i in involved)[-1]


def play(tasks,dates,prior,keyed,lag,anchor):
    heap,context,actions,purchases,seen = [],[],[],[],[]
    known = {}
    remaining = 5
    for j,(now,k,t,start,end) in enumerate(dates):
        while heap and heap[0][0]<=now:
            _,seq = heappop(heap)
            seen.append(seq)
        items = [(s,actions[s][2],1+int(keyed and actions[s][0]==k)) for s in seen]
        context.append((remaining,items))
        action = forced(prior,items,known,remaining,anchor)
        while action is None:
            target = next_bit(prior,items,known)
            key,trial,i = actions[target][:3]
            raw = announce(target,i)
            answer = confirm(raw,bit(tasks[key][i][trial]))
            check(target<j and target not in known,"fresh query")
            known[target] = receive(raw,answer)
            purchases.append((j,target,known[target]))
            action = forced(prior,items,known,remaining,anchor)
        actions.append((k,t,action,usec(start[action]-now),usec(end[action]-start[action])))
        remaining -= int(action!=anchor)
        check(remaining>=0,"override")
        if lag is not None:
            heappush(heap,(end[action]+timedelta(seconds=lag),j))
    return dict(actions=root(actions),arrivals=root(context),purchases=root(purchases),
                queried=len(known)),(actions,context,purchases)
