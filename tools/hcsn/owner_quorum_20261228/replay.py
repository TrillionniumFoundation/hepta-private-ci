"""Join the real two-message transcript with the exact previous POWER transition in a disposable copy."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

from prepare import PREVIOUS,REPORT,profile,parse
from transcript import transcript,messages
from client import resolve
from witness import raw,tag,need,sha256,exclusive,latest,request,enroll,compare

PLUS=Path(os.environ.get('POWER_PLUS',REPORT.parents[1]/'tools/hcsn/owner_wideplus_20261228')).resolve()
sys.path.insert(0,str(PLUS))
from whole import check_all
from gap import classify


def verified(models,supplement):
    r=parse(PREVIOUS/'POWER.json')
    raw_receipt=(PREVIOUS/'VERIFIED.json').read_bytes()
    need(sha256(raw_receipt).hexdigest()=='0e3e69de41af9db3162b02ef5e1a8fc30f93249ea6680b59b2fa5af57e8988a2',
         'previous physical reconstruction')
    data={}
    detail=check_all('BRIDGE',models,supplement,r,capture=data)
    need(detail['passed'] and detail==json.loads(raw_receipt)['state_reconstruction'],'same numerical states')
    return data,detail['state_sha256']


def drive(folder,data,p,session,ticket):
    old,new=p['old'],p['new']
    frozen=dict(scope='denoland/deno:254549617',window=[1,2,8,9],history=old['journal'],prior=old['frame'],
                floor=old['anchor'],pending=new['intent'],from_id=old['identity'],to_id=new['identity'])
    files={'actual/old.journal':data[8][1],'actual/8.frame':data[8][0],
           'actual/9.intent':data[9][2],'actual/journal':data[9][1],
           'supervisor/pending':raw(dict(floor=frozen,ticket=ticket,session=session,stream=p['stream']))}
    for part in ('actual','supervisor'):
        (folder/part).mkdir(mode=0o700)
    for file,content in files.items():
        (folder/file).write_bytes(content)
    need(classify(folder/'actual',frozen)['expected_witness']==new['frame'],'gap')


def snapshot(base,folders=('actual','supervisor')):
    return {str(f.relative_to(base)):(sha256(f.read_bytes()).hexdigest(),f.stat().st_mtime_ns)
            for group in folders for f in (base/group).iterdir() if f.is_file()}


def rollback(base):
    # Restore only these disposable data files to their previous state. Original records stay read-only.
    (base/'actual/9.frame').unlink()
    (base/'supervisor/closed').unlink()


def expect_hold(base,invoke,expected):
    before=snapshot(base)
    try:
        status=invoke()
    except (ValueError,KeyError):
        status='rejected'
    need(status==expected and snapshot(base)==before,('expected hold',expected,status))
    return status


def remote_replay(root,data,p):
    # Collect both actual operator responses first. Reconcile locally, after the remote test has ended.
    (a,x),(b,y)=messages()
    session=b['session']
    drive(root,data,p,session,b['ticket'])
    def delivery(result):
        def deliver(q,read_only):
            need(tag(q)==result['query'],'unmatched transcript')
            return result
        return deliver
    first=resolve(root,p,session,a['ticket'],a['challenge'],classify,delivery(x['answer']))
    image=root/'actual/9.frame'
    closed=root/'supervisor/closed'
    expected=closed.read_bytes()
    need(first=='recorded' and image.read_bytes()==data[9][0],'first')
    rollback(root)
    stale=expect_hold(root,lambda:resolve(root,p,session,b['ticket'],b['challenge'],classify,lambda *_:x['answer']),'rejected')
    second=resolve(root,p,session,b['ticket'],b['challenge'],classify,delivery(y['answer']))
    need(second=='repair-only' and image.read_bytes()==data[9][0] and closed.read_bytes()==expected,
         'no new authorization')
    return dict(kind='post hoc local recovery using the two actual job messages',
                first=first,stale_first_reply=stale,after_local_rollback=second,
                restored_frame=sha256(image.read_bytes()).hexdigest(),marker_matches=True)


def controls(root,data,p):
    session=tag(['local',tag(p)])
    ticket=tag(['trial',session])
    drive(root,data,p,session,ticket)
    third=root/'third'
    enroll(third,p,session)
    report={}
    def deliver(q,read_only):
        if read_only:
            # Never recreate a missing witness from local confirmation.
            with exclusive(third) as fd:
                head=latest(third,p,session,fd)
                need(tag(head)==tag(q['candidate']),'witness regressed')
                return dict(status='already',session=session,challenge=q['challenge'],query=tag(q),
                            seq=9,tip=tag(head),ticket=head['ticket'],stream=p['stream'])
        return compare(third,p,session,q)
    def call(i,send=deliver,expected_ticket=ticket):
        return resolve(root,p,session,expected_ticket,tag(['private',i]),classify,send)
    def unavailable(*_):
        raise TimeoutError
    def lost(q,closed):
        reply=deliver(q,closed)
        need(reply['status']=='stored','wrong loss barrier')
        raise TimeoutError
    def delay(i):
        return expect_hold(root,lambda:call(i,unavailable),'defer')
    report['no_request']=delay(1)
    need(not (third/'9.json').exists(),'premature admission')
    report['lost_after_commit']=expect_hold(root,lambda:call(2,lost),'defer')
    witness=snapshot(root,['third'])
    report['partitioned_retries']=[delay(i) for i in range(3,6)]
    need(snapshot(root,['third'])==witness,'duplicate commit')
    report['rejoin']=call(6)
    need(report['rejoin']=='repair-only','lost reply')
    report['local_repeat']=expect_hold(root,lambda:call(7),'unchanged')
    report['partition_when_closed']=delay(8)
    # Supervisory-only rollback. Frame remains. Exact third-site state is required.
    (root/'supervisor/closed').unlink()
    report['supervisor_only']=call(9)
    # Primary-only rollback. Local durable confirmation contradicts a missing linked witness.
    frame=root/'actual/9.frame'
    frame.unlink()
    report['primary_only']=expect_hold(root,lambda:call(10),'rejected')
    (root/'supervisor/closed').unlink()
    report['both_and_partition']=delay(11)
    report['both_and_rejoin']=call(12)
    need(report['supervisor_only']==report['both_and_rejoin']=='repair-only' and
         frame.read_bytes()==data[9][0] and snapshot(root,['third'])==witness,'double rollback')
    # Control: even a true reversion of C cannot be repaired from A and B after local closure.
    (third/'9.json').unlink()
    report['external_only']=expect_hold(root,lambda:call(13),'rejected')
    need(not (third/'9.json').exists(),'must not reconstruct independent domain')
    # Pair controls: either surviving local marker is enough to forbid a fresh compare-and-store.
    final_frame=frame.read_bytes()
    frame.unlink()
    report['primary_and_external']=expect_hold(root,lambda:call(19),'rejected')
    frame.write_bytes(final_frame)
    (root/'supervisor/closed').unlink()
    report['supervisor_and_external']=expect_hold(root,lambda:call(20),'rejected')
    need(not (third/'9.json').exists(),'must not bootstrap from a local frame')
    # All evidence, including the supposedly external monotonic file, is now reverted.
    frame.unlink()
    report['all_three_reverted']=call(14)
    need(report['all_three_reverted']=='recorded','negative control')
    rollback(root)
    # A different transaction ID on the same historical slot must never win.
    state=root/'supervisor/pending'
    before=state.read_bytes()
    record=json.loads(before);record['ticket']=tag('new ticket')
    state.write_bytes(raw(record))
    report['wrong_local_ticket']=expect_hold(root,lambda:call(15),'rejected')
    report['new_ticket_old_slot']=expect_hold(root,lambda:call(18,expected_ticket=record['ticket']),'rejected')
    state.write_bytes(before)
    # Returning to the pre-journal window does not authorize an append.
    journal=root/'actual/journal'
    journal.write_bytes(data[9][1][:176])
    report['no_journal_suffix']=expect_hold(root,lambda:call(16),'prior-journal-required')
    journal.write_bytes(data[9][1][:-1])
    report['torn_local']=expect_hold(root,lambda:call(17),'rejected')
    return report


def evaluate(root,models,supplement):
    p=profile()
    accepted=transcript()
    data,digest=verified(models,supplement)
    with tempfile.TemporaryDirectory(dir=root) as base:
        replay=remote_replay(Path(base),data,p)
    with tempfile.TemporaryDirectory(dir=root) as base:
        tests=controls(Path(base),data,p)
    return dict(external_tip=accepted['bound_tip'],historical_state_sha256=digest,remote_replies=replay,
                isolated_controls=tests,new_model_updates=0,new_production_commits=0,issued_authority=False,
                third_site_trusted=True,all_sites_rollback_protection=False)


if __name__=='__main__':
    x=argparse.ArgumentParser(description=__doc__)
    x.add_argument('models',type=Path)
    x.add_argument('supplement',type=Path)
    a=x.parse_args()
    print(json.dumps(evaluate(Path.cwd(),a.models,a.supplement),indent=2))
