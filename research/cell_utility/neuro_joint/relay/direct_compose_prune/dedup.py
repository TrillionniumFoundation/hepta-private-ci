"""Local filtering within a single simulated candidate. No target access."""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from prefix import read,root,encoded,split,task_root
from ..direct_repeated.study import check,TEACHERS,serialize
from ..direct_compose_state.replay import collect
from ..direct_compose_rank.rank import predict
from ..direct_compose_rank.candidate import visible,Candidate

BASES = ("prior","errors","majority","state_normal")
RULES = ("adjacent","first","last","clean")


@dataclass(frozen=True)
class Local:
    path: object
    replay: object
    symbols: tuple
    eligible: tuple

    def as_candidate(self):
        return Candidate(len(self.symbols),len(self.replay.end),any(self.path.responses),
                         any(self.replay.errors),encoded(self.replay.end))


def local(engine,path):
    check(not path.problems,"unusable")
    run = engine.replay(path.writes)
    symbols = tuple(encoded([a.name,a.arguments]) for a in path.writes)
    usable = tuple(not old and not new for old,new in zip(path.responses,run.errors,strict=True))
    return Local(path,run,symbols,usable)


def remove(row,mode):
    check(mode in RULES,"rule")
    if mode=="clean" and not all(row.eligible):
        return ()
    if mode=="adjacent":
        return tuple(i for i in range(1,len(row.symbols)) if row.eligible[i-1] and row.eligible[i]
                     and row.symbols[i-1]==row.symbols[i])
    seen = set()
    drop = []
    order = range(len(row.symbols))
    for i in (reversed(order) if mode=="last" else order):
        if not row.eligible[i]:
            continue
        key = row.symbols[i]
        if key in seen:
            drop.append(i)
        seen.add(key)
    return tuple(sorted(drop))


def keep(row,indices):
    return tuple(a for i,a in enumerate(row.path.writes) if i in indices)


def filtered(engine,row,rule):
    drop = remove(row,rule)
    n = len(row.symbols)
    stats = Counter(paths=1,checked=n,proposed=len(drop),triggered=int(bool(drop)))
    indices = tuple(i for i in range(n) if i not in drop)
    out = row.replay
    if drop:
        trial = engine.replay(keep(row,indices))
        stats["additional_calls"] += len(indices)
        stats["exceptions"] += sum(bool(e) for e in trial.errors)
        if tuple(bool(row.replay.errors[i]) for i in indices)!=tuple(map(bool,trial.errors)):
            stats["fallback"] += 1
            indices = tuple(range(n))
        else:
            out = trial
            stats["removed"] += len(drop)
            stats["applied"] += 1
    stats["retained"] += len(indices)
    stats["changed"] += out.end!=row.replay.end
    return indices,out.end,stats


def candidates(archive,domain,engine,reverse):
    all_rows = {}
    for teacher in (TEACHERS[::-1] if reverse else TEACHERS):
        keys,episodes = read(archive,domain,teacher)
        _,held = split(keys)
        for e in episodes:
            key = task_root(domain,e["task_id"])
            if key not in held:
                continue
            path = collect(domain,None,dict(messages=visible(e["messages"])))
            all_rows[key,e["trial"],teacher] = local(engine,path)
    return {(key,t):tuple(all_rows[key,t,name] for name in TEACHERS)
            for key in held for t in range(4)}


def choose(old,rows,engine):
    fitted = {k:dict(normal=tuple(map(F,item["normal"])),gradient=item["gradient"])
              for k,item in old["models"].items()}
    predictions = {index:predict(tuple(v.as_candidate() for v in group),old["order"],fitted)
                   for index,group in sorted(rows.items())}
    check(root(serialize(list(predictions.values())))==old["outputs"],"prior decisions")
    receipt = {}
    record = {}
    costs = old["stats"]["held"]["counts"]
    for base in BASES:
        stats = Counter()
        rules = {rule:Counter() for rule in RULES}
        emitted = []
        for index,(chosen,_) in predictions.items():
            i = chosen[base]
            row = rows[index][i]
            outputs = {}
            stats["selected_calls"] += len(row.symbols)
            stats["selected"] += 1
            stats["repeated"] += bool(remove(row,"first"))
            indices = {}
            for rule in RULES:
                kept,outputs[rule],extra = filtered(engine,row,rule)
                indices[rule] = kept
                rules[rule].update(extra)
            emitted.append((i,indices,{k:root(v) for k,v in outputs.items()}))
            record[index,base] = i,outputs
        label = "local" if base=="errors" else "exact"
        receipt[base] = dict(stats=stats,filters=rules,decisions=root(emitted),
            matched_calls=costs["calls"],matched_writes=costs["writes"],
            bytes=0 if base=="prior" else costs[label+"/payload"]+costs["reply"],
            extra_filter_bytes=0)
    return receipt,record
