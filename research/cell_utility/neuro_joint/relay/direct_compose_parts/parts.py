from collections import Counter,defaultdict
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import combinations
from hashlib import sha256
from pathlib import Path
import json
from prefix import PINS,root,task_root,split
from ..direct_repeated.study import check,TEACHERS


@dataclass(frozen=True)
class Observation:
    db: bool
    facts: tuple
    success: bool
    reasons: tuple
    task: str
    initial: str
    prompt: str
    requirements: str
    user: tuple
    seed: object


def extract(task,e):
    reward = e["reward_info"]
    spec = task.get("evaluation_criteria") or {}
    basis = tuple(sorted(reward.get("reward_basis") or ()))
    facts = list(spec.get("communicate_info") or [])
    observed = [m.get("content","").lower().replace(",","") for m in e["messages"]
                if m["role"]=="assistant" and isinstance(m.get("content"),str)]
    mask = tuple(any(word.lower() in message for message in observed) for word in facts)
    reports = reward.get("communicate_checks") or []
    breakdown = reward.get("reward_breakdown") or {}
    db = reward.get("db_check") or {}
    d = db.get("db_match")
    valid = reward.get("reward")
    reasons = []
    if basis!=("COMMUNICATE","DB"):
        reasons.append("basis")
    if [x.get("info") for x in reports]!=facts:
        reasons.append("inventory")
    if tuple(x.get("met") for x in reports)!=mask:
        reasons.append("fact_match")
    if type(d) is not bool or db.get("db_reward")!=d or breakdown.get("DB")!=d:
        reasons.append("state")
    if breakdown.get("COMMUNICATE")!=all(mask):
        reasons.append("communication")
    if valid not in (0,1) or valid!=int(bool(d) and all(mask)):
        reasons.append("reward")
    users = tuple(root(m.get("content")) for m in e["messages"] if m["role"]=="user"
                  and isinstance(m.get("content"),str) and m["content"]!="")
    return Observation(bool(d),mask,valid==1,tuple(reasons),root(task),root(task.get("initial_state")),
        root(task.get("user_scenario")),root(facts),users,e.get("seed")),basis


def read_domain(archive,domain,reverse):
    store = {}
    summary = {}
    config = []
    for teacher in (TEACHERS[::-1] if reverse else TEACHERS):
        name, = [f for f in PINS if f.startswith(teacher+"-") and f"_{domain}_" in f]
        path = Path(archive)/name
        check(path.stat().st_size<=32*1024**2,"size")
        raw = path.read_bytes()
        check(sha256(raw).hexdigest()==PINS[name],"pinned simulations")
        blob = json.loads(raw)
        cfg = blob["info"]
        config.append((root(cfg["environment_info"]),root(cfg["user_info"]),
                       cfg["git_commit"],cfg["seed"]))
        tasks = {t["id"]:t for t in blob["tasks"]}
        trials = {}
        basis,errors = Counter(),Counter()
        sub = summary[teacher] = dict(messages=0,users=0,seeded=0,facts=0,
                                    states=0,scored=0,success=0,with_facts=0)
        for e in blob["simulations"]:
            key = task_root(domain,e["task_id"])
            tid = e["trial"]
            check((key,tid) not in trials and tid in range(4),"trial key")
            v,kind = extract(tasks[e["task_id"]],e)
            trials[key,tid] = v
            basis["/".join(kind)] += 1
            errors.update(v.reasons)
            sub["messages"] += len(e["messages"])
            sub["users"] += bool(v.user)
            sub["seeded"] += v.seed is not None
            sub["facts"] += len(v.facts)
            sub["with_facts"] += bool(v.facts)
            sub["states"] += v.db
            sub["scored"] += not v.reasons
            sub["success"] += v.success
        sub.update(cases=len(trials),basis=dict(basis),errors=dict(errors))
        store[teacher] = trials
    check(all(store[a].keys()==store[b].keys() for a,b in combinations(TEACHERS,2)),"same keys")
    keys = sorted({k for k,t in store[TEACHERS[0]]})
    check(4*len(keys)==len(store[TEACHERS[0]]),"complete trials")
    metadata = {key:len(set(items)) for items,key in zip(zip(*config,strict=True),
                ("environment","user_configuration","commit","seed"),strict=True)}
    return dict(rows=store,keys=split(keys),configs=metadata,summary=summary)


def assess(items):
    equality = lambda f:len({getattr(v,f) for v in items})==1
    comparable = dict(task=equality("task"),initial=equality("initial"),prompt=equality("prompt"),
                      facts=equality("requirements"),seed=equality("seed") and items[0].seed is not None,
                      opening=all(v.user for v in items) and len({v.user[0] for v in items})==1,
                      full=equality("user") and bool(items[0].user))
    if not comparable["task"] or any(v.reasons for v in items):
        return comparable,None
    hits = sum(v.success for v in items)
    states = sum(v.db for v in items)
    communication = sum(all(v.facts) for v in items)
    union = all(any(bits) for bits in zip(*(v.facts for v in items),strict=True))
    atomic = bool(states and communication)
    combined = bool(states and union)
    check(bool(hits)<=atomic<=combined,"separable bound")
    detail = dict(n=1,single=bool(hits),joint=atomic,pooled=combined,
        whole_gain=atomic and not hits,fact_gain=combined and not atomic,
        extra=combined and not hits,missing_state=not states,missing_fact=not union,
        unsolved=not hits,all_success=hits==len(items),all_db=states==len(items),
        all_communication=communication==len(items),any_db=states>0,any_communication=communication>0,
        has_facts=bool(items[0].facts),multiple=len(items[0].facts)>1)
    return comparable,detail


def score(groups,keys):
    totals,aligned = Counter(),Counter()
    strata = defaultdict(Counter)
    records = defaultdict(Counter)
    for key,episodes in groups:
        aligned["groups"] += 1
        aligned["charged_trajectories"] += len(episodes)
        status,result = assess(episodes)
        aligned.update(status)
        if result is None:
            aligned["excluded"] += 1
            continue
        totals.update(result)
        records[key].update(result)
        for field in ("seed","opening","full"):
            group = strata[f"{field}/{int(status[field])}"]
            for label in ("n","single","extra","whole_gain","fact_gain","pooled"):
                group[label] += int(result[label])
    weights = {}
    for field in ("single","pooled","extra"):
        values = [F(row[field],row["n"]) for row in records.values()]
        if values:
            weights[field] = dict(mean=sum(values)/len(values),minimum=min(values),
                                  maximum=max(values),positive=sum(v>0 for v in values))
    return dict(tasks=len(keys),covered=len(records),aligned=dict(aligned),totals=dict(totals),
                weights=weights,strata={k:dict(v) for k,v in strata.items()})


def report(block,keys,reverse):
    peers = block["rows"]
    out = dict(keys=root(keys),matched={},within={},all_trials={})
    ordered = keys[::-1] if reverse else keys
    for n in (1,2,3):
        for teachers in combinations(TEACHERS,n):
            label = "/".join(teachers)
            groups = ((k,[peers[name][k,i] for name in teachers]) for k in ordered for i in range(4))
            out["matched"][label] = score(groups,keys)
        for name in TEACHERS:
            control = ((k,[peers[name][k,i] for i in trial]) for k in ordered
                       for trial in combinations(range(4),n))
            out["within"][f"{name}/{n}"] = score(control,keys)
    for teachers in [*((name,) for name in TEACHERS),TEACHERS]:
        groups = ((k,[peers[name][k,i] for name in teachers for i in range(4)]) for k in ordered)
        out["all_trials"]["/".join(teachers)] = score(groups,keys)
    return out
