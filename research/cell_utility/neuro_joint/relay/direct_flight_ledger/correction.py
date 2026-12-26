"""Post-replay diagnostic. Separate duplicate rewards from packet error."""
from ..direct_flight_cooperate.game import BITS,MASKS,graph,score
from .projection import sign


def corrected(records,fee):
    basis = {m:r for m,r in enumerate(records) if 1<=m.bit_count()<=2}
    cost = {m:r[1]+fee*r[2] for m,r in basis.items()}
    delta = {m:v-sum(cost[b] for b in BITS if m&b and b!=m) for m,v in cost.items()}
    predicted = []
    for m in MASKS:
        events = bill = 0
        for b in delta:
            if m&b==b:
                events |= basis[b][0]
                bill += delta[b]
        predicted.append(1000*events.bit_count()-bill)
    return predicted


def audit(cases,fee):
    wrong = total = peak = changed = reversed_sign = 0
    exact = [0]*8
    estimates = [0]*8
    for records in cases:
        approx = corrected(records,fee)
        actual = [score(r)[1]-fee*r[2] for r in records]
        for x,y in zip(actual,approx,strict=True):
            total += abs(x-y)
            peak = max(peak,abs(x-y))
            wrong += int(x!=y)
        a,b = graph(actual)["marginal"],graph(approx)["marginal"]
        for i,(x,y) in enumerate(zip(a,b,strict=True)):
            exact[i] += x
            estimates[i] += y
            changed += int(sign(x)!=sign(y))
            reversed_sign += int(x*y<0)
    return [wrong,total,peak,changed,reversed_sign,
            [[i,x,y] for i,(x,y) in enumerate(zip(exact,estimates,strict=True)) if sign(x)!=sign(y)]]


if __name__=="__main__":
    from .run import FIXED
    import json
    base = json.loads((FIXED/"results.json").read_bytes())
    for role in ("original","exchanged"):
        for start,end in ((0,1),(1,17)):
            for key in ("local","matched"):
                cases = [p["methods"][key]["records"] for p in base[role]["observed"]["panels"][start:end]]
                print(role,start,key,[audit(cases,c) for c in (0,8,32)])
