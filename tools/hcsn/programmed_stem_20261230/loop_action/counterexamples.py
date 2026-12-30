"""Independent table collisions and exact semantics controls, generated phrases only."""
from collections import defaultdict
from itertools import combinations
from pathlib import Path
import json
import sys
if __package__ in (None,''):
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from loop_action.model import candidates,extract
from loop_action.fixtures import all_cases
from loop_field import Network


def labels(selected):
    return tuple((h.slot,h.left,h.right) for h in selected)


def choices(items):
    # Add every possible interval/type, even if absent from this table, up to the
    # names which could improve agreement. Irrelevant insertions only lower F1.
    for k in range(len(items)+1):
        for subset in combinations(items,k):
            order = sorted(subset,key=lambda h:h[1])
            if all(x[2]<=y[1] for x,y in zip(order,order[1:])):
                yield set(order)


def proof():
    groups = defaultdict(list)
    for c in all_cases():
        if c.pair:
            groups[c.family,c.pair].append(c)
    examples = {}
    checks = 0
    for (family,key),(a,b) in groups.items():
        if a.task!=b.task:
            raise ValueError('different observational task')
        xa = candidates(a.task,a.text,'prior')
        xb = candidates(b.task,b.text,'prior')
        ya = candidates(a.task,a.text,'full')
        yb = candidates(b.task,b.text,'full')
        if xa!=xb or labels(ya[1])!=labels(yb[1]):
            raise ValueError('table or support mismatch')
        if (a.text==b.text) != (ya==yb):
            raise ValueError('context failed to distinguish')
        ra,rb = set(a.reference),set(b.reference)
        best = 0
        for y in choices(tuple(ra|rb)):
            correct = int(y==ra)+int(y==rb)
            hits = len(y&ra)+len(y&rb)
            if correct>1 or 7*2*hits>4*(3+2*len(y)):
                raise ValueError('universal bound')
            best = max(best,2*hits/(3+2*len(y)))
            checks += 1
        if best!=4/7:
            raise ValueError('loose bound')
        if (family,a.lang) in examples:
            continue
        model = Network()
        details = []
        for c,(n,h,pos) in [(a,ya),(b,yb)]:
            if pos!=list(range(n)):
                raise ValueError('expected identity coordinates')
            z = model.decode(n,h)
            result = extract(c.task,c.text)
            if labels(z)!=tuple((r['slot'],r['start'],r['end']) for r in result):
                raise ValueError('bridge')
            if any(set(r)!={'slot','start','end','weight','value'} for r in result):
                raise ValueError('unexpected capability')
            details.append(dict(synthetic=c.text,labels=c.reference,readout=labels(z),
                                table=[vars(item) for item in h]))
        examples[family,a.lang] = dict(prior=[vars(item) for item in xa[1]],pair=details)
    for t,x in [('other_task','13:51'),(None,'12:04'),('alarm_set',None),
                ('calendar_set',''),('alarm_set','01:37\n'),('alarm_set','a'*1025)]:
        if extract(t,x)!=[]:
            raise ValueError('admission')
    return dict(contrasting_pairs=len(groups),independent_set_checks=checks,invalid_rejected=6,
                exact_cap='1/2',pooled_f1_cap='4/7',
                examples={k+'_'+l:v for (k,l),v in examples.items()})


if __name__=='__main__':
    print(json.dumps(proof(),indent=1,sort_keys=True,ensure_ascii=False))
