"""Aggregate training-template replays only. No answer/held-out files used."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_history_input import *
from film_history_strict import *
from film_history_window import *

def staged(events):
    hist,old,goals,levels,children=profile(events)
    stats=[];prior={}
    for stage in STAGES[:-1]:
        _,previous,_,_,_=profile(events[:stage])
        prior.update({k:y for k,y in previous.items() if k in goals})
        affected={k:y for k,y in previous.items() if k in goals}
        banned,score=optimize(events,old,affected,True)
        stats.append(dict(prefix=stage,prior_valid=len(previous),targets=len(affected),
                          strict_restorable=score,removed=len(banned)))
    check(all(goals[i]==v for i,v in prior.items()),'inconsistent prior label')
    return stats

def run(folder,train,pairs,watch=None):
    events,folds,summary=read(folder,train,pairs)
    excluded=summary.pop('disabled_role_ids')
    main=analyze(events)
    strict=strict_summary(events,excluded)
    stages=staged(events)
    if watch:watch('strict',strict)
    history=lifo(events)
    check(history['restored_during_rewind']==main['prior_targets'],'first-run cohort')
    windows=[]
    for clock,w in [(False,16),(True,64),(True,4096)]:
        data=replay(events,w,clock)
        windows.append(data)
        if watch:watch('window',data)
    per_fold=[]
    for omit in range(5):
        view=[r for j,r in enumerate(events) if folds[j]!=omit]
        hist,old,goals,levels,children=profile(view)
        drop,count=optimize(view,old,goals,True)
        per_fold.append(dict(excluded=omit,training_rows=len(view),keys=len(levels),active=len(old),
                             targets=len(goals),strict_restorable=count,removed=len(drop)))
    check(sum(q['training_rows'] for q in per_fold)==4*len(events),'fold accounting')
    return dict(inputs=[TRAIN,PAIRS],features=summary,whole_records=main,
                exact_no_side_effect=strict,stages=stages,stack=history,windows=windows,
                overlap_train_variants=per_fold)

if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
