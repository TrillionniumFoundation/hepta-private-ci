"""Post-seal aggregate-only event audit. Does not modify evaluation rules."""
import json,sys,os,hashlib
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import openpi_score as score

def audit(root,work,pred):
    raw=(pred/'release.json').read_bytes()
    assert score.sha(raw)=='527b8412340f0ec7bf03199c94da41d765bce38b42ca2f3eecef9f8ab2b0a842'
    plan=score.read(raw);score.accepted_plans(plan)
    q={s:score.validate(root,s,work/s,pred/s,plan)for s in ('dev','test')}
    result={}
    for s,(rows,arms,meta)in q.items():
        gold,_,_=score.reference(root,s,rows)
        c=Counter()
        f=score.dimensions(rows,gold)
        for i,(_,_,row,first)in enumerate(rows):
            slots=row['participants']
            for t,targets in enumerate(gold[i],1):
                def event(arm):
                    return {slots[j]:score.norm(y)for j,y in arms[arm][i]['events'][t-1]}
                a=event('edited');b=event('initial');p=event('parent')
                c.update(edited=len(a),initial=len(b),parent=len(p),removed=len(set(b)-set(a)),
                    changed_at_overlap=sum(a[k]!=b[k] for k in set(a)&set(b)),added=len(set(a)-set(b)),
                    newly_found=len((set(a)-set(b))&set(targets)),outside_parent=len(set(a)-set(p)))
                c.update(removed_from_parent=len(set(p)-set(a)),
                         changed_at_parent_overlap=sum(a[k]!=p[k]for k in set(a)&set(p)))
                # An observation ceiling within this slot universe and five declarations per sentence.
                valid=0;linked=0;union=0;event_oracle=0
                for e,j,places,locs,_,links,tags in f[i][t-1]:
                    if 'visible'not in tags:continue
                    valid+=1
                    linked+=bool(t>1 and first[j]<t and any(score.valid(x)for x,_ in links))
                    values={score.core(v)for arm in arms.values()for v in [arm[i]['state'][j][t],*arm[i]['rank'][j][t-1]]}
                    hits={score.core(event(k)[e])for k in arms if e in event(k)}
                    union+=bool((values|hits)&locs)
                    event_oracle+=bool(hits&locs)
                    if e in a.keys()-b.keys():
                        r={score.core(v)for v in arms['edited'][i]['rank'][j][t-1]}
                        c.update(new_event_match=score.core(a[e])in locs,new_rank5_match=bool(r&locs),
                                 new_any_arm_match=bool((values|hits)&locs))
                c.update(total=len(targets),slot_limit=valid,subject_event_limit=min(5,valid),prior_and_now_limit=linked,
                    any_value_match=union,any_event_candidate=min(5,event_oracle))
        result[s]=c
    result['combined']=result['dev']+result['test']
    for k in result['dev'].keys()|result['test'].keys():result['combined'].setdefault(k,0)
    return result
if __name__=='__main__':
    print(json.dumps(audit(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))

