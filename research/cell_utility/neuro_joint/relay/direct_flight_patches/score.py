"""Replay the exact same opportunities after a patch choice."""
from fractions import Fraction as F
from ..direct_flight.simulator import check,digest
from ..direct_flight_regret.game import UNIT,LAWS,PRIORS,scenarios,partition,symbol,best
from .bounds import frontier,candidates,choose
from .wire import decision,install,transmit,receive

FIELDS = ("gain","attempts","failures","missed","lost","saved")
FEES = ("free","fresh","1","16","256")
NAMES = ("double","continue")+tuple(o+"-"+t+"-"+str(w) for o in ("regret","margin")
        for t in FEES for w in ((0,) if t=="free" else (0,16)))


def replay(samples,clock,path):
    metrics = [[0]*len(LAWS) for _ in FIELDS]
    always = path is None
    edits = set(path or ())
    for rows,bits,m in samples:
        prev,permit = 0,False
        history = ()
        missed = []
        for j,(t,size,reply,gross) in enumerate(rows):
            history += (symbol(t,size,reply,prev,clock),)
            yes = (size==6 or permit) if always else decision(history,edits)
            prev = 0
            if not yes:
                missed.append(j)
                continue
            z = bits[j]
            prev,permit = 1+z,bool(z)
            saved = gross*z
            for k,w in enumerate(m):
                metrics[0][k] += (saved-reply-9)*w
                metrics[1][k] += w
                metrics[2][k] += (1-z)*w
                metrics[5][k] += saved*w
        for j in missed:
            potential = max(0,bits[j]*rows[j][3]-11)
            for k,w in enumerate(m):
                metrics[3][k] += (potential>0)*w
                metrics[4][k] += potential*w
    check(all(g==s-11*a for g,a,s in zip(metrics[0],metrics[1],metrics[5])),"charged")
    return tuple(tuple(row) for row in metrics)


def fit(rows,clock,cut):
    history = [w for tape in rows for w in scenarios(tape,cut)]
    tree = partition(history,clock)
    optimum = tuple(best(tree,prior)[0][i] for i,prior in enumerate(PRIORS))
    dual = replay(history,clock,())[0]
    counter = [0,0]
    choices = candidates(frontier(tree,clock,counter),optimum,dual,clock)
    counter.append(len(choices))
    actions = {"double":(),"continue":None}
    potentials = {():dual}
    for name in NAMES[2:]:
        target,term,new = name.split("-")
        price = {"free":0,"fresh":len(rows)}.get(term)
        if price is None:
            price = F(1,int(term))
        g,cost,path,regret,increment = choose(choices,price,int(new),target)
        actions[name] = path
        potentials[path] = g
    for path,g in potentials.items():
        check(replay(history,clock,path)[0]==g,"optimal replay")
    check(set(actions)==set(NAMES),"coverage")
    return actions,counter,optimum


def score(rows,train,clock,cut):
    # Maintain an actual recipient copy and account for switching
    # away from old edits even when the new table is empty.
    marks = {k:[] for k in NAMES}
    counters = []
    optima = []
    tally = {}
    histories = []
    for i,(observations,testing) in enumerate(zip(train,rows,strict=True)):
        if id(observations) not in tally:
            tally[id(observations)] = fit(observations,clock,cut)
        actions,record,opt = tally[id(observations)]
        counters.append(record)
        optima.append(opt)
        sample = [case for target in testing for case in scenarios(target,cut)]
        distinct = {}
        for name,action in actions.items():
            if action not in distinct:
                if action:
                    data = transmit(action,clock,i+1)
                    copy,receipt = receive(data,clock,i+1)
                    check(copy==action and receipt==(i+1).to_bytes(2,"big"),"individual")
                else:
                    copy = action
                distinct[action] = replay(sample,clock,copy)
            marks[name].append(distinct[action])
        histories.append(actions)
    packed = {}
    unique = []
    for name in NAMES:
        paths = [a[name] for a in histories]
        index = tuple(paths)
        if index in unique:
            packed[name] = unique.index(index)
            continue
        packed[name] = len(unique)
        unique.append(index)
    vectors = []
    for index in unique:
        name = next(k for k in NAMES if packed[k]==len(vectors))
        exposed = tuple(tuple(F(sum(v),UNIT) for v in zip(*cols,strict=True))
                        for cols in zip(*marks[name],strict=True))
        fresh = reused = installs = reloads = changes = 0
        prior = ()
        records = []
        for i,edits in enumerate(index):
            if edits is None:
                continue
            if edits:
                fresh += install(edits,clock,i+1)
                installs += 1
            if edits!=prior:
                price = install(edits,clock,changes+1)
                changes += 1
                reused += price
                reloads += int(not edits)
                prior = edits
                records.append((i,transmit(edits,clock,changes).hex()))
        vectors.append(dict(values=exposed,setup=[fresh,installs,reused,changes,reloads],
                            payload=records if len(index)==1 else digest(records)))
    return dict(frontiers=counters,ids=packed,vectors=vectors,
                upper=[F(v,UNIT) for v in optima[0]] if len(rows)==1 else None)
