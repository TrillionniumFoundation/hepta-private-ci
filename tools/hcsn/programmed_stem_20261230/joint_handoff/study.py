"""Synthetic integration, independent concurrent workers and interrupted commits."""
from contextlib import contextmanager
from dataclasses import asdict,replace
import json
import os
from pathlib import Path
import select
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from probe import Producer,Local,digest,ROWS
from binding import Gate,Order,Schedule,fingerprint
from ledger import Ledger,Ticket,Conflict,content_key,evidence

COMPILER=Path(sys.argv[1])
HOME=ROOT.parent
SOURCE=Schedule('synthetic.calendar',3,ROWS)
ASK=Order('Show my calendar tomorrow','2031-03-02',SOURCE)
OTHER=Order('Show my calendar on 2031-03-03','2031-03-03',SOURCE)
THIRD=Order('What is on my calendar on 2031-03-04?','2031-03-04',SOURCE)
ZH=replace(ASK,utterance='查看明天的日程')
PERMUTED=replace(ASK,source=replace(SOURCE,rows=ROWS[::-1]))
CHANGED=replace(SOURCE,revision=4,rows=((ROWS[0][0],'Amber Crown',ROWS[0][2]),)+ROWS[1:])
CORRECTED=replace(ASK,source=CHANGED)


def label(result):
    assert result['completed'] is False and result['execution']=='unobserved'
    assert result['authority']=='DENY_ALL' and result['external_actions']==0
    if result['status']=='unknown':
        assert result['answer'] is None and result['symbols'] is None and result['proof'] is None
        assert result['reason']
        return result['reason']
    assert result['status'] in ('stored','hypothesis') and result['answer']
    assert type(result['symbols']) is tuple and result['symbols'] and len(result['proof'])==64
    return result['status']


class Fault(Ledger):
    def _checkpoint(self,stage):
        if stage=='verified' and self.mode=='wait':
            print(json.dumps(dict(stage=stage,evidence=self.proof)),flush=True)
            if sys.stdin.readline()!='release\n':
                raise RuntimeError('barrier lost')
        if self.mode==stage and stage in ('written','committed'):
            print(json.dumps(dict(stage=stage,evidence=self.proof)),flush=True)
            # Terminate ONLY this disposable local test worker, skipping cleanup.
            os._exit(81 if stage=='written' else 82)


def child():
    mode,name,ticket=sys.argv[2:5]
    ticket=Ticket(**json.loads(ticket))
    db=Fault(HOME/name)
    db.mode=mode
    db.db.execute('PRAGMA cache_size=2')
    host=Local(COMPILER)
    packet=Producer().make(ticket.serial,ASK.utterance,SOURCE)
    db.proof=evidence(packet)
    result=db.submit(ticket,packet,host)
    view=db.view(ticket)
    print(json.dumps(dict(status=label(result),view=label(view),answer=view['answer'],
                          evidence=db.proof,calls=host.native.calls)),flush=True)
    host.owner.close()
    db.close()


def line(child):
    if not select.select([child.stdout],[],[],120)[0]:
        raise RuntimeError('worker stalled')
    raw=child.stdout.readline()
    if not raw:
        raise RuntimeError(child.stderr.read())
    return json.loads(raw)


@contextmanager
def worker(mode,name,ticket):
    with TemporaryDirectory(dir=HOME) as tmp:
        folder=Path(shutil.copytree(HOME/'template',Path(tmp),dirs_exist_ok=True))
        env=dict(os.environ,HEPTA_REPO_ROOT=str(folder),TMPDIR=str(folder))
        command=[sys.executable,'-IB','study.py',str(COMPILER),mode,name,json.dumps(asdict(ticket))]
        with subprocess.Popen(command,cwd=folder,env=env,stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) as child:
            try:
                yield child
            finally:
                if not child.stdin.closed:
                    child.stdin.close()


def release(child):
    child.stdin.write('release\n')
    child.stdin.flush()


def result(child,proof):
    data=line(child)
    if child.wait(timeout=60)!=0:
        raise RuntimeError(child.stderr.read())
    assert data.pop('evidence')==proof
    return data


