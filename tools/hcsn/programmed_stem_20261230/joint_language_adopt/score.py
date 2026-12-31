"""Independent read of sealed policy. No gate decisions made here."""
from pathlib import Path
import json,sys,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
import adopt as a


def route(owner,name,root,candidate,enabled,wrong):
    initial=owner.epoch
    # Negative controls. The permissive mismatch in the score table is a *separate* counterfactual.
    bad=[
        (initial+1,name,name,root,candidate),
        (initial,name,wrong,root,candidate),
        (initial,name,name,'unknown',candidate),
        (initial,name,name,root,candidate[:-1]),
        (initial,wrong,wrong,root,candidate)]
    for args in bad:
        a.rejects(owner.stage,*args)
    a.rejects(owner.read,initial,name,wrong)
    a.rejects(owner.read,initial,'unknown','unknown')
    if not enabled:
        a.rejects(owner.stage,initial,name,name,root,candidate)
        assert owner.epoch==initial and owner.read(initial,name,name)==owner.parent
        return 8
    owner.stage(initial,name,name,root,candidate)
    a.rejects(owner.read,initial,name,name)
    a.rejects(owner.stage,owner.epoch,name,name,root,candidate)
    assert owner.read(owner.epoch,name,name)==candidate
    return 9


def score_model(work,seed,seal,clock,ref,k,h,direct,old,books):
    root=a.parent(work,seed,ref)
    base=a.Model(root,clock,True)
    pool=a.Model(a.pooled(k,root,h),clock)
    assert pool.identity==seal['pooled'] and base.identity==seal['parent']
    ok=seal['policy']['approved']
    records=seal['books']
    table={x:(records[x]['image']['raw'],records[x]['approved']) for x in a.NAMES}
    account=a.Owner(root,table)
    candidates={}
    rejected=0
    for name in a.NAMES:
        candidates[name]=candidate=k.combine(root,h[name],59392)
        assert candidate==a.raw_join(root,direct[name]) and a.sha(candidate)==table[name][0]
        other=str(a.WINDOW[name]['wrong'])
        rejected+=route(account,name,a.sha(root),candidate,table[name][1],other)
    assert a.sha(account.read(account.epoch,'parent','parent'))==seal['parent']['raw']
    report={}
    drift={}
    original=base.assess(old,('wb8',))
    assert original['wb8']==ref['scores']['test']['runs'][seed]['scores']['d8']
    control=original['kn8']
    mixed_old=pool.assess(old)['kn8']
    local_old=a.Model(account.read(account.epoch,'parent','parent'),clock).assess(old)['kn8']
    assert control==local_old
    for name in a.NAMES:
        data=books[name]
        x,y,n,_=data
        enabled=table[name][1]
        other=str(a.WINDOW[name]['wrong'])
        forecast=base.assess(data,('wb4','wb8'),k)
        target=a.Model(candidates[name],clock,True)
        assert target.identity==records[name]['image']
        force=target.assess(data,('wb8','bi'),k)
        # Direct control from raw observed shifts and the old image, never from the HIA child.
        xx=a.radix.direct(x.reshape(-1,64))
        baseline=a.Model(a.raw_join(root,direct[name]),clock).assess((x,y,n,xx))['kn8']
        assert force['kn8']==baseline
        chosen=a.Model(account.read(account.epoch,name,name),clock).assess(data)['kn8']
        assert chosen==(force if enabled else forecast)['kn8']
        mismatch=a.Model(candidates[other],clock).assess(data)['kn8']
        mixed=pool.assess(data)['kn8']
        shadow_old=target.assess(old)['kn8']
        drift[name]=dict(force=shadow_old,delta=a.difference(shadow_old,control))
        rows=dict(local_gate=chosen,local_force=force['kn8'],frozen_kn8=forecast['kn8'],
                  direct_same=baseline,direct_gate=baseline if enabled else forecast['kn8'],
                  mismatch_force=mismatch,edited_bigram=force['bi'],frozen_wb4=forecast['wb4'],
                  frozen_wb8=forecast['wb8'],edited_wb8=force['wb8'],pooled_force=mixed,
                  pooled_gate=mixed if ok else forecast['kn8'])
        report[name]=dict(enabled=enabled,scores=rows,delta=a.difference(chosen,forecast['kn8']),
                         native=dict(before=forecast['native'],after=force['native']))
    e=account.epoch
    for name in reversed(a.NAMES):
        if table[name][1]:
            account.withdraw(account.epoch,name)
            a.rejects(account.withdraw,account.epoch,name)
            rejected+=1
    assert not account.local
    for name in a.NAMES:
        if table[name][1]:
            a.rejects(account.read,e,name,name)
            rejected+=1
        rollback=a.Model(account.read(account.epoch,name,name),clock).assess(books[name])['kn8']
        row=report[name]['scores']
        assert rollback==row['frozen_kn8']
        row['rollback']=rollback
        assert set(row)==set(a.REG['arms'])
        if table[name][1]:
            account.stage(account.epoch,name,name,a.sha(root),candidates[name])
            assert a.Model(account.read(account.epoch,name,name),clock).assess(books[name])['kn8']==row['local_force']
            account.withdraw(account.epoch,name)
    assert not account.local and account.epoch==4*e
    assert a.parent(work,seed,ref)==root
    return dict(books=report,active=e,epoch=account.epoch,blocked=rejected,
        retention=dict(frozen=control,routed=local_old,forced=drift,pooled_force=mixed_old,
                       pooled_gate=mixed_old if ok else control,pooled_delta=a.difference(mixed_old,control)))


