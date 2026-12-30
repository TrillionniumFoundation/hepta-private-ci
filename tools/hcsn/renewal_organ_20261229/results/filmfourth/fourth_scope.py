"""Only fourth-panel retrospective table counts. No answers or item IDs."""
from pathlib import Path
from collections import Counter,defaultdict
from fractions import Fraction
import sys,os,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fourth_record_test import partition,choose
from fourth_attribution import prepare,sha,pin,need,PINS,SCORE,follow,CODES
def f1(a,b):return Fraction(2*len(a&b),len(a)+len(b))
def controls(source,pinfile,meta,prev,third,owner,names,folder,seal):
    db,data,_,_=prepare(source,pinfile,meta,prev,third,owner,names,folder,seal)
    pins=json.loads(pin(pinfile,PINS))
    movie=partition(pin(source/'kb.txt',pins['kb.txt'][1]).decode().splitlines())
    amount=Counter();candidate_count=Counter();nonempty=Counter();information=Counter()
    alltests=defaultdict(Counter);titles=set()
    for s,p,raw,u,q,ans in data:
        target=frozenset(raw);truth=follow(db,s,p)
        if truth!=target:
            need(len(p)==1 and p in CODES.values())
            identities=[(tuple(row.get('Y',())),frozenset(row.get(p,()))-{s})for row in movie[s]]
            years={y[0]for y,z in identities}
            choices={z for y,z in identities if z}
            candidate_count[len(identities)]+=1;nonempty[len(choices)]+=1
            information[(len(choices)-1).bit_length()]+=1
            need(target in choices and len(choices)>1)
            amount['different_year_per_record']+=len(years)==len(identities)
            amount['multiple_records_with_same_answer']+=sum(x==target for _,x in identities)>1
            titles.add(s)
        for tag,root,route,prior in [('official_fields',s,p,truth),('submitted_fields',u,q,frozenset(ans))]:
            base=prior==target
            for mode in ('first','last','earliest','latest','richest','fewest'):
                pick=prior
                if len(route)==1 and route in CODES.values() and len(db.get((root,'Y'),()))>1:
                    options=movie[root]
                    # Only movie records with the requested field and an explicit year are eligible.
                    options=[v for v in options if v.get(route)and v.get('Y')]
                    if options:pick=frozenset(choose(options,mode).get(route,()))-{root}
                z=alltests[tag+'_'+mode];good=pick==target
                z['before']+=base;z['after']+=good
                z['fixed']+=good and not base;z['broken']+=base and not good
                z['changed']+=prior!=pick
                z['f1_delta_sum']+=f1(pick,target)-f1(prior,target)
                z['worse_f1']+=f1(pick,target)<f1(prior,target)
    for z in alltests.values():z['macro_f1_delta']=float(z.pop('f1_delta_sum')/len(data))
    return dict(program=sha(Path(__file__).read_bytes()),retrospective=True,n=768,
           affected_title_count=len(titles),structure=dict(amount),candidate_runs=dict(candidate_count),
           nonempty_distinct_sets=dict(nonempty),additional_bits_for_uniform_recovery=dict(information),
           ordinal_controls={k:dict(z)for k,z in alltests.items()})
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==10)
    print(json.dumps(controls(*map(Path,sys.argv[1:9]),sys.argv[9]),sort_keys=True,indent=2))