def setup(name):
    db=Ledger(HOME/name,initialize=True)
    db.publish(SOURCE)
    ticket=db.register(ASK)
    return db,ticket


def conflicts(fn,*args):
    try:
        fn(*args)
    except Conflict as e:
        return str(e)
    raise AssertionError('expected host registration conflict')


def audit(db):
    assert db.db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    assert not db.db.execute('PRAGMA foreign_key_check').fetchall()
    events=db.db.execute('SELECT serial,k,generation,phase FROM events ORDER BY serial').fetchall()
    journal=db.db.execute('SELECT serial,transition FROM journal ORDER BY seq').fetchall()
    accepted=db.db.execute('SELECT serial FROM accepted ORDER BY serial').fetchall()
    assert [row[0] for row in accepted]==sorted(row[0] for row in journal if row[1]=='active')
    traces=[]
    for event in events:
        history=[step[1] for step in journal if step[0]==event['serial']]
        assert history[0]=='pending' and history[-1]==event['phase'] and history.count('active')<=1
        traces.append(dict(generation=event['generation'],history=history))
    return dict(events=len(events),accepted=len(accepted),transitions=len(journal),traces=traces)


def crash(stage,proof):
    name=stage+'.db'
    db,ticket=setup(name)
    db.close()
    path=HOME/name
    before=digest(path.read_bytes())
    with worker(stage,name,ticket) as proc:
        assert line(proc)==dict(stage=stage,evidence=proof)
        code=proc.wait(timeout=60)
    assert code==(81 if stage=='written' else 82)
    dirty=digest(path.read_bytes())!=before
    log=(HOME/(name+'-journal')).exists()
    db=Ledger(path)
    recovered=db.locate(ASK)
    assert recovered==ticket
    view=db.view(recovered)
    state=label(view)
    if state=='stored':
        assert view['proof']==proof and view['symbols']==('I_JUMP','I_WALK','I_WALK')
    assert state==('pending' if stage=='written' else 'stored')
    old=audit(db)['accepted']
    db.close()
    with worker('retry',name,ticket) as proc:
        retried=result(proc,proof)
    assert retried['status']==('hypothesis' if stage=='written' else 'duplicate')
    assert retried['calls']==(1128 if stage=='written' else 0)
    assert retried['view']=='stored' and retried['answer']=='Mira Lake'
    db=Ledger(path)
    report=audit(db)
    assert report['accepted']==1
    db.close()
    return dict(exitCode=code,fileChangedBeforeOpen=dirty,journalBeforeOpen=log,
                recovered=state,foundByContent=True,acceptedBeforeRetry=old,retry=retried,ledger=report)


def contention(proof):
    name='race.db'
    db,ticket=setup(name)
    db.close()
    with worker('wait',name,ticket) as one,worker('wait',name,ticket) as two:
        for proc in (one,two):
            assert line(proc)==dict(stage='verified',evidence=proof)
        for proc in (one,two):
            release(proc)
        outcomes=sorted([result(proc,proof) for proc in (one,two)],key=lambda d:d['status'])
    assert [r['status'] for r in outcomes]==['duplicate','hypothesis']
    assert all(r['calls']==1128 and r['view']=='stored' for r in outcomes)
    db=Ledger(HOME/name)
    report=audit(db)
    assert report['accepted']==1
    db.close()
    return dict(bothVerified=True,outcomes=outcomes,ledger=report)


def interruption(reason,proof,sender,host):
    name=reason+'.db'
    db,ticket=setup(name)
    with worker('wait',name,ticket) as proc:
        assert line(proc)==dict(stage='verified',evidence=proof)
        if reason=='invalid':
            assert db.publish(CHANGED,SOURCE)==1
            new=CORRECTED
        else:
            db.revoke(ticket)
            new=ASK
        release(proc)
        verdict=result(proc,proof)
    assert verdict['status']==reason and verdict['calls']==1128
    assert audit(db)['accepted']==0
    fresh=db.register(new,ticket)
    packet=sender.make(fresh.serial,new.utterance,new.source)
    item=db.submit(fresh,packet,host)
    assert label(item)=='hypothesis' and item['answer']==new.source.rows[0][1]
    report=audit(db)
    db.close()
    return dict(initial=verdict,reissued=item['answer'],ledger=report)


