"""The lone former nonzero key lost after the first frozen snapshot.
Focus on record-level feasibility. Exports aggregate quantities only."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_history_input import *
from film_history_strict import *

def run(folder,train,pairs):
    events,folds,stats=read(folder,train,pairs)
    hist,old,goals,levels,children=profile(events)
    previous=profile(events[:41160])[1]
    affected={i:v for i,v in previous.items() if i in goals}
    check(len(affected)==1,'snapshot loss count')
    k=next(iter(affected))
    removal=forbidden(events,affected)
    after=defaultdict(Counter);ids=set(removal)
    for j,row in enumerate(events):
        if j not in ids:
            for key in row[:3]:after[key][row[-1]]+=1
    lost={i for i,y in old.items() if winner(after[i])!=y}
    check(winner(after[k])==affected[k],'forced mandatory set')
    extras={i for i,v in after.items() if winner(v) and i!=k and i not in old}
    result=dict(original_active=len(old),target_level=levels[k],
        target_filter_eligible=k not in stats['disabled_role_ids'],
        unavoidable_deletions=len(ids),unavoidable_active_losses=len(lost),
        losses_by_level=[sum(levels[i]==j for i in lost) for j in range(3)],
        new_unrequested=len(extras))
    for strict in (False,True):
        try:
            drop,n=optimize(events,affected,old,strict)
        except ValueError as error:
            if str(error)!='no feasible replay':raise
            result['forbid_extras' if strict else 'free_extras']=dict(feasible=False)
            continue
        if not strict:check(len(old)-n==len(lost) and len(drop)==len(ids),'minimum')
        result['forbid_extras' if strict else 'free_extras']=dict(
            feasible=True,active_losses=len(old)-n,withdrawals=len(drop))
    return result

if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
