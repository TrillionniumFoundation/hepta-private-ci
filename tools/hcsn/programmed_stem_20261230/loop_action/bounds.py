"""Post hoc support certificates. Labels are used only to upper-bound editability."""
from collections import Counter,defaultdict
from dataclasses import replace
from itertools import product
from pathlib import Path
import json
import sys
if __package__ in (None,''):
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent))

from clock_spans.sensor import decode,Hit
from loop_action.model import candidates
from loop_action.fixtures import all_cases
from loop_action.audit import check,require,packed,fields,development


def intersects(x,y):
    return x.left<y.right and y.left<x.right


def uncovered(hits,targets):
    # Every witness needs a selected false positive. Witnesses chosen here cannot
    # share a dominator, even when that dominator could be set to weight 16.
    marked = [h for h in hits if not any(intersects(h,g) for g in targets)]
    need = 0
    while marked:
        first = min(marked,key=lambda h:h.right)
        cover = max((s for s in hits if intersects(s,first)),key=lambda s:s.right)
        marked = [s for s in marked if not intersects(s,cover)]
        need += 1
    return need


def favorable(n,hits,targets):
    trial = [replace(h,weight=16 if h in targets else 10) for h in hits]
    y = decode(n,trial)
    key = lambda z:(z.left,z.right,z.slot)
    return {key(h) for h in y}=={key(h) for h in targets}


def certify(case,stage):
    n,h,pos = candidates(case.task,case.text,stage)
    g = packed(case.text,case.reference)
    available = fields(case,pos,h)
    require(all(v==1 for v in available.values()) and all(v==1 for v in g.values()),
            'need unique candidate identity')
    targets = {t for t in h if g & fields(case,pos,[t])}
    absent = g.total()-len(targets)
    forced = uncovered(h,targets)
    reachable = not absent and favorable(n,h,targets)
    observed = fields(case,pos,decode(n,h)) == g
    require(not observed or reachable,'oracle below observation')
    require(not reachable or not forced,'bad witness family')
    return Counter(n=1,gold=g.total(),available=len(targets),forced_false=forced,
        observed=int(observed),reachable=int(reachable),missing_input=int(absent>0),
        positive_block=int(not absent and forced>0),
        bounded_weight_block=int(not absent and not forced and not reachable))


def tiny():
    h = [Hit(0,1,'time',11,'a'),Hit(0,3,'time',11,'b'),Hit(2,3,'time',11,'c')]
    targets = [set(), {h[0]}, {h[1]}, {h[2]}, {h[0],h[2]}]
    possible = set()
    low = [4]*len(targets)
    for w in product(range(10,17),repeat=3):
        trial = [replace(z,weight=k) for z,k in zip(h,w)]
        y = {(z.left,z.right) for z in decode(3,trial)}
        for i,g in enumerate(targets):
            goal = {(z.left,z.right) for z in g}
            if y==goal:
                possible.add(i)
            low[i] = min(low[i],len(y-goal))
    for i,g in enumerate(targets):
        require((i in possible)==favorable(3,h,g),'box extremum')
        require(low[i]>=uncovered(h,g),'false count lower bound')
    # A long target can lose to a partition even at the best legal parameters.
    split = [Hit(0,8,'date',16,'cover')]+[Hit(i,i+1,'date',10,'unit') for i in range(8)]
    require(not favorable(8,split,{split[0]}),'width bound')
    return dict(assignments=343,goals=len(targets),reachable=len(possible),
                supported_but_impossible_cover=dict(length=8,cover_max=15,partition_min=16))


def run(folder):
    check()
    groups = defaultdict(lambda:defaultdict(Counter))
    for c in [*all_cases(),*development(folder)]:
        for stage in ('prior','full'):
            out = certify(c,stage)
            groups[c.family][stage].update(out)
            if not c.family.startswith('seen_') and c.family not in ('hidden_policy','tie_control'):
                groups['generated'][stage].update(out)
    for stages in groups.values():
        for c in stages.values():
            require(c['n']==c['reachable']+c['missing_input']+c['positive_block']
                    +c['bounded_weight_block'],'partition error')
            c['optimistic_f1_cap']=2*c['available']/(c['gold']+c['available']+c['forced_false'])
    return dict(scope='hindsight, unrestricted per-occurrence scalar edits, no candidate deletion',
                groups=groups,small=tiny())


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]) if len(sys.argv)>1 else Path('/tmp')),
                     sort_keys=True,indent=1,allow_nan=False))