def coverage(sender,host):
    db=Ledger(HOME/'coverage.db',initialize=True)
    issues=[]
    issues.append(conflicts(db.register,ASK))
    db.publish(SOURCE)
    issues.append(conflicts(db.publish,CHANGED))
    old=Gate(host)
    first=None
    requests=[]
    for name,order in [('en',ASK),('absolute',OTHER),('question',THIRD),
                       ('zh',ZH),('permutation',PERMUTED)]:
        serial=old.open(order)
        try:
            ticket=db.register(order)
        except Conflict:
            ticket=None
        packet=sender.make(serial,order.utterance,order.source)
        baseline=old.submit(serial,packet)
        assert baseline['status']=='hypothesis'
        if name=='en':
            first=ticket
            a=packet
        if ticket is None:
            assert content_key(order)==first.key
            found=db.locate(order)
            assert found==first
            response=db.view(found)
            assert label(response)=='stored'
            state='merged'
        else:
            if name=='absolute':
                # The new serial is real and unused, but belongs to another event.
                wrong_target=label(db.submit(ticket,replace(a,request=ticket.serial),host))
                assert wrong_target=='task' and label(db.view(ticket))=='pending'
            response=db.submit(ticket,replace(packet,request=ticket.serial),host)
            state=label(response)
            assert state=='hypothesis'
        assert response['answer']==baseline['answer'] and response['symbols']==packet.symbols
        requests.append(dict(case=name,earlier=baseline['status'],now=state,sameAnswer=True))
    assert sum(r['now']=='merged' for r in requests)==2
    assert first and label(db.view(first))=='stored'
    issues.append(conflicts(db.register,ASK))
    issues.append(conflicts(db.register,ASK,first))
    assert label(db.submit(first,replace(a,request=1000),host))=='serial'
    assert label(db.submit(replace(first,serial=1000),replace(a,request=1000),host))=='superseded'
    assert label(db.submit(first,a,host))=='duplicate'
    # A new number in the old in-memory interface would have admitted the replay.
    serial=old.open(ASK)
    assert old.submit(serial,replace(a,request=serial))['status']=='hypothesis'
    # Reopening a fresh in-memory gate similarly reuses serial 1.
    fresh=Gate(host)
    assert fresh.submit(fresh.open(ASK),a)['status']=='hypothesis'
    db.close()
    with worker('retry','coverage.db',first) as proc:
        retry=result(proc,evidence(a))
    assert retry['status']=='duplicate' and retry['view']=='stored' and retry['calls']==0
    db=Ledger(HOME/'coverage.db')
    db.revoke(first)
    assert label(db.view(first))=='revoked'
    assert label(db.submit(first,a,host))=='revoked'
    issues.append(conflicts(db.register,ASK))
    again=db.register(ASK,first)
    issues.append(conflicts(db.revoke,first))
    assert label(db.submit(first,a,host))=='superseded'
    assert label(db.submit(again,a,host))=='serial'
    # Explicit renewal for identical content cannot distinguish freshly generated
    # bytes from an exact copy with the host's new serial.
    repeated=db.submit(again,replace(a,request=again.serial),host)
    assert label(repeated)=='hypothesis'
    assert evidence(sender.make(again.serial,ASK.utterance,SOURCE))==evidence(a)
    issues.append(conflicts(db.publish,replace(CHANGED,revision=3),SOURCE))
    issues.append(conflicts(db.publish,CHANGED,replace(SOURCE,rows=CHANGED.rows)))
    invalidated=db.publish(CHANGED,SOURCE)
    assert invalidated==3 and label(db.view(again))=='invalid'
    issues.append(conflicts(db.register,ASK,again))
    issues.append(conflicts(db.locate,ASK))
    issues.append(conflicts(db.register,CORRECTED,first))
    issues.append(conflicts(db.publish,SOURCE,CHANGED))
    fix=db.register(CORRECTED,again)
    assert label(db.submit(fix,replace(a,request=fix.serial),host))=='source'
    false=replace(a,request=fix.serial,revision=4,snapshot=fingerprint(CHANGED.rows))
    assert label(db.submit(fix,false,host))=='meaning'
    proper=sender.make(fix.serial,ASK.utterance,CHANGED)
    assert label(db.submit(fix,replace(proper,media=a.media),host))=='media'
    assert label(db.submit(fix,replace(proper,claims_completion=True),host))=='scope'
    assert label(db.view(fix))=='pending'
    accepted=db.submit(fix,proper,host)
    assert label(accepted)=='hypothesis' and accepted['answer']=='Amber Crown'
    assert label(db.view(again))=='superseded' and label(db.view(fix))=='stored'
    assert label(db.submit(fix,proper,host))=='duplicate'
    # An unselected row is unchanged but its generation was closed anyway.
    prior=Ticket(content_key(OTHER),1,2)
    assert label(db.view(prior))=='invalid'
    next_day=db.register(replace(OTHER,source=CHANGED),prior)
    stable=sender.make(next_day.serial,OTHER.utterance,CHANGED)
    assert label(db.submit(next_day,stable,host))=='hypothesis'
    report=audit(db)
    db.close()
    return dict(queries=requests,newCandidates=sum(r['now']=='hypothesis' for r in requests),
        earlierCandidates=sum(r['earlier']=='hypothesis' for r in requests),
        visibleCorrect=sum(r['sameAnswer'] for r in requests),otherValidTicket=wrong_target,
        oldGateRestart='hypothesis',oldGateRelabel='hypothesis',restart=retry,
        changedSerial='serial',changedTicketAndSerial='superseded',replay='duplicate',
        explicitRenewalSameBytes=label(repeated),hostConflicts=issues,
        correction=dict(closed=invalidated,blocked=['source','meaning','media','scope'],
                        old=a.place,new=accepted['answer'],unchangedReissued=stable.place),
        ledger=report)


