"""Anonymous causal features and a guaranteed pooled fallback on missing training support."""
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction as F

from ..student_teacher_anonymous import engine as e

r, check = e.r,e.check
MAIN = "calibrated"
POOL, EMPTY = 3,4
ALTS = (EMPTY,0,1,2)
ARMS = (MAIN,"no_extra","reduced","after_only","in_sample")
FLOOR = F(1,100)


@dataclass(frozen=True)
class History:
    seen:int=0
    difference:bool=False
    parallel:bool=False
    advantages:tuple=(0,)*5

    def advance(self,target,actions):
        scores = tuple(r.errors(a,target)[0] for a in actions)
        key = scores[POOL]
        return History(self.seen+1,self.difference or min(scores[:4])!=max(scores[:4]),
                       self.parallel or len(target)>1,
                       tuple(v+u-key for v,u in zip(self.advantages,scores,strict=True)))


def features(history,actions,i,reduced):
    check(i in ALTS and actions[i]!=actions[POOL])
    a,b = actions[i],actions[POOL]
    kind = "less" if a<b else "more" if b<a else "different"
    k = history.advantages[i]
    key = f"{i},{kind},{int(history.difference)}"
    if not reduced:
        key += f",{int(history.parallel)},{int(k>0)-int(k<0)}"
    return key


def threshold(key):
    return 4 if key.split(",")[2]=="1" else 8


def qualify(key,group,strict):
    support = len(group)
    mass,gain,extra,hits = map(sum,zip(*group.values()))
    if support<threshold(key) or (strict and extra>0):
        return None
    best = max(v[1] for v in group.values())
    score = (gain-max(F(0),best))/mass
    if score<=FLOOR:
        return None
    return dict(strength=str(score),support=support,extra=str(extra),hits=str(hits),
                net=str(gain),mass=str(mass))


def calibrate(traces,strict=False,reduced=False):
    grouped = defaultdict(lambda:defaultdict(lambda:[F(0)]*4))
    for slot,weight,h,actions,target in traces:
        if h.seen<2:
            continue
        pool = actions[POOL]
        for i in ALTS:
            choice = actions[i]
            if choice==pool:
                continue
            key = features(h,actions,i,reduced)
            gains = (1,r.errors(choice,target)[0]-r.errors(pool,target)[0],
                     len(choice-target)-len(pool-target),
                     int(bool(target))*(int(choice==target)-int(pool==target)))
            pending = grouped[key][slot]
            for j,value in enumerate(gains):
                if value:
                    pending[j] += value*weight
    selected = {}
    for k,records in grouped.items():
        item = qualify(k,records,strict)
        if item:
            selected[k] = item
    return dict(groups=len(grouped),accepted=selected)


def decide(h,actions,fit,arm):
    check(arm in ARMS)
    if h.seen<2:
        return POOL,"short"
    if arm=="after_only" and not h.difference:
        return POOL,"before_signal"
    choices = []
    candidates = fit[MAIN if arm=="after_only" else arm]["accepted"]
    for i in ALTS:
        if actions[i]==actions[POOL]:
            continue
        key = features(h,actions,i,arm=="reduced")
        if key not in candidates:
            continue
        item = candidates[key]
        check(item["support"]>=threshold(key) and F(item["strength"])>FLOOR)
        choices.append((F(item["strength"]),-len(actions[i]),-ALTS.index(i),i))
    if choices:
        return max(choices)[-1],"switch"
    return POOL,"fallback"


def suggest(context,models):
    return (*e.suggest(context,models),frozenset())
