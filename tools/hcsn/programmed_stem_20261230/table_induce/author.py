"""Enumerate the complete finite choices on three answer-only environments."""
from field import (ROOT,LOCK,json,sha256,need,digest,OPS,SHAPE,Table,Engine,zero,authored,identity,
                   choose,direct,execute,correct,environments,output_set)
import workbook


def empirical(batch,seat):
    return [(x,y) for x,y in batch if x.seat==seat]


def objective(pairs,guard):
    counts=[]
    for j in range(len(OPS)):
        hits=[correct(execute(x,0 if guard and x.deny else j),y) for x,y in pairs]
        counts.append(len(pairs)-sum(hits))
    best=min(range(len(OPS)),key=lambda j:(counts[j],int(j!=0),j))
    return best,counts


def trace(batch,head,w):
    return [execute(x,choose(head,x,w)) for x,y in batch]


def wins(batch,outputs):
    return [correct(pred,y) for (_,y),pred in zip(batch,outputs,strict=True)]


def change(before,after):
    return [sum(not a and b for a,b in zip(before,after,strict=True)),
            sum(a and not b for a,b in zip(before,after,strict=True))]


def plan():
    m=Engine()
    books=list(environments(workbook.feedback(),m))
    batch=sum(books,[])
    head=Table()
    first,direct_best,free,logs=[],[],[],[]
    current=zero()
    root=trace(batch,head,current)
    need(root==[x.old for x,_ in batch])
    prior=root
    visits=0
    for seat in range(SHAPE[0]):
        part=empirical(batch,seat)
        arm,cost=objective(part,True)
        basic,one=objective(empirical(books[0],seat),True)
        unguarded,raw=objective(part,False)
        visits+=len(OPS)*(2*len(part)+len(empirical(books[0],seat)))
        first.append(basic)
        direct_best.append(arm)
        free.append(unguarded)
        accepted=bool(arm and cost[arm]==0 and cost.count(0)==1 and cost[0]>0)
        before=identity(current)
        next_values=prior
        delta=[0,0]
        affected=0
        if accepted:
            test=current.copy()
            test[seat,arm]=16
            need((test!=current).sum()==1)
            trial=trace(batch,head,test)
            delta=change(wins(batch,prior),wins(batch,trial))
            for (x,y),a,b in zip(batch,prior,trial,strict=True):
                if x.seat!=seat or x.deny:need(a==b)
                if x.seat==seat and not x.deny:need(choose(head,x,test)==arm)
                affected+=a!=b
            accepted=delta[0]>0 and delta[1]==0
            if accepted:
                current=test
                next_values=trial
        logs.append(dict(seat=seat,n=len(part),eligible=sum(not x.deny for x,y in part),
                         first_errors=one,errors=cost,without_guard_errors=raw,
                         candidate=arm,accepted=accepted,gain_loss=delta,changed=affected,
                         old=before,new=identity(current)))
        prior=next_values
    sparse=[int(row.argmax()) for row in current]
    need(identity(authored(sparse))==identity(current))
    for (x,y),out in zip(batch,prior,strict=True):
        need(out==execute(x,direct(x,sparse)))
    incorrect=None
    baseline=wins(batch,prior)
    for i,k in enumerate(sparse):
        if not k:continue
        for wrong in range(1,len(OPS)):
            if wrong==k:continue
            trial=current.copy()
            trial[i]=0
            trial[i,wrong]=16
            bad=trace(batch,head,trial)
            diff=change(baseline,wins(batch,bad))
            if not diff[1]:continue
            incorrect=dict(seat=i,op=wrong,gain_loss=diff,changed=identity(trial),
                           before=identity(current),rejected=True)
            trial[i]=current[i].copy()
            need(identity(trial)==incorrect['before'] and trace(batch,head,trial)==prior)
            incorrect['restored']=identity(trial)
            break
        if incorrect:break
    restore=current.copy()
    for edit in reversed(logs):
        need(identity(restore)==edit['new'])
        if edit['accepted']:restore[edit['seat']]=0
        need(identity(restore)==edit['old'])
    need(trace(batch,Table(),restore)==root and identity(restore)==identity(zero()))
    # The same early observations can be compatible with inequivalent program functions.
    counterexamples=[]
    for x,y in books[0]:
        if x.deny:continue
        for j,k in [(1,4),(2,6),(3,7)]:
            if not (x.outputs[j] and x.outputs[k]):continue
            if output_set(x.outputs[j])!=y or output_set(x.outputs[k])!=y:continue
            separated=[]
            for book in books[1:]:
                for u,z in book:
                    if u.seat!=x.seat or u.deny:continue
                    if u.outputs[j] and u.outputs[k] and output_set(u.outputs[j])!=output_set(u.outputs[k]):
                        separated.append([int(output_set(u.outputs[j])==z),int(output_set(u.outputs[k])==z)])
            if separated:
                counterexamples.append(dict(seat=x.seat,programs=[j,k],later_hits=separated))
    return dict(schema='hepta.table_induce.plan.v1',lock=sha256(LOCK).hexdigest(),
          authority='DENY_ALL',external_actions=0,source='controlled_workbook_only',shape=SHAPE,
          feedback=len(batch),environments=len(books),feedback_identity=digest([[y for q,y in v] for h,r,v in workbook.feedback()]),
          ops=OPS,first_plan=first,direct_plan=direct_best,ungated_plan=free,sparse_plan=sparse,
          weights=current.tolist(),fingerprint=identity(current),undo=identity(restore),writes=int((current!=0).sum()),
          base_hits=sum(wins(batch,root)),edited_hits=sum(baseline),direct_hits=sum(correct(execute(x,direct(x,direct_best)),y) for x,y in batch),
          single_hits=sum(correct(execute(x,direct(x,first)),y) for x,y in batch),
          evaluated_candidates=visits,logs=logs,rollback=incorrect,counterexamples=counterexamples,
          authorship_calls=head.calls,clock=m.identity())


if __name__=='__main__':
    print(json.dumps(plan(),sort_keys=True,indent=1))
