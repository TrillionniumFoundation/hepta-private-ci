"""After release only. Case-specific inputs are deliberately unavailable in the main experiment."""
from pathlib import Path
import sys,json,tempfile
from collections import Counter,defaultdict
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'fact_scope'))
from scope import Filter,Dictionary,Native,Cell,words,manual,pack,sha,temporal
from transfer import split,inputs,checked,NAME
from graph import key
from score import gold,normalize

class World:
    """Branch overlay. A tombstone is also a valid undo to the empty row."""
    def __init__(self,base,native):
        self.op=native
        self.base=base
        self.by=defaultdict(set)
        for a,r in base:self.by[a].add(r)
        self.delta={}
        self.extra=defaultdict(set)
    def extract(self):return self.base
    def reset(self,new):
        self.delta=new
        self.extra=defaultdict(set)
        for a,r in new:self.extra[a].add(r)
    def visit(self,a):
        def walk(k,seen,path):
            if len(path)==4:return
            for r in sorted(self.by.get(k,set())|self.extra.get(k,set())):
                row=self.delta.get((k,r),self.base.get((k,r),()))
                if len(row)!=1:continue
                b=self.op.edge(k,r,k,r,row[0])
                if b in seen:continue
                t=path+((k,r,b),)
                yield t
                yield from walk(b,seen|{b},t)
        return tuple(walk(a,{a},()))
class PatchReader(Filter):
    def reset(self,changes):
        self.cache.clear()
        self.cell.reset(changes)
    def lookup(self,a):
        if a not in self.cache:self.cache[a]=self.cell.visit(a)
        return [p for p in self.cache[a] if not self.active&~self.demand.support(p)]

def reference_chain(row,lex):
    # This reference-only table must never be used to predict an answer.
    return tuple((lex.ids.get(key(x),0),int(r[1:]),lex.ids.get(key(y),0))
                 for (x,_,y),(_,r,_) in zip(row['orig']['new_triples_labeled'],row['orig']['new_triples'],strict=True))
def origin(expected,own,prior,updates):
    def works(table):return all(table.get((a,r))==(b,) and b!=0 for a,r,b in expected)
    def rows(x):return {k:x.get(k,prior.get(k,())) for k in ((a,r) for a,r,b in expected)}
    ok_here=works(rows(own))
    ok_all=works(rows(updates))
    return ('both' if ok_all else 'destroyed') if ok_here else ('supplied' if ok_all else 'neither')

