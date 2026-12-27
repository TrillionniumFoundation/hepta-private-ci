"""Direct increments for complete serial orders, including repeated function names."""
from collections import Counter
from itertools import combinations
from time import process_time_ns

import teachers as teacher
from order_public import classify

NAMES = teacher.NAMES
METHODS = ("lex","memorize","transition","pair","conditional","peer_vote")
GROUPS = ("all","repeat","distinct","known","new","repeat_new","distinct_new")


def check(p):
    if not p:
        raise ValueError("order repetition check")


def source(folder,d):
    tags = sorted(teacher.prefix.ACTIONS[d][1:])
    check(len(tags)==len(set(tags)))
    train,test = [],[]
    study = teacher.prepare(folder,d)
    for n in NAMES:
        _,eps = teacher.load(folder,d,n)
        slots = {key:i for i in (0,2) for key in study.blocks[i]}
        pairs = {0:[],2:[]}
        for ep in eps:
            i = slots.get(teacher.prefix.task_root(d,ep["task_id"]))
            if i is None or ep["reward_info"]["reward"]!=1:
                continue
            k,_ = classify(ep)
            if k not in ("repeated","eligible"):
                continue
            groups = [m.get("tool_calls") or [] for m in ep["messages"] if m["role"]=="assistant"]
            check(all(len(g)<=1 for g in groups))
            seq = tuple(tags.index(c["name"]) for g in groups for c in g)
            check(len(seq)>=2 and (len(set(seq))<len(seq))==(k=="repeated"))
            pairs[i].append(seq)
        train.append(pairs[0])
        test.append(pairs[2])
    return train,test,len(tags)


def ask(seq):
    return tuple(sorted(seq))


def steps(seq):
    left = ask(seq)
    previous = -1
    for y in seq:
        yield left,previous,y
        left = remove(left,y)
        previous = y


def remove(left,x):
    i = left.index(x)
    return left[:i]+left[i+1:]


def fit(bank,methods=("conditional",)):
    c = Counter()
    for s in bank:
        if "memorize" in methods:
            c["path",ask(s),s] += 1
        if "pair" in methods:
            for a,b in combinations(s,2):
                if a!=b:
                    c["before",a,b] += 1
        if "conditional" in methods:
            for left,p,y in steps(s):
                c[left,p,y] += 1
                c[left,None,y] += 1
                c[None,p,y] += 1
                c[None,None,y] += 1
        elif "transition" in methods:
            for p,y in zip((-1,*s),s):
                c[None,p,y] += 1
    return c


def choose(left,prev,model,method):
    options = sorted(set(left))
    if method=="peer_vote":
        votes = Counter(choose(left,prev,part,"conditional") for part in model)
        return min(options,key=lambda j:(-votes[j],j))
    if method=="pair":
        scores = [sum(model["before",a,b]-model["before",b,a] for b in left) for a in options]
        return options[scores.index(max(scores))]
    if method=="transition":
        return min(options,key=lambda j:(-model[None,prev,j],j))
    check(method=="conditional")
    for g,h in ((left,prev),(left,None),(None,prev),(None,None)):
        scores = [model[g,h,a] for a in options]
        if max(scores):
            return options[scores.index(max(scores))]
    return options[0]


def generate(left,model,method):
    if method=="lex":
        return left
    if method=="memorize":
        return model.get(left,left)
    prefix = []
    p = -1
    while left:
        p = choose(left,p,model,method)
        prefix.append(p)
        left = remove(left,p)
    return tuple(prefix)


def memory(bank):
    c = Counter(bank)
    order = sorted(c,key=lambda seq:(-c[seq],seq))
    ans = {}
    for s in order:
        ans.setdefault(ask(s),s)
    return ans


def score(test,outputs,known):
    result = {k:[0]*5 for k in GROUPS}
    for gold,pred in zip(test,outputs,strict=True):
        q = ask(gold)
        check(q==ask(pred) and len(q)>1)
        kind = "distinct" if len(q)==len(set(q)) else "repeat"
        mode = "known" if q in known else "new"
        length = next((i for i,(x,y) in enumerate(zip(gold,pred)) if x!=y),len(gold))
        for key in ("all",kind,mode)+((kind+"_new",) if mode=="new" else ()):
            for i,z in enumerate((1,gold==pred,length>0,length,len(gold))):
                result[key][i] += z
    return result


def evaluate(banks,test):
    memory_keys = {ask(s) for rows in banks for s in rows}
    requests = [ask(s) for s in test]
    measures = {}
    clocks = {}
    for k in METHODS:
        start = process_time_ns()
        if k=="peer_vote":
            model = [fit(rows) for rows in banks]
        elif k=="memorize":
            model = memory(s for rows in banks for s in rows)
        elif k=="lex":
            model = None
        else:
            model = fit((s for rows in banks for s in rows),(k,))
        ready = process_time_ns()
        generated = [generate(q,model,k) for q in requests]
        clocks[k] = [ready-start,process_time_ns()-ready]
        measures[k] = score(test,generated,memory_keys)
    return measures,clocks


def subsets(train,held,test):
    idx = tuple(i for i in range(4) if i!=held)
    bases = {i:fit(train[i]) for i in idx}
    entries = {}
    for size in (1,2,3):
        for ids in combinations(idx,size):
            total = sum((bases[i] for i in ids),Counter())
            bank = [s for i in ids for s in train[i]]
            check(total==fit(bank))
            for j in ids:
                rest = total.copy()
                rest.subtract(bases[j])
                check(min(rest.values(),default=0)>=0)
                check(+rest==fit(s for i in ids if i!=j for s in train[i]))
            generated = [generate(ask(s),total,"conditional") for s in test]
            entries["".join(map(str,ids))] = [*score(test,generated,set())["all"],len(total)]
    return entries
