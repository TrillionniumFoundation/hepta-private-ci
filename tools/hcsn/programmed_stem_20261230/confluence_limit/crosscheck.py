"""Check the reported ceilings with fresh Fraction arithmetic and per-plan table execution."""
from pathlib import Path
from itertools import product
from collections import defaultdict
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from model import d,D,E,C,pf,need,h,BASE,Readout,OPS
sys.path.insert(0,str(E/'frames_transfer'))
from check import direct_decimal

class Rational:
    def run(self,op,x,y):
        return direct_decimal(op,x,y)

def best(rows,objective):
    z=max(rows,key=lambda v:(v[objective],v['right'],-v['wrong']))
    return z

def run(work):
    ledger=json.loads((D/'BOUNDS.json').read_bytes())
    p=Readout((work/'confluence/child.u8').read_bytes(),BASE)
    paths,_,views=d.inputs(work)
    parts=ledger['components']
    keys=[tuple(tuple(a) for a in v['addresses']) for v in parts]
    loc={address:i for i,scope in enumerate(keys) for address in scope}
    need(len(loc)==sum(map(len,keys)))
    blocks=defaultdict(list)
    actor=pf.old.Roles()
    rational=Rational()
    cache={}
    no_plan=0
    for src,texts in views.items():
        labels=d.reveal(src,paths[src])
        classify=d.ag.state if src=='CO' else d.grade_new.state
        for text,label in zip(texts,labels,strict=True):
            plan=pf.f.shared(text,actor)
            if not plan.events:
                no_plan+=1
                continue
            ids={loc[i,j] for i,j,_,_ in plan.events}
            need(len(ids)==1)
            blocks[ids.pop()].append((plan,label,classify))
    need(no_plan==ledger['old_bound']['empty_plan'] and len(blocks)==len(parts)-1)
    evals=0
    oracle=0
    for k,items in sorted(blocks.items()):
        spec=parts[k]
        need(len(items)==spec['n'])
        scope=keys[k]
        def outcomes(mapping):
            return [classify(pf.execute(rational,cache,plan,mapping,'main')[0],target)
                    for plan,target,classify in items]
        old=outcomes(p.decisions)
        rows=[]
        options=[]
        for assignment in product(range(5),repeat=len(scope)):
            s=outcomes(dict(zip(scope,assignment,strict=True)))
            rows.append(s)
            a,b=s.count('Y'),s.count('X')
            options.append(dict(right=a,wrong=b,net=a-4*b))
            evals+=len(items)
        eligible=[v for v,s in zip(options,rows,strict=True)
                  if all(x!='Y' or y=='Y' for x,y in zip(old,s,strict=True))]
        strict=[v for v,s in zip(options,rows,strict=True)
                if all(x==y or x=='X' or y=='Y' for x,y in zip(old,s,strict=True))]
        actual={name:best(group,which) for name,group,which in [
            ('best_right',options,'right'),('best_net',options,'net'),
            ('keep_correct_max_right',eligible,'right'),('keep_correct_max_net',eligible,'net'),
            ('keep_each_max_right',strict,'right'),('keep_each_max_net',strict,'net')]}
        need(actual==spec['totals'])
        possible=[any(o=='Y' for o in z) for z in zip(*rows,strict=True)]
        need(sum(possible)==spec['unlocked_right'])
        oracle+=sum(possible)
        for target in ('right','net'):
            goals=[i for i,b in enumerate(possible) if b or target=='net']
            full=frozenset(goals)
            choices=set(frozenset(i for i in goals if row[i]==('Y' if possible[i] else '-')) for row in rows)
            # Forward set union from the empty coverage state. No branch dominance.
            reached={frozenset()}
            for count in range(1,len(choices)+1):
                reached={s|t for s in reached for t in choices}
                if full in reached:
                    need(count==spec['ideal_router_'+target]['oracle_width'])
                    break
            else:raise ValueError('no cover')
    need(oracle==ledger['old_bound']['oracle_right_and_net'])
    return dict(checked_components=len(blocks),bound_families=6,side_signal_objectives=2,
                independent_planned_evaluations=evals,arithmetic_pairs=len(cache),oracle=oracle,
                covered_rows=sum(map(len,blocks.values()))+no_plan)

if __name__=='__main__':
    if not __debug__:raise ValueError('requires assertions')
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=1))
