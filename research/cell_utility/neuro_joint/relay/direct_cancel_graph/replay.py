"""Independent sender tables and receiver-only pilot choices."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.task import account_split,acquire,reason
from ..direct_cancel_read.replay import sample,inspect
from ..direct_cancel_cells.model import classify,loss
from ..direct_cancel_value.replay import partition,panel,q
from .edges import (CELLS,FIXED,RULES,SINGLE,owner,validate_account,
                    summarize,exchange,predict,choose,profiles,charges)


PANELS = ("full","0","1")


def allowed(pair,name):
    return name=="full" or str(panel(pair[0]))!=name


def preparation(records,name):
    full,pilot = [{} for _ in CELLS],[{} for _ in CELLS]
    held = [[] for _ in CELLS]
    seen,early = {},{}
    events,accounts = Counter(),defaultdict(set)
    for u,case,values,y in records:
        c = owner(u)
        validate = validate_account(u)
        accounts["val" if validate else "pilot"].add(u)
        if validate and all(allowed(x,name) for x in values):
            held[c].append((case,y))
            accounts["val_active"].add(u)
        for pair,status in values.items():
            if not allowed(pair,name):
                continue
            check(seen.setdefault(pair,status)==status,"unchanged")
            full[c][pair] = status
            events["reads"] += 1
            if not validate:
                pilot[c][pair] = status
                early[pair] = status
                events["pilot_reads"] += 1
    check(not (accounts["val"]&accounts["pilot"]),"split")
    pilot_tables = list(map(summarize,pilot))
    scout,screen = exchange(pilot_tables,1)
    picks = [choose(scout[i],held[i]) for i in CELLS]
    # The outer data has not been accessed. Include the validation examples
    # in the final private count sets only after the incoming links are fixed.
    final_tables = list(map(summarize,full))
    received,deliver = exchange(final_tables,2)
    central = summarize(seen)
    occurrences = Counter(key for table in full for key in table)
    events.update(unique=len(seen),cell_unique=sum(occurrences.values()),shared=sum(v>1 for v in occurrences.values()),
                  pilot_unique=len(early),pilot_cell_unique=sum(map(len,pilot)),
                  pilot_accounts=len(accounts["pilot"]),validation_accounts=len(accounts["val"]),
                  active_validation=len(accounts["val_active"]))
    overlap = Counter()
    for examples in held:
        for case,label in examples:
            overlap["validation_tasks"] += 1
            n = sum(x in early for x in case.keys)
            overlap["none" if n==0 else "all" if n==len(case.keys) else "some"] += 1
    costs = charges(picks)
    edges = {}
    for rule in ("learned","optional","large"):
        senders = Counter((i-t[rule])%8 for i,t in enumerate(picks) if t[rule])
        edges[rule] = dict(by_sender=[senders[i] for i in CELLS],
                           different_ring=sum(t[rule]!=1 for t in picks),
                           different_large=sum(t[rule]!=t["large"] for t in picks))
    policy = [profiles(received[i],central,picks[i]) for i in CELLS]
    obj = dict(picks=picks,costs=costs,edges=edges,pilot=pilot_tables,trained=final_tables,central=central,
               labels=events,overlap=overlap,experiment_bytes=screen+deliver)
    return obj,policy,set(seen)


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
    for name in PANELS:
        plans[name],tables[name],known[name] = preparation(records,name)
        baseline = previous["tables"][name]
        check(len(known[name])==baseline["labels"],"central size")
        target = {k:tuple(baseline["counts"]["period"].get(k,(0,0,0))) for k in ("1","2","3")}
        check(plans[name]["central"]==target,"deduplicated parity")
    check(not known["0"]&known["1"] and known["0"]|known["1"]==known["full"],"isolation")
    return dict(details=len(records),status=reads,panels=plans),tables,known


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
            output[name] = {arm:predict(case,current[arm]) for arm in FIXED+SINGLE}
            costs[name] += len(output[name])
        costs["details"] += 1
        answers[k] = side,output
    h = sha256()
    for k in sorted(answers):
        side,output = answers[k]
        for name,rows in sorted(output.items()):
            h.update(encoded([side,name,*[str(t) for arm in FIXED+SINGLE for t in rows[arm]]])+b"\n")
    return dict(commitment=h.hexdigest(),calls=costs),answers


def tally(c,rows,y,active):
    c["tasks"] += 1
    for rule,p in rows.items():
        pred = classify(p)
        c[rule+"/loss"] += loss(p,y)
        c[rule+"/hits"] += int(pred==y)
        c[rule+"/false"] += int(pred=="confirm" and y!="confirm")
    for field in ("loss","hits","false"):
        random = sum(c[r+"/"+field] for r in SINGLE)/F(7)
        c["random/"+field] = random
        c["matched/"+field] = random if active else c["local/"+field]


def compare(deltas):
    return [sum(x<0 for x in deltas),sum(x==0 for x in deltas),sum(x>0 for x in deltas)]


def summarize_users(users):
    total = Counter()
    for row in users.values():
        total.update(row)
    n = total["tasks"]
    check(n>0,"empty")
    singles = [total[name+"/loss"] for name in SINGLE]
    best = singles.index(min(singles))+1
    out = {}
    for rule in RULES:
        delta = [row[rule+"/loss"]/row["tasks"] for row in users.values()]
        paired = {}
        for other in ("local","ring","random","matched","dense"):
            paired[other] = compare([r[rule+"/loss"]-r[other+"/loss"] for r in users.values()])
        out[rule] = dict(loss=q(total[rule+"/loss"]/n),macro=q(sum(delta)/len(delta)),
                         hits=q(F(total[rule+"/hits"])),false=q(F(total[rule+"/false"])),paired=paired)
    return dict(tasks=n,accounts=len(users),metrics=out,best_offset=best,oracle=q(min(singles)/n),
                single=[q(v/n) for v in singles]),total


def summarize_panel(groups,plans):
    merged = defaultdict(Counter)
    for users in groups.values():
        for u,row in users.items():
            merged[u].update(row)
    summary,allcounts = summarize_users(merged)
    parts = []
    total = Counter()
    differences = defaultdict(list)
    # Keep each training direction as a separate receiver but aggregate
    # users only once for the combined account-macro report.
    for name,c in [(name,c) for name in groups for c in CELLS]:
        subset = {u:row for u,row in groups[name].items() if owner(u)==c}
        if not subset:
            parts.append(dict(panel=name,cell=c,tasks=0))
            continue
        stat,values = summarize_users(subset)
        total.update(values)
        costs = [values[k+"/loss"] for k in SINGLE]
        total["oracle"] += min(costs)
        pick = plans[name]["picks"][c]
        compact = {k:v["loss"] for k,v in stat["metrics"].items()}
        parts.append(dict(panel=name,cell=c,tasks=stat["tasks"],accounts=stat["accounts"],
                          oracle=stat["oracle"],best=stat["best_offset"],loss=compact,
                          pilot=pick["learned"],regret=q((values["learned/loss"]-min(costs))/stat["tasks"])))
        for rule,other in (("learned","local"),("learned","ring"),("learned","random"),
                           ("learned","dense"),("optional","matched"),("optional","local")):
            differences[rule+"/"+other].append(values[rule+"/loss"]-values[other+"/loss"])
    check(all(total[k]==v for k,v in allcounts.items()),"additivity")
    summary.update(receivers=parts,comparisons={k:compare(v) for k,v in differences.items()},
                   receiver_oracle=q(total["oracle"]/summary["tasks"]))
    return summary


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
            active = bool(plans[name]["picks"][owner(u)]["optional"])
            tally(groups[name][u],rows,y,active)
            if side!="mixed" and name=="full":
                tally(matched[u],rows,y,active)
    panels = {"all":summarize_panel({"full":groups["full"]},plans),
              "matched":summarize_panel({"full":matched},plans),
              "unseen":summarize_panel({k:groups[k] for k in ("0","1")},plans)}
    for name in ("0","1"):
        panels["unseen"+name] = summarize_panel({name:groups[name]},plans)
    return dict(audit=audit,panels=panels)
