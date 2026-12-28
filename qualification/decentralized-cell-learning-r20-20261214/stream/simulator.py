"""Grouped predict-before-learn on the actual R15 supervised CLI, with task and source removal."""
from live import *
import argparse,time

def serve(store,x,xt,groups,shards,mode):
    assert mode in ('all','won')
    audit={}
    journal=[]
    selected={}
    observed=set()
    tested=set()
    train_controls={}
    def batch(s,i):
        assert i in tested, 'attempted to open an unpredicted cohort'
        return [q for q in shards[s,i] if mode=='all' or q['ok']]
    def add(s,i,check=False):
        rows=batch(s,i)
        if not rows:return
        ev,fb=events(x[i],rows)
        if check:
            store.ask('terminal',s,i,expect=False,outcomes=fb)
            # A conflicting duplicate makes this entire mixed batch fail.
            wrong=dict(ev[0],action='wait' if ev[0]['action']=='include' else 'include')
            store.ask('observe',s,i,expect=False,events=ev+[wrong])
        store.observe(s,i,ev)
        if check:
            assert store.ask('observe',s,i,events=ev)==0
            before=store.read([x[i]])
            store.ask('terminal',s,i,expect=False,outcomes=[dict(fb[0],anchor=ev[1]['id'])])
        store.feedback(s,i,fb)
        if check:
            assert store.ask('terminal',s,i,outcomes=fb)==0
            after=store.read([x[i]],1)
            assert before['model']==after['model'] and before['pred']==after['pred']
            assert before['terminals']!=after['terminals']
            audit.update(no_anchor_rejected=True,mixed_batch_rejected=True,
                         duplicate_idempotent=True,non_anchor_rejected=True,
                         model_unchanged_by_feedback=True,before=before,after=after)
    for index,(z,tasks) in enumerate(groups):
        assert z not in observed and tested.isdisjoint(tasks)
        assert not any(i in tasks for s,i in store.m.parts)
        prior=store.read([z],reader=index%2)
        assert prior['count']==14*sum(t[0] for t in prior['terminals'])
        assert prior['count']==14*sum(len(v) for v in selected.values())
        control=store.m.controls(z)
        # Freeze a prediction for every member before examining the current group's teacher targets.
        log=dict(group=index,tasks=tasks,prior=prior,controls=control,
                 prior_labels=fingerprint(sorted((s,i,len(v)) for (s,i),v in selected.items())))
        tested.update(tasks)
        journal.append(log)
        for i in tasks:
            train_controls[i]=dict(primary=prior['pred'][0],**control)
            for s in range(4):
                store.authorize(s,i)
                add(s,i,not audit)
                selected[s,i]=batch(s,i)
        observed.add(z)
        log['committed']=store.m.count
        if index%10==0:print('stream',mode,index,store.m.count,flush=True,file=sys.stderr)
    assert len(journal)==68 and tested==set(range(74))
    assert {k for k,v in selected.items() if v}==set(store.m.parts)
    full=store.read(xt)
    assert full==store.read(xt,1)
    held=[dict(primary=p,**store.m.controls(z)) for z,p in zip(xt,full['pred'])]
    assert not any(i>=74 for s,i in store.m.parts)
    all0=store.read(x[:37])
    all1=store.read(x[37:])
    store.restart()
    assert full==store.read(xt,1)
    audit['clean_restart']=True
    def restore(parts):
        for s,i in parts:
            store.authorize(s,i)
            add(s,i)
        again=store.read(xt)
        for k in ('model','pred','terminals','count'):assert full[k]==again[k]
        assert again['revisions']!=full['revisions']
        assert all0['pred']==store.read(x[:37])['pred']
        assert all1['pred']==store.read(x[37:])['pred']
        return again['revisions']
    def remove(parts):
        for s,i in parts:store.withdraw(s,i)
        cut=store.read(xt,1)
        n=sum(len(selected[k]) for k in parts)
        assert full['count']-cut['count']==14*n
        assert cut['terminals']!=full['terminals']
        return dict(removed_episodes=n,cut=cut,restored_revisions=restore(parts))
    # The first committed group containing any outcome is chosen without inspecting test results.
    target=next(i for _,tasks in groups for i in tasks if any(selected[s,i] for s in range(4)))
    audit['task_index']=target
    audit['task_withdraw']=remove([(s,target) for s in range(4)])
    audit['sources']=[]
    for s in range(4):
        print('retire',mode,s,file=sys.stderr,flush=True)
        record=remove([(s,i) for i in range(74)])
        assert record['cut']['terminals'][s]==[0,0,0]
        audit['sources'].append(record)
    audit['final']=store.read(xt)
    report={}
    for s in range(4):
        rows=[r for i in range(74) for r in selected[s,i]]
        report[str(s)]=dict(episodes=len(rows),successes=sum(r['ok'] for r in rows),
                            assistant_turns=sum(r['turns'] for r in rows),maximum=max(r['turns'] for r in rows),
                            overflow=sum(r['turns']>64 for r in rows),excess=sum(max(0,r['turns']-64) for r in rows))
    return dict(mode=mode,domain=DOMAIN,schema=SCHEMA,arrival=journal,train=train_controls,
                holdout=held,full=full,audit=audit,source_totals=report,
                permutation=PERM.tolist(),teacher_input_sha=fingerprint([shards[s,i] for s in range(4) for i in range(74)]))

def run(repo,mode):
    t=time.perf_counter()
    s,x,xt,groups,shards=dataset(repo)
    ready=time.perf_counter()
    with session() as store:
        result=serve(store,x,xt,groups,shards,mode)
    end=time.perf_counter()
    result['meter']=dict(cli_segments=store.meter,
                         input_wall_s=round(ready-t,5),session_wall_s=round(end-ready,5))
    return result

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['all','won'])
    p.add_argument('--repo',type=Path,required=True)
    p.add_argument('--verify',action='store_true')
    args=p.parse_args()
    out=run(args.repo,args.mode)
    if args.verify:
        old=json.loads((HERE/('raw_'+args.mode+'.json')).read_text())
        out.pop('meter')
        old.pop('meter')
        assert json.loads(json.dumps(out))==old
        print('verified',args.mode)
    else:print(json.dumps(out,separators=(',',':'),sort_keys=True))
