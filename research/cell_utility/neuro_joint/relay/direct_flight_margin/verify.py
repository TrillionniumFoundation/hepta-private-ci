from fractions import Fraction as F
from ..direct_flight.simulator import check
from ..direct_flight_inherit.history import buy,update
from .codec import (width,pack,receive,confirm,step,margin,counts,reached,partition,quotient,scan)


def must_fail(fn,*args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError("accepted bad field")


def exercise(count,exhaustive=False):
    k = width(count)
    for index in range(count):
        for level in range(2):
            sent = pack(index,level,count)
            state,bit = receive(sent,count)
            echo = pack(state,bit,count)
            confirm(sent,echo)
            check(index==state and bit==level,"round trip")
    # The decoder compares directly with 2*count after width checking.
    # Exercise both endpoints of any unused suffix. Small fields and
    # selected two-byte boundaries are additionally fully enumerated.
    last = 1<<(8*k)
    if 2*count<last:
        probes = range(2*count,last) if k==1 or exhaustive else (2*count,last-1)
        for q in probes:
            must_fail(receive,q.to_bytes(k,"big"),count)
    sent = pack(0,1,count)
    must_fail(receive,sent[:-1],count)
    must_fail(receive,sent+bytes(1),count)
    must_fail(confirm,sent,sent[:-1])
    must_fail(confirm,sent,pack(0,0,count))
    must_fail(pack,count,0,count)
    return 2*count


def stage(j,r,following):
    groups = quotient(j,r,following)
    states = list(counts(j))
    check({margin(*state) for state in states}==set(reached(j)),"count coverage")
    # Construct an independent output table from representatives. A
    # self-sufficient incoming scheduler has a class, no sender counts.
    representatives = {}
    for m,group in groups.items():
        representatives.setdefault(group,m)
    receiver = {}
    for group,m in representatives.items():
        receiver[group] = (m>0,tuple(following[step(m,z)] for z in range(3)))
    transitions = 0
    for s,f in states:
        m = margin(s,f)
        state = s+f,s,F(3+s,4+s+f)
        active = buy("edit",state)
        index = groups[m]
        for e in range(2):
            wire = pack(index,e,len(representatives))
            x,flag = receive(wire,len(representatives))
            confirm(wire,pack(x,flag,len(representatives)))
            decision,dest = receiver[x]
            check(active==decision and (active and e)==(decision and flag),"action")
            for z in range(3):
                sent = active and e and z!=2
                if sent:
                    n,a,q = update("bp",state,z)
                    check((n,a)==(s+f+1,s+z),"posterior")
                    exact = margin(a,n-a)
                else:
                    exact = m
                check(dest[z if sent else 2]==following[exact],"transition")
                transitions += 1
    return groups,transitions


def account(line):
    sizes = list(map(width,line))
    # Two directions even when the only payload is the spending bit.
    return dict(maximum=max(line),peak=line.index(max(line)),opening=2*sum(sizes),
                extra=2*(sum(sizes)-len(line)),wide=sum(x>1 for x in sizes))


def certify(h):
    table = scan(h)
    after = {m:0 for m in reached(h)}
    transitions = 0
    for j in range(h-1,-1,-1):
        after,n = stage(j,h-j,after)
        transitions += n
    checked = {n for line in table.values() for n in line}
    largest = max(checked)
    valid = sum(exercise(n,n==largest) for n in sorted(checked))
    return dict(transitions=transitions,distinct_width_parameters=len(checked),
                valid=valid,coverage=table,charges={k:account(v) for k,v in table.items()})


def counterexample():
    # Two prefixes with one session left. Extending for three extra
    # sessions reveals a formerly immaterial disagreement.
    finite = partition(1,1)
    a,b = 1,5
    check(finite[a]==finite[b],"current decision only")
    trail = [[a,b]]
    for z in (1,1,0):
        a,b = step(a,z),step(b,z)
        trail.append([a,b])
    check(not a and b,"longer rollout")
    # The exact same frame may mean different states at different stages.
    first,second = partition(0,2),partition(1,1)
    frame = pack(first[1],1,len(set(first.values())))
    i,level = receive(frame,len(set(second.values())))
    confirm(frame,pack(i,level,len(set(second.values()))))
    check(second[0]==i and second[5]!=i,"public ordinal")
    return dict(extension=trail,mismatched_stage=frame.hex())
