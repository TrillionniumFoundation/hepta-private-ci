"""Isolated synthetic process faults. All stores below are disposable private fixtures."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from copy import deepcopy
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import time

from chain import HERE,PRIOR,Refusal,SCOPE,digest,pack,require,tip
from local import stage
from relay import Process,Relay

REQUEST = dict(task='calendar_set',text='both at 05:09 and 15:31',generation=7)
REJECTIONS = Counter()
STARTS = Counter()
EXITS = Counter()


def check(ok,label):
    if not ok:
        raise AssertionError(label)


def refused(code,f,*args,**kwargs):
    try:
        f(*args,**kwargs)
    except Refusal as exc:
        check(exc.code==code,(code,exc.code))
        REJECTIONS[code] += 1
        return
    raise AssertionError('unrefused '+code)


def no_repair(r,want):
    got = r.recover()
    check(got==dict(recovered=0,receiver=None,calls=[0,0],status=want),'repair was not idempotent')


def offline_copy(root):
    # No database is open. Capture only the private fixture's storage, not its model code.
    return {str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}


class Lab:
    def __init__(self,root):
        self.root = root
        a,b = root/'A',root/'B'
        a.mkdir()
        b.mkdir()
        stage(a,HERE.parent/'hia_recovery')
        self.a,self.b = Process(a),Process(b)
        self.workers = [self.a,self.b]
        self.r = Relay(self.a,self.b,REQUEST)
        self.initial = self.r.enroll()
        self.ref = self.r.local('reference')
        check(self.ref==dict(n=23,total=52,ids=[1,5]),'HIA reference')

    def stop(self):
        for w in self.workers:
            w.stop()
            STARTS[w.role] += w.started
            EXITS.update(map(str,w.stops))

    def save(self):
        self.a.stop()
        self.b.stop()
        image = {'A':offline_copy(self.a.folder/'session'),'B':offline_copy(self.b.folder)}
        check(set(image['B'])=={'ledger.db'} and 'trusted/latest.db' in image['A'],'separation')
        self.a.start()
        self.b.start()
        return image

    def restore(self,image,*sides):
        for key in sides:
            check(key in ('A','B'),'role')
            worker = self.a if key=='A' else self.b
            worker.stop()
            folder = self.a.folder/'session' if key=='A' else self.b.folder
            check(folder.parent in (self.root,self.a.folder) and self.root.parent==HERE,'test path')
            shutil.rmtree(folder)
            folder.mkdir()
            for rel,raw in image[key].items():
                p = folder/rel
                p.parent.mkdir(parents=True,exist_ok=True)
                p.write_bytes(raw)
            worker.start()

    def secondary(self):
        a = Process(self.a.folder)
        self.workers.append(a)
        return Relay(a,self.b,REQUEST)

    def terminal(self,prior):
        s = self.r.change(prior['ticket'],stop=52)
        check(s['ids']==self.ref['ids'] and s['tick']==52,'output')
        return s


@contextmanager
def fixture():
    with TemporaryDirectory(dir=HERE,prefix='private-') as d:
        lab = Lab(Path(d))
        try:
            yield lab
        finally:
            lab.stop()


def faults():
    with fixture() as f:
        r,zero = f.r,f.initial
        refused('operator_rejected',r.change,zero['ticket'],stop=23,budget=47)
        check(r.status()==zero,'budget publication')
        refused('cut_71',r.change,zero['ticket'],stop=23,cut='a_before_commit')
        refused('offline_A',r.status)
        f.a.start()
        check(r.status()==zero,'A committed early')
        refused('cut_72',r.change,zero['ticket'],stop=23,cut='a_after_commit')
        f.a.start()
        refused('disagreement',r.status)
        refused('disagreement',r.change,zero['ticket'],stop=30)
        refused('cut_81',r.recover,cut='b_before_commit')
        refused('offline_B',r.status)
        f.b.start()
        refused('disagreement',r.status)
        recovered = r.recover()
        s = recovered['status']
        check(recovered['receiver']=='B' and recovered['recovered']==1 and s['tick']==23,'repair B')
        no_repair(r,s)
        refused('stale_public',r.change,zero['ticket'],stop=23)
        refused('cut_81',r.change,s['ticket'],stop=30,cut='b_before_commit')
        f.b.start()
        refused('disagreement',r.status)
        s = r.recover()['status']
        check(s['tick']==30,'precommit B')
        refused('cut_82',r.change,s['ticket'],stop=36,cut='b_after_commit')
        f.b.start()
        t = r.status()
        check(t['tick']==36,'commit B lost')
        no_repair(r,t)
        refused('stale_public',r.change,s['ticket'],stop=36)
        out = f.terminal(t)
        return dict(ticks_after_recovery=[0,23,30,36,52],terminal_ids=out['ids'],
                    stopped_before_and_after_both_commits=True,repeated_repairs_added_rows=0)


def rollback():
    with fixture() as f:
        r = f.r
        p = r.change(f.initial['ticket'],stop=23)
        image = f.save()
        s = r.change(p['ticket'],stop=30)
        t = r.change(s['ticket'],stop=36)
        u = f.terminal(t)
        f.restore(image,'A')
        refused('disagreement',r.status)
        refused('disagreement',r.change,p['ticket'],stop=28)
        # A wrong reconstruction target must not be published, even on the state side alone.
        target = deepcopy(f.b.call(op='read')['chain'][2])
        target['head']['object'] = 'f'*64
        refused('replay_digest',r.local,'replay',expected=p['ticket'],record=target)
        check(tip(r.local('read')['chain'])==p['ticket'],'bad replay touched A')
        recovery = r.recover()
        check(recovery['status']==u and recovery['receiver']=='A' and recovery['recovered']==3,
              'A rollback')
        check(recovery['calls']==[221*29,272*29],'wrong replay work')
        no_repair(r,u)
        f.restore(image,'A')
        refused('cut_71',r.recover,cut='a_before_commit')
        f.a.start()
        refused('disagreement',r.status)
        refused('cut_72',r.recover,cut='a_after_commit')
        f.a.start()
        refused('disagreement',r.status)
        retry = r.recover()
        check(retry['recovered']==2 and retry['calls']==[221*22,272*22] and retry['status']==u,
              'repair restart')
        f.restore(image,'B')
        refused('disagreement',r.status)
        refused('disagreement',r.change,p['ticket'],stop=28)
        b = r.recover()
        check(b==dict(receiver='B',recovered=3,calls=[0,0],status=u),'B rollback')
        no_repair(r,u)
        return dict(restored_from_tick=23,to=52,terminal_ids=u['ids'],lost_suffix_records=3,
                    A_recomputed_calls=recovery['calls'],B_recomputed_calls=b['calls'],
                    interrupted_A_retry_calls=retry['calls'],bad_digest_changed_A=False)


def outages_and_binding():
    with fixture() as f:
        r = f.r
        s = r.change(f.initial['ticket'],stop=23)
        for worker in (f.a,f.b):
            worker.stop()
            code = 'offline_'+worker.role
            refused(code,r.status)
            refused(code,r.change,s['ticket'],stop=30)
            refused(code,r.change,s['ticket'],'revoke')
            refused(code,r.recover)
            worker.start()
            check(r.status()==s,'one-sided publication')
        for change,code in ((dict(generation=8),'wrong_version'),
                            (dict(text='Both at 05:09 and 15:31'),'wrong_input')):
            other = Relay(f.a,f.b,REQUEST|change)
            refused(code,other.status)
            refused(code,other.change,s['ticket'],stop=30)
            refused(code,other.recover)
        # Independent B format checks. No raw text or state in a ledger record.
        log = f.b.call(op='read')['chain']
        check(REQUEST['text'].encode() not in pack(log) and b'registers' not in pack(log),
              'unexpected witness payload')
        refused('stale_witness',f.b.call,op='append',expected=tip(log[:1]),record=log[-1])
        for field,value,error in (('version','f'*64,'wrong_version'),('plan','f'*64,'wrong_plan'),
                                  ('input','f'*64,'wrong_input'),('tick',23,'nonmonotonic')):
            altered = deepcopy(log[-1])
            h = altered['head']
            h.update(seq=h['seq']+1,tick=24,previous=h['object'],object='a'*64)
            h[field] = value
            altered.update(predecessor=digest(log[-1]),index=2)
            refused(error,f.b.call,op='append',expected=tip(log),record=altered)
        check(r.status()==s,'binding mutation')
        return dict(unavailable_sides=['A','B'],blocked_each=['read','advance','revoke','recover'],
                    unchanged_tick=s['tick'],version_checked_on_both=True,
                    witness_received_raw_text_or_registers=False)


def competition():
    with fixture() as f:
        r,sibling = f.r,f.secondary()
        s = r.change(f.initial['ticket'],stop=23)

        def contender(side,client,stop):
            try:
                return client.change(s['ticket'],stop=stop,barrier=side)
            except Refusal as exc:
                return exc.code

        with ThreadPoolExecutor(2) as pool:
            jobs = [pool.submit(contender,'left',r,30),pool.submit(contender,'right',sibling,36)]
            outcomes = [j.result(timeout=45) for j in jobs]
        failed = [x for x in outcomes if isinstance(x,str)]
        accepted = [x for x in outcomes if isinstance(x,dict)]
        check(failed==['lost_race'] and len(accepted)==1,'two updates')
        REJECTIONS.update(failed)
        current = r.status()
        check(accepted[0]==current and current['tick'] in (30,36)
              and current['ticket']['index']==2,'race head')
        result = f.terminal(current)
        return dict(common_tick=23,proposed_stops=[30,36],winners=1,losers=1,
                    winner_identity_omitted_for_repeatability=True,terminal_ids=result['ids'])


def revoke_race():
    with fixture() as f:
        r,sibling = f.r,f.secondary()
        s = r.change(f.initial['ticket'],stop=23)
        with ThreadPoolExecutor(1) as pool:
            pending = pool.submit(sibling.change,s['ticket'],stop=52,barrier='left')
            until = time.monotonic()+20
            while not (f.a.folder/'left').exists():
                check(time.monotonic()<until,'barrier')
                time.sleep(0.01)
            try:
                revoked = r.change(s['ticket'],'revoke')
            finally:
                (f.a.folder/'right').touch(exist_ok=False)
            refused('revoked',pending.result,timeout=45)
        check(r.status()==revoked and revoked['revoked'] and revoked['tick']==23
              and 'ids' not in revoked,'late state write')
        return dict(pending_stop=52,revocation_tick=23,pending_published=False)


def revocation():
    with fixture() as f:
        r = f.r
        done = f.terminal(f.initial)
        image = f.save()
        refused('cut_81',r.change,done['ticket'],'revoke',cut='b_before_commit')
        f.b.start()
        refused('disagreement',r.status)
        revoked = r.recover()['status']
        check(revoked['tick']==52 and revoked['revoked'] and 'ids' not in revoked
              and revoked['ticket']['index']==done['ticket']['index']+1,'revocation')
        refused('stale_public',r.change,done['ticket'],'revoke')
        refused('revoked',r.change,revoked['ticket'],'revoke')
        refused('revoked',r.change,revoked['ticket'],stop=52)
        for role in ('A','B'):
            f.restore(image,role)
            refused('disagreement',r.status)
            recovery = r.recover()
            check(recovery==dict(recovered=1,calls=[0,0],receiver=role,status=revoked),
                  'revoke reinstated output')
            no_repair(r,revoked)
        return dict(revoked_after_decoding=True,restored_single_rollbacks=['A','B'],
                    final_tick=52,visible_ids_after_revocation=False)


def impossibility():
    with fixture() as f:
        r = f.r
        s = r.change(f.initial['ticket'],stop=23)
        initial = f.save()
        completed = f.terminal(s)
        revoked = r.change(completed['ticket'],'revoke')
        later = f.save()
        f.restore(initial,'A','B')
        old = r.status()
        check(old==s and not old['revoked'] and old['tick']==23,'dual rollback')
        no_repair(r,old)
        refused('stale_public',r.change,revoked['ticket'],stop=30)
        branch = r.change(old['ticket'],stop=30)
        alternate = f.terminal(branch)
        check(alternate['ids']==completed['ids'] and alternate['ticket']!=revoked['ticket'],
              'alternative continuation')
        # Exhibit an incompatible pair sharing the same line and genesis.
        f.restore(later,'B')
        for action in (r.status,r.recover):
            refused('fork',action)
        refused('fork',r.change,alternate['ticket'],'revoke')
        return dict(once_revoked_at_tick=revoked['tick'],after_dual_rollback=old['tick'],
                    old_ticket_accepted=True,alternate_output_reappeared=True,
                    independent_newer_ticket_failed_closed=True,mixed_fork_blocked=True)


def main():
    cases = dict(cuts=faults(),single_rollback=rollback(),outages=outages_and_binding(),
                 competing_writers=competition(),revoke_race=revoke_race(),
                 revoke=revocation(),joint_rollback_counterexample=impossibility())
    result = dict(schema=SCOPE,prior_manifest=PRIOR,synthetic=True,
                  service_process_starts=dict(STARTS),intentional_exit_codes=dict(EXITS),
                  refusal_counts=dict(REJECTIONS),total_expected_refusals=sum(REJECTIONS.values()),
                  cases=cases)
    print(json.dumps(result,indent=1,sort_keys=True))


if __name__=='__main__':
    main()
