"""Offline SQLite commit-boundary test for the two-slot Qt draft desk.

No edits to the desk, its worker file or its production environment. The test
worker wraps its own connection, pauses once, and is killed by its own parent.
Only the original, uninstrumented worker handles restart and reconciliation.
"""
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

HERE=Path(__file__).resolve().parent
POINTS=('before_commit','after_commit_before_reply')


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def compact(value):
    return json.dumps(value,separators=(',',':'),sort_keys=True,allow_nan=False).encode('ascii')


def probe_worker(layout, target, point):
    """Only used as the private test child, under the same offscreen renderer."""
    check(point in POINTS and 1<=target<=5 and layout in ('desktop','narrow'),'probe coordinates')
    check(os.getenv('QT_QPA_PLATFORM')=='offscreen' and os.getcwd()==os.getenv('HOME') and
          Path('probe.json').read_bytes()==compact([layout,target,point]), 'test fixture')
    spec=importlib.util.spec_from_file_location('local_worker',HERE/'qt_intent_worker.py')
    worker=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(worker)
    original=worker.connect

    class PauseAtCommit:
        def __init__(self):
            self.connection=original()

        def __getattr__(self,name):
            return getattr(self.connection,name)

        def barrier(self,where):
            if point==where:
                print(json.dumps({'test_only':where,'in_transaction':self.connection.in_transaction}),
                      flush=True)
                # The transition has not returned to the Qt slot. There is no normal receipt.
                sys.stdin.buffer.read(1)
                raise RuntimeError('test worker resumed unexpectedly')

        def commit(self):
            c=self.connection
            if worker.head(c)[1]!=target:
                return c.commit()
            check(c.in_transaction and c.execute('SELECT max(rev) FROM audit').fetchone()[0]==target,
                  'mutation and audit must precede commit')
            self.barrier('before_commit')
            c.commit()
            self.barrier('after_commit_before_reply')

    worker.connect=PauseAtCommit
    worker.start(layout)


if __name__=='__main__' and sys.argv[1:2]==['--probe-worker']:
    probe_worker(sys.argv[2],int(sys.argv[3]),sys.argv[4])
    raise SystemExit(0)


import subprocess
import qt_intent as q

NAMES=('AddToPlaylist','BookRestaurant','GetWeather','PlayMusic',
       'RateBook','SearchCreativeWork','SearchScreeningEvent')


def script(i,j):
    # The second draft reverses the first. Equal labels are two distinct slot selections.
    actions=[NAMES[i],NAMES[j],'Stage','Cancel','Reset',NAMES[j],NAMES[i],'Stage']
    states=[(1,0,'empty',None,None),(1,1,'partial',i,None),(1,2,'ready',i,j),
            (1,3,'staged',i,j),(1,4,'cancelled',None,None),(2,5,'empty',None,None),
            (2,6,'partial',j,None),(2,7,'ready',j,i),(2,8,'staged',j,i)]
    return actions,states


def prepare(desk,action,after):
    return dict(layout=desk.layout,before=list(desk.row),after=list(after),
                action=action,packet=desk.packet(action))


def interrupt(root, layout, target, point, actions, states):
    (root/'probe.json').write_bytes(compact([layout,target,point]))
    temp=str(root)
    env=dict(HOME=temp,QT_QPA_PLATFORM='offscreen',QT_ACCESSIBILITY='0',
             XDG_RUNTIME_DIR=temp,XDG_CACHE_HOME=temp,XDG_CONFIG_HOME=temp,
             XDG_DATA_HOME=temp,TMPDIR=temp,LC_ALL='C.UTF-8',QT_SCALE_FACTOR='1')
    python=sys.executable if importlib.util.find_spec('PyQt5') else shutil.which('python3',path=os.defpath)
    desk=q._Desk(root,layout)
    # The only process interrupted here is this exact Popen child.
    p=subprocess.Popen([python,'-I','-B',str(Path(__file__).resolve()),'--probe-worker',layout,
                        str(target),point],cwd=temp,env=env,stdin=subprocess.PIPE,
                       stdout=subprocess.PIPE,stderr=subprocess.PIPE,close_fds=True)
    desk.p=p
    try:
        info=desk._get()
        check(info['renderer']=='offscreen','renderer')
        desk._set(info['screen'])
        desk.token_counter=desk.signals=0
        check(desk.row==states[0],'genesis')
        for rev in range(1,target):
            check(desk.click(actions[rev-1])==states[rev],'prefix')
        pending=prepare(desk,actions[target-1],states[target])
        raw=compact(pending)
        with (root/'pending.json').open('xb') as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        pending_digest=sha256(raw).digest()
        p.stdin.write(compact(pending['packet'])+b'\n')
        p.stdin.flush()
        marker=desk._get()
        check(marker==dict(test_only=point,in_transaction=point=='before_commit'),'commit barrier')
        check(p.poll() is None, 'test worker missing')
        p.kill()
        tail,_=p.communicate(timeout=10)
        check(p.returncode!=0 and not tail,'unexpected worker reply')
        return pending_digest
    finally:
        if p.poll() is None:
            p.kill()
            p.communicate(timeout=10)


class Inconsistent(Exception):
    pass


