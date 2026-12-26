"""Replay held histories and account the chosen synchronization protocol."""
from fractions import Fraction as F
from ..direct_flight.simulator import check
from .game import partition,scenarios,solve,symbol,UNIT,N,mix,dot,subtract
from .wire import frame,receive,confirm,agreed,announce

METHODS = ("robust","independent","persistent","uniform","double")
FIELDS = ("gain","attempts","failures","negative","savings","replies","acks","write_fee","missed","missed_positive_gain")
SYNC = ("notice","new_writes","fresh","bank","policies","paths")


def evaluate(samples,route,clock):
    weights = [[0]*N for _ in FIELDS]
    for rows,bits,m in samples:
        history = ()
        prev = 0
        skipped = []
        for j,(t,size,reply,gross) in enumerate(rows):
            history += (symbol(t,size,reply,prev,clock),)
            yes = size==6 if route is None else history in route
            prev = 0
            if not yes:
                skipped.append(j)
                continue
            z = bits[j]
            prev = z+1
            change = z*gross-reply-9
            for item,x in enumerate((change,1,1-z,int(change<0),z*gross,reply,1,8)):
                for law,c in enumerate(m):
                    weights[item][law] += x*c
        # Only the evaluator can see returns on unattempted windows.
        for j in skipped:
            potential = max(0,bits[j]*rows[j][3]-rows[j][2]-9)
            for law,c in enumerate(m):
                weights[8][law] += (potential>0)*c
                weights[9][law] += potential*c
    for gain,a,f,loss,saved,reply,ack,fee,miss,missed in zip(*weights,strict=True):
        check(gain==saved-reply-ack-fee and f<=loss<=a and a==ack,"billed")
    return [tuple(F(x,UNIT) for x in row) for row in weights]


def apply(support,samples,clock,sequence):
    n = len(support)
    entries = []
    price = [0]*len(SYNC)
    for i,(q,route,g) in enumerate(support):
        tx = announce(i,n)
        check(agreed(tx,tx,n)==i,"selected")
        price[0] += 2*len(tx)*q
        price[1] += 18*len(tx)*q
        if route is not None:
            payload = frame(route,clock,sequence+i)
            copy,ack = receive(payload,clock,sequence+i)
            confirm(sequence+i,ack)
            check(route==copy,"bank matched")
            price[2] += q*(len(payload)+len(ack))
            price[3] += len(payload)+len(ack)
            price[4] += 1
            price[5] += len(copy)
            route = set(copy)
        entries.append(evaluate(samples,route,clock))
    weights = [u[0] for u in support]
    check(sum(weights)==1,"lottery")
    return [mix(row,weights) for row in zip(*entries,strict=True)],price


def audit(train,test,clock,cut,number,in_sample=False):
    population = [x for rows in train for x in scenarios(rows,cut)]
    test_cases = [x for rows in test for x in scenarios(rows,cut)]
    tree = partition(population,clock)
    optimal,law,value,bank,solo,equal,cuts = solve(tree)
    groups = (bank,[(F(1),solo[0][1],solo[0][0])],[(F(1),solo[1][1],solo[1][0])],
              [(F(1),equal[1],equal[0])],[(F(1),None,None)])
    rows = {}
    for key,support in zip(METHODS,groups,strict=True):
        score,sync = apply(support,test_cases,clock,4*number+1)
        if key!="double":
            expected = mix([g for q,path,g in support],[q for q,path,g in support])
            if in_sample:
                check(all(v*UNIT==x for v,x in zip(score[0],expected,strict=True)),"decoded replay")
        if in_sample:
            check(max(subtract(optimal,[x*UNIT for x in score[0]]))>=value,"lower bound")
        rows[key] = [*score,sync]
    if not in_sample:
        return rows
    # Restrict this certificate to training data. The action bank is sent
    # verbatim below so a reader can replay the upper bound independently.
    certificate = dict(opt=[F(x,UNIT) for x in optimal],law=law,regret=F(value,UNIT),cuts=cuts,
        support=[dict(probability=q,route=frame(path,clock,4*number+i+1).hex(),
                      gain=[F(v,UNIT) for v in g]) for i,(q,path,g) in enumerate(bank)])
    return rows,certificate


def combine(results):
    return {k:[tuple(map(sum,zip(*r,strict=True))) for r in zip(*(x[k] for x in results),strict=True)]
            for k in METHODS}


def save(x):
    if isinstance(x,F):
        return str(x) if x.denominator>1 else x.numerator
    if isinstance(x,(list,tuple)):
        return [save(y) for y in x]
    if isinstance(x,dict):
        return {k:save(v) for k,v in x.items()}
    return x
