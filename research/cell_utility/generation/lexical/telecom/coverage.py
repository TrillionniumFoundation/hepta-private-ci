"""Post-hoc upper bounds from action support and exact collisions of past states."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys

import numpy as np

from ...data import require
from ..fit import emit
from . import corpus

HERE = Path(__file__).resolve().parent


def calculate(rows,diagnostics,catalog):
    actions = [r for r in rows if r.action is not None]
    labels = set(catalog)
    methods = {v for seq in labels for v in seq}
    done = Counter(r.task for r in actions)
    state = [np.asarray(r.state,dtype=np.float32).tobytes() for r in actions]
    by_trial = defaultdict(list)
    by_task = defaultdict(list)
    by_state = defaultdict(Counter)
    by_state_macro = defaultdict(Counter)
    for i,r in enumerate(actions):
        by_trial[r.trial].append(i)
        by_task[r.task].append(i)
        by_state[state[i]][r.action] += 1
        by_state_macro[state[i]][r.action] += 1./done[r.task]/len(done)
    require(len(by_trial)==len(diagnostics),"trial mapping")
    absent = [r for r in actions if r.action not in labels]
    result = dict(unknown=len(absent),distinct_unknown=len({r.action for r in absent}),
                  novel_method=sum(any(v not in methods for v in r.action) for r in absent),
                  missing_combination=sum(all(v in methods for v in r.action) for r in absent),
                  unknown_parallel=sum(len(r.action)>1 for r in absent),
                  repeated_known=sum(len(r.action)>1 and len(set(r.action))==1 and
                                     r.action[0] in methods for r in absent),
                  unique_states=len(by_state),conflicting_states=sum(len(f)>1 for f in by_state.values()))
    for name,can in [("observed",lambda a:a in labels),
                     ("recombined",lambda a:all(v in methods for v in a)),
                     ("any",lambda a:True)]:
        reachable = [can(r.action) for r in actions]
        def feasible(group,check):
            ids = [i for i in group if reachable[i] and not diagnostics[actions[i].trial,4]]
            if len(ids)!=len(group):
                return False
            if not check:
                return True
            mapping = {}
            for i in ids:
                if mapping.setdefault(state[i],actions[i].action)!=actions[i].action:
                    return False
            return True
        def upper(counts):
            return sum(max([0.]+[v for a,v in freq.items() if can(a)]) for freq in counts.values())
        result[name] = dict(supported=int(sum(reachable)),
            supported_macro=sum(1./done[r.task]/len(done) for r,ok in zip(actions,reachable,strict=True) if ok),
            exact_state_bound=int(upper(by_state)), exact_state_macro=upper(by_state_macro),
            trials=sum(feasible(ix,False) for ix in by_trial.values()),
            trials_without_conflict=sum(feasible(ix,True) for ix in by_trial.values()),
            tasks=sum(feasible(ix,False) for ix in by_task.values()),
            tasks_without_conflict=sum(feasible(ix,True) for ix in by_task.values()))
    return result


def inspect(repo):
    episodes,meta,roster = corpus.stage(repo,"fit")
    mapping = corpus.first_map(episodes)
    rows,_ = corpus.encode(episodes,meta,mapping)
    catalog = {r.action for r in rows if r.action is not None}
    require(len(catalog)==json.loads((HERE/"lock.json").read_text())["catalog"],"catalog")
    published = json.loads((HERE/"results.json").read_text())["panels"]
    out = {}
    for teacher in ("o4","mini"):
        held,stats,_ = corpus.stage(repo,"held",roster,teacher)
        rows,diagnostic = corpus.encode(held,stats,mapping)
        item = calculate(rows,diagnostic,catalog)
        ref = published[teacher]
        require(item["unknown"]==ref["sample"]["unknown"] and
                item["observed"]["supported"]+item["unknown"]==ref["sample"]["actions"],"support count")
        for m in ref["metrics"]["action"].values():
            b = item["observed"]
            require(m["macro"]<=b["exact_state_macro"]+1.e-9 and
                    m["hits"]<=b["exact_state_bound"]+1.e-9 and
                    m["all_actions"]<=b["trials_without_conflict"]+1.e-9 and
                    m["all_four"]<=b["tasks_without_conflict"]+1.e-9,"empirical ceiling")
        out[teacher] = item
    return out


if __name__=="__main__":
    emit(inspect(Path(sys.argv[1])))