def recover(desk, pending):
    """One active driver. Never deduplicate by label, coordinate or status alone."""
    before,after=tuple(pending['before']),tuple(pending['after'])
    packet=pending['packet']
    token=packet['token']
    action=pending['action']
    if desk.layout!=pending['layout'] or packet['rev']!=before[1] or before[1]+1!=after[1]:
        raise Inconsistent('binding')
    if desk.exchange({'op':'read'})!='read':
        raise Inconsistent('UI')
    with q.reader(desk.root) as c:
        event=c.execute('SELECT rev,token,action,card,state,a,b FROM audit WHERE token=?',(token,)).fetchone()
        n,max_rev=c.execute('SELECT count(*),COALESCE(max(rev),0) FROM audit').fetchone()
    if n!=max_rev or n!=desk.row[1]:
        raise Inconsistent('revision history')
    expected=(after[1],token,action,after[0],*after[2:])
    if event is not None:
        if event!=expected or desk.row!=after:
            raise Inconsistent('token or state conflict')
        return 'confirmed_without_click'
    if desk.row!=before or desk.packet(action,token=token)!=packet or not desk.targets[action][2]:
        raise Inconsistent('stale or ambiguous')
    if desk.exchange(packet)!='changed' or desk.row!=after:
        raise Inconsistent('send')
    desk.token_counter=max(desk.token_counter,token)
    # Read-only check after the single retry, before the next operation.
    with q.reader(desk.root) as c:
        observed=c.execute('SELECT rev,token,action,card,state,a,b FROM audit WHERE token=?',
                           (token,)).fetchone()
    if expected!=observed:
        raise Inconsistent('post-retry row')
    return 'retried_once'


def episode(layout, target, point, pair):
    actions,states=script(*pair)
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp).resolve()
        seal=interrupt(root,layout,target,point,actions,states)
        # The unmodified worker opens the same SQLite database before the read-only observer.
        with q._Desk(root,layout) as desk:
            raw=(root/'pending.json').read_bytes()
            check(sha256(raw).digest()==seal,'pending record identity')
            pending=json.loads(raw)
            on_reopen=desk.row
            result=recover(desk,pending)  # no fault labels or crash marker passed here
            clicks=desk.signals
            check(recover(desk,pending)=='confirmed_without_click' and desk.signals==clicks,
                  'second recovery replayed an operation')
            check(on_reopen==states[target-int(point=='before_commit')], 'wrong recovered frontier')
            check(result==('retried_once' if point=='before_commit' else 'confirmed_without_click')
                  and clicks==int(point=='before_commit') and desk.row==states[target],'wrong recovery')
            for rev in range(target+1,9):
                check(desk.click(actions[rev-1])==states[rev],'suffix')
        with q.reader(root) as c:
            check(c.execute('PRAGMA quick_check').fetchall()==[('ok',)],'sqlite check')
            cards=c.execute('SELECT card,rev,state,a,b FROM cards ORDER BY card').fetchall()
            history=c.execute('SELECT rev,token,action,card,state,a,b FROM audit ORDER BY rev').fetchall()
        check(cards==[states[4],states[8]],'undo and new draft')
        expected=[(rev,rev,action,row[0],*row[2:])
                  for rev,(action,row) in enumerate(zip(actions,states[1:]),1)]
        check(history==expected,'missing, duplicate, reordered or wrong journal entry')
        return dict(layout=layout,point=point,target=target,action=actions[target-1],pair=list(pair),
                    reopened_revision=on_reopen[1],reopened_state=on_reopen[2],result=result,
                    retries=clicks,second_recovery_clicks=0,events=len(history),
                    ordered_rows_sha256=sha256(compact([cards,history])).hexdigest())


def conflict_tests():
    outcomes={}
    for scenario in ('other_label_same_token','same_label_other_token','later_cancellation',
                     'uncommitted_layout_changed'):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp).resolve()
            with q._Desk(root,'desktop') as desk:
                req=prepare(desk,NAMES[6],(1,1,'partial',6,None))
                if scenario=='other_label_same_token':
                    check(desk.exchange(desk.packet(NAMES[1],token=1))=='changed','alternate click')
                elif scenario=='same_label_other_token':
                    check(desk.exchange(desk.packet(NAMES[6],token=2))=='changed','other operation')
                elif scenario=='later_cancellation':
                    check(desk.exchange(req['packet'])=='changed','prior request')
                    desk.click('Cancel')
                prior=desk.row
            layout='narrow' if scenario=='uncommitted_layout_changed' else 'desktop'
            with q._Desk(root,layout) as desk:
                try:
                    recover(desk,req)
                except Inconsistent as error:
                    outcomes[scenario]=str(error)
                else:
                    raise AssertionError('ambiguous case accepted')
                check(desk.signals==0 and desk.row==prior,'conflict caused a write')
    return outcomes


def main():
    check(q.NAMES==NAMES,'intent order')
    rows=[]
    for layout in ('desktop','narrow'):
        for point in POINTS:
            for target in (1,2,3,4,5):
                rows.append(episode(layout,target,point,(6,1)))
            rows.append(episode(layout,2,point,(4,4)))
    for pair in ([6,1],[4,4]):
        check(len({r['ordered_rows_sha256'] for r in rows if r['pair']==pair})==1,'unstable history')
    return dict(scope='own offscreen Qt drafts only',process_interruptions=len(rows),
                before_commit_single_retry=sum(r['retries'] for r in rows),
                committed_no_replay=sum(r['result']=='confirmed_without_click' for r in rows),
                second_recovery_total_clicks=sum(r['second_recovery_clicks'] for r in rows),
                complete_ordered_histories=len(rows),cancel_reset_and_resubmit=len(rows),
                conflict_no_click=conflict_tests(),cases=rows,
                source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in
                               [Path(__file__),Path(q.__file__),q.WORKER]})


if __name__=='__main__':
    print(json.dumps(main(),indent=2,sort_keys=True))
