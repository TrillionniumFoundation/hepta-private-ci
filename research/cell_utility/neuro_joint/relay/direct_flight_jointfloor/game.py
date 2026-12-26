"""Exact two-criterion scoring under the hidden opportunity clock."""
from fractions import Fraction as F
from functools import lru_cache
from ..direct_flight.simulator import check
from ..direct_flight_uniform.solve import replay,baseline
from ..direct_flight_obscured.tree import alternatives
from .policy import action_trees,open_loop,compile_policy,sequence,PROPOSED,frame,recover


BOUND = F(5,12)
WEIGHTS = F(2,3),F(1,3)


def single(p):
    return min(1-F(7,4)*p,2*p-F(1,4))


def joint(common,reference,regret,gains):
    return min(common+min(gains),reference-max(regret))


@lru_cache(None)
def rates(profile):
    n,m,k,total,x = profile
    common = F(x,2)-11*m
    ref = min(baseline(profile[:4]).values())
    return common,ref,tuple(min(common,ref-F(sum(law)*(total-11*k),2*n))
                            for law in alternatives(n))


@lru_cache(None)
def vector(profile,policy):
    # Both objectives are the same income with different known offsets.
    r,g,_ = replay(profile[:4],False,policy)
    base,ref,offset = rates(profile)
    v = tuple(a+b for a,b in zip(offset,g,strict=True))
    check(min(v)==joint(base,ref,r,g),"joint reduction")
    return v


def evaluate(active,policies):
    floor = None
    for q in active:
        first,second = [vector(q,b) for b in policies]
        mark = min(2*a+b for a,b in zip(first,second,strict=True))/3
        floor = mark if floor is None else min(floor,mark)
    check(floor<=single(F(1,3))==BOUND,"old placement upper")
    return floor


def stats(best,all_values):
    return dict(best=best,examined=len(all_values),attain=all_values.count(BOUND),
                nonnegative=sum(v>=0 for v in all_values),strict=sum(v>0 for v in all_values),
                minimum=min(all_values),maximum=max(all_values),distinct=len(set(all_values)))


def schedules(active,reverse):
    data = []
    deterministic = []
    codes = {s:sequence(s) for s in range(64)}
    order = sorted(codes,reverse=reverse)
    for s in order:
        mark = min(min(vector(q,codes[s])) for q in active)
        check(mark<=single(s&1)<=F(-1,4),"deterministic upper")
        deterministic.append((mark,-s))
        if s&1:
            continue
        for z in order:
            if z&1:
                score = evaluate(active,(codes[s],codes[z]))
                data.append((score,-s,-z))
    value,a,b = max(data)
    _,pure = max(deterministic)
    fixed = stats(-pure,[v for v,_ in deterministic])
    pairs = stats((-a,-b),[v for v,_,_ in data])
    return dict(fixed=fixed,pairs=pairs)


def machines(active,n,reverse):
    data = []
    rows = list(action_trees(n))
    for machine in (rows[::-1] if reverse else rows):
        policy = tuple(compile_policy(machine,k) for k in (0,1))
        data.append((evaluate(active,policy),open_loop(machine),machine))
    winner = min(data,key=lambda t:(-t[0],not t[1],t[2]))
    all_rules = stats(winner[2],[v for v,_,_ in data])
    all_rules["independent"] = stats(None,[v for v,z,_ in data if z])
    return all_rules


def design(active,reverse):
    test = tuple(compile_policy(PROPOSED,k) for k in (0,1))
    check(test==(sequence(2),sequence(63)),"two schedules")
    found = evaluate(active,test)
    menus = {n:machines(active,n,reverse) for n in (2,3)}
    choices = [r["best"] for n,r in menus.items() if r["maximum"]==BOUND]
    candidate = choices[0] if choices else PROPOSED
    wire = frame(candidate)
    selected,reply = recover(wire)
    check(selected==candidate and reply==wire[:1],"receiver")
    codes = tuple(compile_policy(selected,k) for k in (0,1))
    return dict(proposed=found,schedules=schedules(active,reverse),machines=menus,chosen=selected,
                margin=evaluate(active,codes),definition=wire.hex(),ack=reply.hex(),
                cold=len(wire)+len(reply)),codes