def summary(result):
    bybook={}
    for name in a.NAMES:
        views=[v['books'][name] for v in result.values()]
        arms={arm:a.means(v['scores'][arm] for v in views) for arm in a.REG['arms']}
        bybook[name]=dict(arms=arms,enabled=sum(v['enabled'] for v in views),
                         delta=a.difference(arms['local_gate'],arms['frozen_kn8']),
                         matched_minus_mismatch=a.difference(arms['local_force'],arms['mismatch_force']))
    indices={arm:a.means(v['arms'][arm] for v in bybook.values()) for arm in a.REG['arms']}
    all_rows=[w for v in result.values() for w in v['books'].values()]
    direct=[v['delta']['brier'] for v in all_rows]
    q=[z for v in all_rows for z in v['native'].values()]
    ret={tag:a.means(v['retention'][tag] for v in result.values())
         for tag in ('frozen','routed','pooled_gate','pooled_force')}
    return dict(books=bybook,grand=indices,retention=ret,
        counts=dict(enabled=sum(v['enabled'] for v in all_rows),rejected=sum(v['blocked'] for v in result.values()),
                    won=sum(x<0 for x in direct),lost=sum(x>0 for x in direct),same=sum(x==0 for x in direct)),
        all_books_better=all(v['delta']['brier']<0 for v in bybook.values()),
        hia=dict(rows=sum(v['count'] for v in q),max_abs=max(v['max_abs'] for v in q),
                 max_norm_error=max(v['max_norm_error'] for v in q),changes=sum(v['differences'] for v in q),
                 uncertain=sum(v['uncertain'] for v in q)))


def run(work,digest):
    raw=(a.D/'SEALED.json').read_bytes()
    if a.sha(raw)!=digest:
        raise ValueError('unconfirmed decision')
    seal=json.loads(raw)
    assert {p:a.sha((a.D/p).read_bytes()) for p in a.FILES}==seal['files']
    ref=a.setup(work)
    code,identity=a.v.measure(work,ref)
    assert identity==seal['projection']
    clock=a.radix.Clock(code)
    result={}
    with tempfile.TemporaryDirectory(dir=a.D) as target:
        k=a.na.Native(work,Path(target),code)
        assert k.identity==seal['program']
        h,direct=a.cached_deltas(k,clock,work,seal)
        old=a.chapter(work,clock,ref,'test')
        books={name:a.batch(clock,a.select(work,name,'blind'))[0] for name in a.NAMES}
        for seed in ref['edits']:
            result[seed]=score_model(work,seed,seal['models'][seed],clock,ref,k,h,direct,old,books)
            print('scored',seed,file=sys.stderr,flush=True)
    return dict(admission=digest,models=result,summary=summary(result))


if __name__=='__main__':
    sys.stdout.buffer.write(a.blob(run(Path(sys.argv[1]).resolve(),sys.argv[2])))
