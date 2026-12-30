"""Exploratory repair of the synthetic eligibility criterion, before transfer."""
from author import (ROOT,LOCK,sha256,need,plan,json,Engine,Table,workbook,environments,SHAPE,
                    empirical,objective,identity,authored,trace,wins,change,execute,direct)
from field import correct

LOCAL=(ROOT/'LOCAL_LOCK.json').read_bytes()
for filename,pin in json.loads(LOCAL).items():
    need(sha256((ROOT/filename).read_bytes()).hexdigest()==pin)


def refine():
    raw=(ROOT/'PLAN.json').read_bytes()
    need(raw==(json.dumps(plan(),sort_keys=True,indent=1)+'\n').encode())
    base=json.loads(raw)
    m=Engine()
    data=sum(environments(workbook.feedback(),m),[])
    head=Table()
    w=authored(base['sparse_plan'])
    prior=trace(data,head,w)
    log=[]
    for seat in range(SHAPE[0]):
        if w[seat].any():continue
        part=empirical(data,seat)
        floor=sum(not correct(x.old,y) for x,y in part if x.deny)
        k,cost=objective(part,True)
        if not k or cost[k]!=floor or cost.count(floor)!=1 or cost[0]<=floor:continue
        trial=w.copy()
        trial[seat,k]=16
        updated=trace(data,head,trial)
        delta=change(wins(data,prior),wins(data,updated))
        if delta[0]<1 or delta[1]:continue
        for (x,y),a,b in zip(data,prior,updated,strict=True):
            if x.deny or x.seat!=seat:need(a==b)
            else:need(correct(b,y))
        log.append(dict(row=seat,column=k,immutable_errors=floor,prior=identity(w),
                        after=identity(trial),gain_loss=delta))
        w=trial
        prior=updated
    choices=[int(row.argmax()) for row in w]
    need(all(execute(x,direct(x,choices))==z for (x,y),z in zip(data,prior,strict=True)))
    old=w.copy()
    for x in reversed(log):
        need(identity(old)==x['after'])
        old[x['row']]=0
        need(identity(old)==x['prior'])
    need(identity(old)==base['fingerprint'])
    bad=w.copy()
    fault=base['rollback'].copy()
    i=fault['seat']
    bad[i]=0
    bad[i,fault['op']]=16
    delta=change(wins(data,prior),wins(data,trace(data,head,bad)))
    need(delta[1]>0)
    fault.update(gain_loss=delta,before=identity(w),changed=identity(bad),restored=identity(w))
    bad[i]=w[i].copy()
    need(identity(bad)==identity(w) and trace(data,head,bad)==prior)
    return dict(schema='hepta.table_induce.local.v1',supplementary=True,
                lock=sha256(LOCAL).hexdigest(),parent=sha256(raw).hexdigest(),
                sparse_plan=choices,weights=w.tolist(),fingerprint=identity(w),undo=identity(old),
                new_writes=log,trigger_calls=head.calls,base_hits=base['base_hits'],
                edited_hits=sum(wins(data,prior)),first_plan=base['first_plan'],
                direct_plan=base['direct_plan'],ungated_plan=base['ungated_plan'],rollback=fault,
                authority='DENY_ALL',external_actions=0)


if __name__=='__main__':
    print(json.dumps(refine(),indent=1,sort_keys=True))
