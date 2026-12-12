"""Executable protocol controls for local reference transactions. Only synthetic events."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import json
import os
from local_owner import Store, Epoch, Propensity, Inadmissible, digest, need, Q

E=Epoch('consumer','model',digest('enc'),1,2,('read','stop'),digest('task'), 'simulated_teacher')
OPTS=[('read',digest('read')),('stop',digest('stop'))]


def base(u,r,parents=()):
    u.allow('grant-'+r,'scope',digest(['permitted',r]))
    return u.begin(r,'grant-'+r,'scope','turn-'+r,digest(['pre',r]),digest(['body',r]),
                   OPTS,[Q,0],parents)


def propose(u,r,pid,pre,decision=None,status='complete'):
    u.attempt(r,pid,pre,E.model,digest(['wire',pid]))
    marker=u.item(pid,0,digest('text'))
    row=u.item(pid,1,digest(['item',pid]),proposal=('call','read',digest('read'),
                                                    digest(decision or [r,pid])))
    u.finish(pid,status,digest([marker,row]))


def run_record(u,r,parents=(),decision=None):
    pre=base(u,r,parents)
    pid='a-'+r
    propose(u,r,pid,pre,decision)
    u.terminal(r,[pid],pid)
    u.seal(r,[])


def use(u,pid,did,status='executed',pass_assessment=None):
    u.dispatch(did,pid,1,'call','read',digest('read'),digest('admit'),digest('authorized'))
    u.outcome(did,[pid,1,'call'],status,digest(['out',did]))
    if pass_assessment is not None:
        u.evaluate(did,'r',digest('read'),digest(['out',did]),pass_assessment,digest('grade'))


def observation(path,scenario):
    owner=Store(path,E)
    with owner.tx() as u:
        pre=base(u,'r')
        old='cancelled'
        propose(u,'r',old,pre,status='cancelled')
        pid='winner'
        u.attempt('r',pid,pre,E.model,digest('wire'))
        a=u.item(pid,0,digest('text'))
        b=u.item(pid,1,digest('item'),proposal=('call','read',digest('read'),digest('winner')))
        dispatches=[]
        if scenario=='prior_uncertain':
            use(u,old,'uncertain','unknown')
            dispatches.append('uncertain')
        if scenario=='prior_denied':
            use(u,pid,'denied','not_executed')
            dispatches.append('denied')
        if scenario=='duplicate_execution':
            use(u,pid,'previous')
            dispatches.append('previous')
        if scenario=='overlap':
            c=u.item(pid,2,digest('another'),proposal=('next','read',digest('read'),digest('next')))
            u.dispatch('other',pid,2,'next','read',digest('read'),digest('admit'),digest('authorized'))
            u.outcome('other',[pid,2,'next'],'executed',digest('anotherresult'))
            dispatches.append('other')
        if scenario!='none':
            use(u,pid,'run',pass_assessment={'handler_only':None,'failed_evaluation':False}.get(scenario,True))
            dispatches.append('run')
        need(not u.cut().rows, 'before completion')
        u.finish(pid,'complete',digest([a,b,c] if scenario=='overlap' else [a,b]))
        u.terminal('r',[old,pid],pid)
        before=u.cut()
        need(all(not x.verified and x.propensity is Propensity.UNKNOWN for x in before.rows),
             'BC before isolation')
        u.seal('r',dispatches)
    cut=owner.current()
    need(len(cut.rows)==(2 if scenario=='overlap' else 1),'winner filter')
    return sum(r.verified for r in cut.rows)


def negative(u,name):
    pre=base(u,'r')
    pid='p'
    if name=='grant_scope':
        u.begin('r2','grant-r','wrong','turn',digest('pre'),digest('body'),OPTS,[Q,0])
    if name=='support_order':
        u.begin('r2','grant-r','scope','turn',digest('pre'),digest('body'),OPTS[::-1],[Q,0])
    if name=='feature_type':
        u.begin('r2','grant-r','scope','turn',digest('pre'),digest('body'),OPTS,[False,0])
    if name=='pre_state':u.attempt('r',pid,digest('different'),E.model,digest('wire'))
    if name=='model':u.attempt('r',pid,pre,'other',digest('wire'))
    u.attempt('r',pid,pre,E.model,digest('wire'))
    if name=='position':u.item(pid,1,digest('first'))
    if name=='action':u.item(pid,0,digest('fake'),proposal=('call','stop',digest('read'),digest('bad')))
    if name=='body':u.item(pid,0,digest('fake'),proposal=('call','read',digest('stop'),digest('bad')))
    a=u.item(pid,0,digest('lead'))
    b=u.item(pid,1,digest('second'),proposal=('call','read',digest('read'),digest('decision')))
    if name=='call_reuse':
        u.item(pid,2,digest('third'),proposal=('call','read',digest('read'),digest('other')))
    if name=='partial':u.terminal('r',[pid],pid)
    if name=='finish':u.finish(pid,'complete',digest([b]))
    u.finish(pid,'complete',digest([a,b]))
    if name in ('retry_omitted','multiple_complete'):
        propose(u,'r','retry',pre)
        u.terminal('r',[pid] if name=='retry_omitted' else [pid,'retry'],pid)
    u.terminal('r',[pid],pid)
    if name=='late_item':u.item(pid,2,digest('late'))
    if name=='late_attempt':u.attempt('r','retry',pre,E.model,digest('retry'))
    if name=='wrong_call':
        u.dispatch('did',pid,1,'other','read',digest('read'),digest('admit'),digest('auth'))
    u.dispatch('did',pid,1,'call','read',digest('read'),digest('admit'),digest('auth'))
    if name=='receipt_omitted':u.seal('r',[])
    if name=='outcome_absent':u.seal('r',['did'])
    if name=='wrong_ordinal':u.outcome('did',[pid,0,'call'],'executed',digest('out'))
    u.outcome('did',[pid,1,'call'],'executed',digest('out'))
    if name=='conflict':u.outcome('did',[pid,1,'call'],'unknown',digest('out'))
    if name=='wrong_effect':u.evaluate('did','r',digest('stop'),digest('out'),True,digest('grade'))
    if name=='wrong_result':u.evaluate('did','r',digest('read'),digest('other'),True,digest('grade'))
    u.seal('r',['did'])
    if name=='late_dispatch':use(u,pid,'new')
    if name=='late_grade':u.evaluate('did','r',digest('read'),digest('out'),True,digest('grade'))
    if name=='evidence_alias':run_record(u,'alias',decision='decision')


def crash(path):
    s=Store(path,E)
    with s.tx() as u:
        run_record(u,'partial')
        os._exit(46)


def concurrent(path):
    store=Store(path,E)
    gate=Barrier(8)
    def worker(i):
        s=Store(path,E)
        gate.wait(timeout=10)
        with s.tx() as u:
            run_record(u,'same')
            run_record(u,'worker-'+str(i))
    with ThreadPoolExecutor(8) as pool:list(pool.map(worker,range(8)))
    initial=store.current()
    need(len(initial.rows)==9,'race')
    with store.tx() as u:
        run_record(u,'same')
    need(initial==store.current(),'replay')
    with store.tx() as u:
        run_record(u,'dependent',['same'])
        run_record(u,'fan-in',['dependent','worker-3'])
        run_record(u,'independent',['worker-3'])
    later=store.current()
    with store.tx() as u:u.withdraw('same')
    new=Store(path,E).current()
    need(len(new.rows)==9 and len(later.rows)==12,'transitive withdrawal')
    need({r.provider_attempt for r in later.rows}-{r.provider_attempt for r in new.rows}==
         {'a-same','a-dependent','a-fan-in'},'dependency identity')
    try:store.apply_current(later,lambda _:None)
    except Inadmissible:pass
    else:raise AssertionError('stale')
    try:
        with store.tx() as u:run_record(u,'same')
    except Inadmissible:pass
    else:raise AssertionError('resurrection')
    try:Store(path,replace(E,generation=2))
    except Inadmissible:pass
    else:raise AssertionError('epoch')
    proc=get_context('spawn').Process(target=crash,args=(path,))
    proc.start()
    proc.join(20)
    need(proc.exitcode==46 and Store(path,E).current()==new,'crash rollback')
    return dict(threads=8,common_deliveries=8,distinct_after_concurrent_writes=9,
                after_dependencies=12,after_withdrawal=9,crash_exit=proc.exitcode,
                stale_cut_rejected=True,reentry_rejected=True,wrong_epoch_rejected=True)


def main():
    with TemporaryDirectory() as d:
        root=Path(d)
        truth={s:int(s in ('passed','prior_denied')) for s in (
            'passed','prior_denied','none','prior_uncertain','duplicate_execution','overlap',
            'handler_only','failed_evaluation')}
        observed={k:observation(root/(k+'.db'),k) for k in truth}
        need(observed==truth,'verified outcomes')
        errors={}
        s=Store(root/'bad.db',E)
        for k in ('grant_scope','support_order','feature_type','pre_state','model','position',
                  'action','body','call_reuse','partial','finish','retry_omitted','multiple_complete',
                  'late_item','late_attempt','wrong_call','receipt_omitted','outcome_absent',
                  'wrong_ordinal','conflict','wrong_effect','wrong_result','late_dispatch',
                  'late_grade','evidence_alias'):
            first=s.current()
            try:
                with s.tx() as u:negative(u,k)
            except Inadmissible as exc:errors[k]=str(exc)
            else:raise AssertionError('accepted '+k)
            need(s.current()==first,'rollback')
        return dict(eligible_verified=observed,rejected_and_rolled_back=errors,
                    concurrent=concurrent(str(root/'race.db')))


if __name__=='__main__':print(json.dumps(main(),indent=2,sort_keys=True))
