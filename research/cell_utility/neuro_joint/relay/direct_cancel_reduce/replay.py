"""Independent sender tables and receiver-only pilot choices."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from time import perf_counter_ns
from hashlib import sha256
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.task import account_split,acquire,reason
from ..direct_cancel_read.replay import sample,inspect
from ..direct_cancel_cells.model import classify,loss
from ..direct_cancel_value.replay import partition,q
from ..direct_cancel_graph.edges import CELLS,owner,validate_account,summarize,predict
from ..direct_cancel_graph.replay import allowed,compare,PANELS
from .tree import reduce_tables,grid,tune,RULES,STYLES,WEIGHTS


def preparation(records,name,baseline,cost):
    full,pilot = [{} for _ in CELLS],[{} for _ in CELLS]
    held = [[] for _ in CELLS]
    for u,case,values,y in records:
        c = owner(u)
        validate = validate_account(u)
        if validate and all(allowed(x,name) for x in values):
            held[c].append((case,y))
        for pair,status in values.items():
            if allowed(pair,name):
                check(full[c].setdefault(pair,status)==status,"stable")
                if not validate:
                    pilot[c][pair] = status
    pilot_tables = list(map(summarize,pilot))
    final_tables = list(map(summarize,full))
    check(encoded(pilot_tables)==encoded(baseline["pilot"]) and
          encoded(final_tables)==encoded(baseline["trained"]),"fixed inputs")
    check([len(x) for x in held]==[v["n"] for v in baseline["picks"]],"validation criteria")
    reports = {}
    for phase,rows in enumerate((pilot_tables,final_tables),1):
        start = perf_counter_ns()
        roots = [reduce_tables(rows,c,phase) for c in CELLS]
        cost["all_rotations_ns"] += perf_counter_ns()-start
        check(all(views==roots[0][0] for views,r in roots),"root invariant")
        reports[str(phase)] = [r for views,r in roots]
        view = roots[0][0]
        if phase==1:
            start = perf_counter_ns()
            selected = [tune(rows[i],view[i],held[i]) for i in CELLS]
            cost["tuning_ns"] += perf_counter_ns()-start
        else:
            policies = []
            for i in CELLS:
                tables = grid(rows[i],view[i])
                for style in STYLES:
                    picked = selected[i][style]["weight"]
                    tables[style] = tables[style+"/"+picked]
                policies.append(tables)
    return dict(reports=reports,selected=selected),policies,set().union(*(set(t) for t in full))


def fit(fx,reverse,previous):
    train,_ = account_split(fx.accounts)
    records = []
    reads = 0
    for k,u in sample(fx,train,reverse):
        why,case,problem,values,label = inspect(fx,u,k)
        check(not problem,"reference")
        records.append((u,case,values,label))
        reads += len(values)
    check(previous["details"]==len(records) and previous["status"]==reads,"old training")
    plans,tables,known = {},{},{}
    cost = Counter()
    for name in PANELS:
        plans[name],tables[name],known[name] = preparation(records,name,previous["panels"][name],cost)
    check(not known["0"]&known["1"] and known["0"]|known["1"]==known["full"],"isolation")
    return dict(details=len(records),status=reads,panels=plans),tables,known,cost


def select(fx,reverse,tables):
    _,held = account_split(fx.accounts)
    answers,costs = {},Counter()
    for k,u in sample(fx,held,reverse):
        case,problem = acquire(fx.tools,u,k,reason(k))
        check(not problem,"task")
        side = partition(case.keys)
        output = {}
        for name in ("full",) if side=="mixed" else ("full",side):
            current = tables[name][owner(u)]
            output[name] = {arm:predict(case,current[arm]) for arm in RULES}
            costs[name] += len(output[name])
        costs["details"] += 1
        answers[k] = side,output
    h = sha256()
    for k in sorted(answers):
        side,output = answers[k]
        for name,rows in sorted(output.items()):
            h.update(encoded([side,name,*[str(t) for arm in RULES for t in rows[arm]]])+b"\n")
    return dict(commitment=h.hexdigest(),calls=costs),answers


def tally(c,rows,y):
    c["tasks"] += 1
    for rule,p in rows.items():
        pred = classify(p)
        c[rule+"/loss"] += loss(p,y)
        c[rule+"/hits"] += int(pred==y)
        c[rule+"/false"] += int(pred=="confirm" and y!="confirm")


def summarize_panel(groups,plans):
    merged = defaultdict(Counter)
    for users in groups.values():
        for u,row in users.items():
            merged[u].update(row)
    totals = Counter()
    for row in merged.values():
        totals.update(row)
    n = totals["tasks"]
    out = {}
    for rule in RULES:
        losses = [row[rule+"/loss"]/row["tasks"] for row in merged.values()]
        pairs = {}
        for control in ("raw/0","raw/1","local8"):
            pairs[control] = compare([row[rule+"/loss"]-row[control+"/loss"] for row in merged.values()])
        out[rule] = dict(loss=q(totals[rule+"/loss"]/n),macro=q(sum(losses)/len(losses)),
                         hits=totals[rule+"/hits"],false=totals[rule+"/false"],pairs=pairs)
    parts = []
    differences = defaultdict(list)
    oracle = Counter()
    for name,c in [(name,c) for name in groups for c in CELLS]:
        subset = {u:row for u,row in groups[name].items() if owner(u)==c}
        if not subset:
            parts.append(dict(panel=name,cell=c,tasks=0))
            continue
        counts = Counter()
        for row in subset.values():
            counts.update(row)
        info = {}
        for style in STYLES:
            values = [counts[f"{style}/{w}/loss"] for w in WEIGHTS]
            best = min(values)
            oracle[style] += best
            actual = counts[style+"/loss"]
            pick = plans[name]["selected"][c][style]["weight"]
            check(actual==counts[f"{style}/{pick}/loss"],"selected")
            info[style] = dict(learned=pick,hindsight=str(WEIGHTS[values.index(best)]),
                               gap=q((actual-best)/counts["tasks"]),loss=q(actual/counts["tasks"]))
            for control in dict.fromkeys(("raw/0","raw/1","local8",style+"/1")):
                differences[style+"/"+control].append(actual-counts[control+"/loss"])
        parts.append(dict(panel=name,cell=c,tasks=counts["tasks"],choices=info))
    return dict(accounts=len(merged),tasks=n,receivers=parts,metrics=out,
                comparisons={k:compare(v) for k,v in differences.items()},
                oracle={k:q(v/n) for k,v in oracle.items()})


def score(fx,reverse,known,training,answers):
    _,held = account_split(fx.accounts)
    groups = {k:defaultdict(Counter) for k in PANELS}
    matched = defaultdict(Counter)
    numbers = {k:{num for num,day in keys} for k,keys in known.items()}
    plans = training["panels"]
    audit = Counter()
    for k,u in sample(fx,held,reverse):
        why,case,error,values,y = inspect(fx,u,k)
        side,output = answers[k]
        check(not error and partition(case.keys)==side,"audit")
        audit["details"] += 1
        audit["status"] += len(values)
        audit[side] += 1
        overlap = sum(key in known["full"] for key in values)
        audit["none" if not overlap else "all" if overlap==len(values) else "some"] += 1
        for name,rows in output.items():
            if name!="full":
                check(not numbers[name]&{x for x,day in values},"excluded numbers")
            tally(groups[name][u],rows,y)
            if side!="mixed" and name=="full":
                tally(matched[u],rows,y)
    panels = {"all":summarize_panel({"full":groups["full"]},plans),
              "matched":summarize_panel({"full":matched},plans),
              "unseen":summarize_panel({k:groups[k] for k in ("0","1")},plans)}
    for name in ("0","1"):
        panels["unseen"+name] = summarize_panel({name:groups[name]},plans)
    return dict(audit=audit,panels=panels)
