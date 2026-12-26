"""Independent evaluator over fixed choices. Never used to generate training features."""
from collections import Counter,defaultdict
from fractions import Fraction as F

from .ledger import r, check, RULES, SOURCES

OWN = "own"
ROUTES = (OWN,"pooled","others")
FIELDS = ("n","net","hit","extra","missing","proposed","nonempty")


def response(episodes,owners):
    """All trials incl. unsuccessful ones. Group fixed predictions by exact visible state."""
    cases = {name:r.cases(episodes[name],owners,False) for name in SOURCES}
    out = {}
    for src,rows in cases.items():
        by_state = defaultdict(lambda: [[0]*len(FIELDS) for _ in RULES])
        for t in rows:
            code,options = r.batch.options(t.context.observed)
            key = t.context.state(code)
            totals = by_state[t.task,key]
            for j,name in enumerate(RULES):
                pred = options[name]
                check(pred<=set(t.context.observed.roster))
                hit = int(bool(t.target) and t.target==pred)
                extra = len(pred-t.target)
                last = (1,hit-extra,hit,extra,len(t.target-pred),len(pred),int(bool(t.target)))
                for k,x in enumerate(last):
                    totals[j][k] += x
        grouped = defaultdict(lambda:defaultdict(list))
        for (task,key),stats in by_state.items():
            grouped[owners[task]][task].append((key,stats))
        check(set(grouped)==set(owners.values()))
        out[src] = grouped
    return out


def select(models,index,arm):
    bit = 1<<index
    choice = {OWN:bit,"pooled":7,"others":7^bit}
    return models[choice[arm]]


def account(tasks,model):
    all_counts = Counter()
    values = []
    for rows in tasks.values():
        totals = [0]*len(FIELDS)
        for key,options in rows:
            act = model.get(key,model.get(key.split(".")[0],"none"))
            for k,x in enumerate(options[RULES.index(act)]):
                totals[k] += x
        values.append(F(totals[1],totals[0]))
        all_counts.update(dict(zip(FIELDS,totals,strict=True)))
    return sum(values)/len(values),all_counts


def summarize(values,counts):
    avg = sum(values)/len(values)
    return dict(exact=str(avg),mean=float(avg),**counts)


def collect(data,ids,models,arm):
    pooled = {uid:F(0) for uid in ids}
    totals, source = Counter(),{}
    for index,name in enumerate(SOURCES):
        current,values = Counter(),[]
        for uid,bank in zip(ids,models,strict=True):
            v,count = account(data[name][uid],select(bank,index,arm))
            values.append(v)
            current.update(count)
            pooled[uid] += v/len(SOURCES)
        totals.update(current)
        source[name] = summarize(values,current)
    report = summarize(pooled.values(),totals)
    return dict(report,by_teacher=source),pooled
