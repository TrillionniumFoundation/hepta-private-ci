from fractions import Fraction as F
from itertools import product
from prefix import root
from ..direct_repeated.study import check
from ..direct_poll_edge.bridge import placement,feed,summarize,DELAYS
from ..direct_poll_edge.series import hull,slopes,optimum,pair,prepare
from ..direct_poll_slot.slot import capacity,price,projected,code,deterministic


SLOT = 8
WEAK = tuple(F(v,132) for v in (66,66,67))


def pooled(train,held):
    keys = sorted(train)
    check(len(keys)==33 and len(held)==17 and not set(keys)&set(held),"panel sizes")
    by_key = lambda rows,selected:{k:rows[k] for k in selected}
    original = tuple(by_key(held,sorted(held)[i::2]) for i in (1,0))
    a,b,c,d = [by_key(train,keys[i::4]) for i in range(4)]
    return dict(original=original,first=(b,a),second=(d,c))


def branch(with_source,counts,profiles,deliver,reverse):
    inputs = []
    for x,(w,tape) in zip(counts,profiles,strict=True):
        stream = tuple(code("both",row) for row in x) if with_source else (b"\x00",)
        inputs.append((w,feed(stream,tape,deliver)))
    return hull(inputs[::-1] if reverse else inputs)[0]


def verify_order(x,y):
    for p in [F(0),*slopes(x),*slopes(y)]:
        check(optimum(x,p)<=optimum(y,p),"refinement")


def independent(a,b,reverse):
    cases = [(w*v,s,d) for (w,s),(v,d) in product(a["grid"],b["grid"])]
    receiver = [(w,d) for w,s,d in cases]
    counts = [summarize(s,len(a["times"]))[0] for w,s,d in cases]
    local = hull(receiver)[0]
    factor = sum(w for w,s in a["grid"])
    check(local==[(factor*x,factor*y) for x,y in hull(b["grid"])[0]],"same marginal")
    checks = 0
    for delay in DELAYS:
        delivery = placement(a["times"],b["times"],delay)
        target = [int(m>SLOT) for m in delivery]
        check(branch(True,counts,receiver,delivery,reverse)==local,"independent full")
        check(projected(receiver,counts,target,"return",SLOT,reverse)[0]==local,"independent byte")
        checks += 2
    return dict(cases=len(cases),measure=sum(w for w,s,d in cases),hull=local,equalities=checks)


def together(a,b,mode,reverse):
    records = pair(a,b,mode)
    total = sum(w for w,s,d in records)
    receiver = [(w,d) for w,s,d in records]
    local = hull(receiver[::-1] if reverse else receiver)[0]
    counts = []
    gain = bill = 0
    for w,tape,d in records:
        x,(g,wire,rounds,last) = summarize(tape,len(a["times"]))
        counts.append(x)
        gain += w*g
        bill += w*(wire+rounds)
    output = dict(cases=len(records),measure=total,local=local,transcript=root(counts),
                  source_gain=F(gain,total),source_cost=F(bill,total),delays={})
    for delay in (DELAYS[::-1] if reverse else DELAYS):
        delivery = placement(a["times"],b["times"],delay)
        target = [int(m>SLOT) for m in delivery]
        full = branch(True,counts,receiver,delivery,reverse)
        check(branch(False,counts,receiver,target,reverse)==local,"constant byte")
        verify_order(local,full)
        rows = output["delays"][delay] = dict(full=full,ceiling=capacity(full,local,total),
            first_receiver=target.index(1)+1 if 1 in target else None,
            limit=price(full,local,total,(gain,bill)))
        for field in ("return","poll"):
            h,cardinality = projected(receiver,counts,target,field,SLOT,reverse)
            verify_order(local,h)
            verify_order(h,full)
            rows[field] = dict(distinct=cardinality,hull=h,ceiling=capacity(h,local,total),
                                fee=price(h,local,total,(gain,bill)))
    return output


def study(groups,prior,reverse):
    a,b = [prepare(g,prior) for g in groups]
    information = deterministic((a["continuous"],a["grid"]),len(a["times"]))
    return dict(keys=[root(sorted(g)) for g in groups],sizes=list(map(len,groups)),rates=prior,
                observations=information,independent=independent(a,b,reverse),
                grid=together(a,b,"grid",reverse),continuous=together(a,b,"continuous",reverse))