def audit(rows,folder,receipt,deps):
    locked=json.loads(receipt.read_bytes())
    raw=(folder/'predicted.json').read_bytes()
    assert sha(raw)==locked['prediction']
    preds=json.loads(raw)
    all_updates,q=inputs(rows)
    assert sha(pack(all_updates))==locked['edits'] and sha(pack(q))==locked['prompts']
    lex=Dictionary([*manual(),*all_updates])
    assert lex.digest==locked['models']['base']['lex']
    prior,_=lex.encode(manual())
    updates,_=lex.encode(all_updates)
    joint={**prior,**updates}
    tickets=[lex.encode(inputs([w])[0])[0] for w in rows]
    requests=Counter((a,r,b) for case in tickets for (a,r),bs in case.items() for b in bs)
    assert set(requests)=={(a,r,b) for (a,r),bs in updates.items() for b in bs}
    overlapping=Counter()
    reasons=Counter()
    conflict=Counter()
    by_case=Counter()
    distributions=defaultdict(Counter)
    groups=defaultdict(Counter)
    ca=Counter()
    with tempfile.TemporaryDirectory() as tmp:
        op=Native(deps,Path(tmp))
        kernel=temporal()
        readers={}
        for k,z in [('global',joint),('own',prior),('retract_row',joint),
                    ('retract_request',joint),('control',joint)]:
            readers[k]=PatchReader(lex,World(z,op),kernel)
        for i,row in enumerate(rows):
            own=tickets[i]
            rollback={ar:prior.get(ar,()) for ar in own}
            without={}
            for (a,r),bs in own.items():
                tail=tuple(b for b in updates[a,r] if b not in bs or requests[a,r,b]>1)
                without[a,r]=tail or prior.get((a,r),())
            control=tickets[(i+1)%len(rows)]
            control_revert={ar:prior.get(ar,()) for ar in control}
            readers['own'].reset(own)
            readers['retract_row'].reset(rollback)
            readers['retract_request'].reset(without)
            readers['control'].reset(control_revert)
            overlap=any(requests[a,r,b]>1 for (a,r),bs in own.items() for b in bs)
            overlapping['reused']+=int(overlap)
            overlapping['shared_all']+=int(all(without[ar]==updates[ar] for ar in own))
            overlapping['controls_touch_own']+=int(bool(own.keys()&control.keys()))
            # Predict all five branches without passing any chain or accepted name to the readers.
            trials=[]
            for pos,text in enumerate(row['questions']):
                votes={k:v.read(text)[0] for k,v in readers.items()}
                assert all(val==preds[i*3+pos][0]['base_'+k] for k,val in votes['global'].items())
                trials.append(votes)
            expected=reference_chain(row,lex)
            kind=origin(expected,own,prior,updates)
            by_case[kind]+=1
            g=gold(row)
            # Other edits can destroy an unedited reference edge even when no update key clashes.
            count=0
            for a,r,b in expected:
                if (a,r) not in own and (a,r) in updates and updates[a,r]!=(b,):
                    conflict['contradicts_expected_nonrequest']+=1
                    count+=1
                    if prior.get((a,r))==(b,):conflict['overwrites_known']+=1
                    reasons['P'+str(r)]+=1
            conflict['at_least_one']+=int(bool(count))
            for arm in ['agree','plain']:
                results=defaultdict(list)
                for trial in trials:
                    labels={k:v[arm] for k,v in trial.items()}
                    ref=labels['global']
                    def valid(y):return 0 if not y else 1 if normalize(y) in g else -1
                    outcome=valid(ref)
                    cat={0:'silent',1:'correct',-1:'wrong'}[outcome]
                    groups[arm+'_'+kind][cat]+=1
                    for k,y in labels.items():
                        value=valid(y)
                        results[k].append(value)
                        dist=distributions[arm+'_'+k]
                        dist.update(correct=int(value==1),wrong=int(value==-1),silent=int(value==0),
                          same_name=int(ref==y),changed=int(ref!=y),utility=int(value==1)-4*int(value==-1),
                          gained=int(value==1 and outcome!=1),lost=int(value!=1 and outcome==1),
                          wrong_to_correct=int(value==1 and outcome==-1),correct_to_wrong=int(value==-1 and outcome==1))
                        if k=='own':groups[arm+'_'+kind]['local_'+{0:'silent',1:'correct',-1:'wrong'}[value]]+=1
                    if outcome==1:
                        for k,v in labels.items():
                            ca[arm+'_retained_'+k]+=int(valid(v)==1)
                        ca[arm+'_sufficient_necessary']+=int(valid(labels['own'])==1 and valid(labels['retract_row'])!=1)
                for k,v in results.items():
                    distributions[arm+'_'+k].update(any=int(1 in v),all=int(all(t==1 for t in v)))
            if (i+1)%500==0:print(i+1,len(rows),op.calls,file=sys.stderr,flush=True)
        calls=op.calls
    assert sum(by_case.values())==len(rows)
    return dict(count=len(rows),by_case=by_case,groups=groups,conflict=conflict,interference=reasons,
        interventions=distributions,conditional=ca,calls=calls,overlap=overlapping)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    home,ext,devout,out,deps=map(Path,sys.argv[1:])
    data=checked((home/NAME).read_bytes())
    extension,_=split(home,ext)
    result={}
    for label,rows,loc,rec in [('development',data,devout,'DEV_SEAL'),('transfer',extension,out,'FIRST_SEAL')]:
        result[label]=audit(rows,loc,D.parent/'fact_scope'/(rec+'.json'),deps.resolve())
    print(json.dumps(result,sort_keys=True,indent=1))
