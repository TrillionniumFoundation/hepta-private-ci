"""Offline task-level evaluation after freezing choices."""
from collections import Counter,defaultdict
from fractions import Fraction as F

from ..direct_compose_state.replay import histories
from ..direct_repeated.study import check,TEACHERS

BASE = ("prior","errors","majority","both","local_normal","parity_normal")


def truth(archive,domain,engine,reverse):
    (_,held),specs,data = histories(archive,domain,reverse)
    result = {}
    for k in held:
        spec = specs[k][1]
        target = engine.replay(spec.writes)
        for trial in range(4):
            episodes = [data[k,trial][name] for name in TEACHERS]
            obs = [v for v,_ in episodes]
            opening = all(v.user for v in obs) and len({v.user[0] for v in obs})==1
            verified = not spec.problems and not any(target.errors)
            clean = True
            for o,path in episodes:
                r = engine.replay(path.writes)
                verified &= not path.problems and (target.end==r.end)==o.db
                clean &= not any(path.responses) and not any(r.errors)
            reward = tuple(int(o.success) for o in obs)
            result[k,trial] = reward,dict(all=True,verified=verified,opening=opening,clean=verified and clean)
    return result


def analyze(held,gold):
    check(set(held)==set(gold),"joint schedule")
    out = {}
    for subgroup in ("all","verified","opening","clean"):
        per = defaultdict(Counter)
        nwin = Counter()
        loss = Counter()
        totals = Counter()
        contrast = Counter()
        for (key,t),(choices,scores) in held.items():
            y,masks = gold[key,t]
            if not masks[subgroup]:
                continue
            totals["groups"] += 1
            totals["oracle"] += max(y)
            totals["all_fail"] += not any(y)
            totals["all_hit"] += all(y)
            totals["mixed"] += min(y)<max(y)
            for rule,i in choices.items():
                nwin[rule] += y[i]
                per[key][rule] += y[i]
                for base in BASE:
                    if rule==base:
                        continue
                    j = choices[base]
                    if i!=j:
                        contrast[rule+"/"+base+"/changed"] += 1
                    if y[i]!=y[j]:
                        contrast[rule+"/"+base+("/gain" if y[i] else "/loss")] += 1
            for name,values in scores.items():
                for score,target in zip(values,y,strict=True):
                    z = max(0,min(1,score))
                    loss[name] += (float(z)-target)**2
        task = {}
        if not per:
            out[subgroup] = {}
            continue
        for name in nwin:
            task[name] = {}
            for base in BASE:
                if name==base:
                    continue
                v = [row[name]-row[base] for row in per.values()]
                task[name][base] = (sum(e>0 for e in v),sum(e<0 for e in v),min(v),max(v),sum(v))
        n = totals["groups"]
        out[subgroup] = dict(tasks=len(per),totals=totals,success=nwin,
              brier={k:s/(3*n) for k,s in loss.items()},pairs=contrast,task_comparison=task,
              extra_call_ceiling={k:F(a-nwin["prior"],2*n) for k,a in nwin.items()})
    return out