def limits(sender,host):
    # Both sides see the wrong calendar. A persistence layer cannot fix that.
    db=Ledger(HOME/'wrong.db',initialize=True)
    db.publish(CHANGED)
    ticket=db.register(CORRECTED)
    packet=sender.make(ticket.serial,CORRECTED.utterance,CHANGED)
    response=db.submit(ticket,packet,host)
    assert label(response)=='hypothesis' and response['answer']!=SOURCE.rows[0][1]
    db.close()
    # Independent local copies made from a prior snapshot can each accept.
    db,ticket=setup('copy1.db')
    db.close()
    shutil.copyfile(HOME/'copy1.db',HOME/'copy2.db')
    packet=sender.make(ticket.serial,ASK.utterance,SOURCE)
    outcomes=[]
    for name in ('copy1.db','copy2.db'):
        db=Ledger(HOME/name)
        outcomes.append(label(db.submit(ticket,packet,host)))
        db.close()
    assert outcomes==['hypothesis']*2
    try:
        Ledger(HOME/'missing.db')
    except sqlite3.OperationalError:
        assert not (HOME/'missing.db').exists()
    else:
        raise AssertionError('missing log did not fail closed')
    return dict(wrongSharedSource=response['answer'],forkedLedgers=outcomes,missingFile='blocked')


def main():
    host=Local(COMPILER)
    sender=Producer()
    test=coverage(sender,host)
    proof=evidence(sender.make(1,ASK.utterance,SOURCE))
    race=contention(proof)
    pre=crash('written',proof)
    post=crash('committed',proof)
    stale=interruption('invalid',proof,sender,host)
    withdrawn=interruption('revoked',proof,sender,host)
    boundaries=limits(sender,host)
    host.owner.close()
    assert host.native.calls==host.sessions*1128
    print(json.dumps(dict(authority='DENY_ALL',external_actions=0,completed=False,
        execution='unobserved',coverage=test,race=race,beforeCommit=pre,afterCommit=post,
        sourceDuringCheck=stale,revokeDuringCheck=withdrawn,limits=boundaries,
        controller=digest(host.buffer),proposal=proof,lease=host.model.identity,
        driver=dict(proposals=sender.attempts,sessions=host.sessions,nativeCalls=host.native.calls,
                    tableCalls=sender.table.calls+sender.table.base.calls,composition=sender.model.audit())),
        sort_keys=True))


if __name__=='__main__':
    main() if len(sys.argv)==2 else child()
