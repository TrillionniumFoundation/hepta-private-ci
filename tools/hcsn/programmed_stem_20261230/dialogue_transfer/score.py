"""Score only after every group's prediction digest has been finalized."""
from collections import Counter,defaultdict
from context_transfer.model import need,key
from dialogue_state import normalize as N
from .split import SPEC
from .transfer import read


def summarize(rows,answers,domain,tokens):
    support=Counter()
    counts=defaultdict(Counter)
    fields=defaultdict(lambda:defaultdict(Counter))
    stress=defaultdict(Counter)
    split=defaultdict(Counter)
    for (history,x,(part,svc,task,gold,scope)),(pred,trial) in zip(rows,answers,strict=True):
        support['n']+=1
        split[part]['n']+=1
        pos=task in SPEC[domain]
        full=pos and all(v for v in gold if v is not None)
        status='full' if full else 'partial' if pos else 'outside'
        support[status]+=1
        split[part][status]+=1
        repeated=tuple(key(x)) in tokens
        support['text_previously_scored']+=int(repeated)
        support['full_new_text']+=int(full and not repeated)
        if trial is not None:
            for mode,v in trial.items():
                stress[mode].update(v)
        if pred is None:
            support['too_long']+=1
            continue
        outcomes={}
        for mode,proposal in pred.items():
            active,got=read(history,x,proposal,domain)
            authorized_route=active and mode!='unmodified'
            ready=active and len(got)==(4 if domain=='calendar' else 3)
            c=counts[mode]
            c['raw_routed']+=int(active)
            c[status+'_routed']+=int(authorized_route)
            c['shape_ready']+=int(ready)
            c[status+'_ready']+=int(ready and authorized_route)
            exact=True
            raw=True
            wrong_old=False
            foreign_hit=False
            if pos:
                for i,refs in enumerate(gold):
                    if refs is None:
                        continue
                    q=fields[mode][('date','time','name','location')[i]]
                    if not refs:
                        q['no_standard_value']+=1
                        q['unexpected_output']+=int(i in got)
                        continue
                    q['available']+=1
                    if i not in got:
                        q['missing']+=1
                        exact=raw=False
                        continue
                    j,value=got[i]
                    ok=N.equiv(i,value,refs) not in ('mismatch','absent')
                    raw=raw and value in refs
                    exact=exact and ok
                    q['right' if ok else 'wrong']+=1
                    c['slot_right' if ok else 'slot_wrong']+=1
                    if j<len(history):
                        foreign=bool(scope[j] and svc not in scope[j])
                        c['old_rows']+=1
                        c['old_right' if ok else 'old_wrong']+=1
                        if foreign:
                            c['cross_rows']+=1
                            c['cross_right' if ok else 'cross_wrong']+=1
                        wrong_old=wrong_old or not ok
                        foreign_hit=foreign_hit or (foreign and ok)
            if not pos:
                c['outside_old_rows']+=sum(j<len(history) for j,_ in got.values())
            joint=bool(full and ready and exact and authorized_route)
            risk=bool(full and ready and not exact and authorized_route)
            c['shape_exact']+=int(full and ready and exact)
            c['task_exact']+=int(joint)
            c['raw_exact']+=int(full and ready and raw and authorized_route)
            c['task_wrong']+=int(risk)
            c['full_missing']+=int(full and not (authorized_route and ready))
            c['full_new_exact']+=int(joint and not repeated)
            c['with_old_error']+=int(wrong_old)
            c['joint_and_cross_hit']+=int(joint and foreign_hit)
            split[part][mode+'_exact']+=int(joint)
            split[part][mode+'_wrong']+=int(risk)
            outcomes[mode]=(int(joint),int(risk),int(not pos and authorized_route))
        primary='precise' if domain=='calendar' else 'alias'
        for name,z in outcomes.items():
            for tag,v,b in zip(('exact','bad','outside'),z,outcomes[primary],strict=True):
                counts[name][tag+'_added_by_primary']+=int(b>v)
                counts[name][tag+'_removed_by_primary']+=int(b<v)
    if domain=='calendar':
        need(counts['precise']==counts['equivalent'])
    return dict(support=support,by=counts,fields=fields,intervention=stress,partitions=split)
