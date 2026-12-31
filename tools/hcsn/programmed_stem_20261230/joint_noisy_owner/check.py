"""Strict local protocol tests. Only synthetic thresholds and existing pinned program pages."""
from collections import Counter
from dataclasses import replace
from itertools import permutations
import json
import multiprocessing
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

import numpy as np

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from owner import Owner, Kernel, Page, Reply, Ticket, Station, Task, sha

if not __debug__:
    raise RuntimeError('tests require assertions')
PINS = [
    "27608d688245d88ba4d41f1c9142a93b99b011743e4d3023a49ca674aa87ca44",
    "894cd46ede82b505925fb95f2aaf05d26b56afa175e5734b1495ceaa8941a68a",
    "96a0381bbfe56394b1e89e8e428cca0e389d471764413abae0b7c9b3b8104f76",
    "e4fee954f9fff8602a441113bf43af53aee7bad3e22fdd31abb0f5214b4682e3",
    "d9fa7a3a61f397f929275920184108c0e30bc45de0a4ef2be7be1809a37607a0",
    "615a28d5a48378f74af038153b8b73467dc5b91d389a13a201f9e72d4b92c5e4",
    "e94882c318f57520f5e12343d11029647ba26f01f17fb7271bb6858357a678e5",
    "e98536f74f8e651ce371d146663a23ebe46f2954c6b5c6d822865c4688f2b29f",
    "476e9676372da3611c385f199a91b1254206101ab6131b44e18afb758b7620c3"
]


def rejected(fn,*args):
    try:
        fn(*args)
    except ValueError:
        return True
    raise AssertionError('accepted stale or mixed input')


def exchange(app,c,bit):
    t,s = app.bind(c)
    q = app.ask(t)
    r = app.observe(s,q,bit)
    app.receive(t,q,r)
    return t,s,q,r


def replay(folder,kernel,pages):
    # Source-only fixture with an independent station per context. Never sent to the policy.
    limits = np.random.default_rng(6310201).permutation(np.tile(np.arange(16),2))
    rng = np.random.default_rng(24905)
    stages = []
    with Owner(folder/'rounds.sqlite',kernel,seed=pages[0]) as app:
        for i in range(8):
            active = {}
            for c in map(int,rng.permutation(32)):
                task,station = app.bind(c)
                q = app.ask(task)
                if q is not None:
                    active[c] = (task,station,q)
            replies = {}
            misreported = 0
            for c in map(int,rng.permutation(list(active))):
                _,station,q = active[c]
                misreported += int(c%6 == i)
                bit = bool(limits[c] >= q.query.age) != (c%6 == i)
                replies[c] = app.observe(station,q,bit)
            for c in map(int,rng.permutation(list(active))):
                t,_,q = active[c]
                app.receive(t,q,replies[c])
            draft = app.preview()
            assert app.snapshot().raw == pages[i] and draft.raw == pages[i+1]
            current = app.commit(draft)
            assert current.raw == pages[i+1] and current.digest == PINS[i+1]
            stages.append(dict(epoch=current.epoch,feedback=len(active),errors=misreported))
        tested = 0
        for c in range(32):
            for sign in (-1,1):
                t,s = app.bind(c)
                assert app.ask(t) is None
                for age in range(32):
                    v,_,_ = app.step(t,s,age+1,sign if not age else 0,int(age>0))
                    assert v == (int(sign>0) if age <= limits[c] else 2)
                    tested += 1
                app.cancel(t)
    with Owner(folder/'rounds.sqlite',kernel) as rebooted:
        assert rebooted.snapshot().raw == pages[8]
    assert sum(x['errors'] for x in stages) == 32
    return dict(rounds=stages,decisions=tested,wrong=0,restored_last=True)


def routes(folder,kernel,seed):
    # Permute independent dispatch order, return order, source assignment and reply destination.
    ids = (0,1,2)
    orders = tuple(permutations(ids))
    bits = (False,True,False)
    stats = Counter()
    with Owner(folder/'routes.sqlite',kernel,seed=seed) as app:
        p = app.snapshot()
        probes = [p.ask(c) for c in ids]
        assert {q.age for q in probes} == {8} and {q.ordinal for q in probes} == {0}
        correct = p.evolve(list(zip(probes,bits,strict=True)))
        for source in orders:
            for target in orders:
                bad = source != ids or target != ids
                # Legacy label-only route can bind any scalar to a freshly labelled legal probe.
                baseline = p.evolve([(replace(probes[i],context=target[i]),bits[source[i]])
                                     for i in ids])
                for issue in orders:
                    for arrival in orders:
                        # Strong static control: the dispatcher already has a fixed task-to-station map.
                        direct = all(source[i] == target[i] == i for i in ids)
                        stats['static_matched_batches'] += int(direct)
                        assert direct == (not bad)
                        stats['schedules'] += 1
                        stats['violations'] += int(bad)
                        stats['label_only_accepted'] += 1
                        stats['label_only_wrong_page'] += int(baseline.raw != correct.raw)
                        t,s,q,r = {},{},{},{}
                        for i in issue:
                            t[i],s[i] = app.bind(i)
                            q[i] = app.ask(t[i])
                        for i in ids:
                            j = source[i]
                            if i != j:
                                rejected(app.observe,s[j],q[i],bits[j])
                                stats['rejected_sources'] += 1
                            else:
                                r[i] = app.observe(s[j],q[i],bits[j])
                        for i in arrival:
                            if i not in r:
                                continue
                            j = target[i]
                            if i != j:
                                rejected(app.receive,t[j],q[j],r[i])
                                stats['rejected_replies'] += 1
                            else:
                                app.receive(t[j],q[j],r[i])
                        if bad:
                            rejected(app.preview)
                            stats['blocked_batches'] += 1
                        else:
                            assert app.preview().raw == correct.raw
                            stats['matched_batches'] += 1
                        for task in t.values():
                            app.cancel(task)
                        assert app.snapshot() is p
    assert stats['schedules'] == 6**4 and stats['matched_batches'] == 6**2
    assert stats['blocked_batches'] == stats['violations']
    return dict(stats)


def interleavings(folder,kernel,seed):
    # Any legal sequence of ask -> observe -> receive for each task, independently.
    def schedules(counts=(0,0,0),prefix=()):
        if len(prefix) == 9:
            yield prefix
            return
        for i,n in enumerate(counts):
            if n < 3:
                changed = counts[:i]+(n+1,)+counts[i+1:]
                yield from schedules(changed,prefix+((i,n),))

    tested = 0
    bits = (False,True,False)
    with Owner(folder/'interleavings.sqlite',kernel,seed=seed) as app:
        p = app.snapshot()
        expected = p.evolve([(p.ask(i),b) for i,b in enumerate(bits)])
        for schedule in schedules():
            endpoints = [app.bind(i) for i in range(3)]
            issued = {}
            replied = {}
            for i,action in schedule:
                t,s = endpoints[i]
                if action == 0:
                    issued[i] = app.ask(t)
                elif action == 1:
                    replied[i] = app.observe(s,issued[i],bits[i])
                else:
                    app.receive(t,issued[i],replied[i])
            assert app.preview().raw == expected.raw
            for task,_ in endpoints:
                app.cancel(task)
            tested += 1
        assert tested == 1680 and app.snapshot() is p
    return dict(legal=tested,wrong_page=0)


def contenders(folder,kernel,seed):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    def attempt(sync,func,argument):
        sync.wait(timeout=10)
        try:
            func(argument)
            return True
        except ValueError:
            return False

    checked = Counter()
    with Owner(folder/'races.sqlite',kernel,seed=seed) as app, ThreadPoolExecutor(2) as pool:
        for cancel in (True,False):
            for j in range(16):
                first = app.snapshot()
                t,*_ = exchange(app,0,bool(j%2))
                draft = app.preview()
                sync = Barrier(2)
                a = pool.submit(attempt,sync,app.commit,draft)
                b = pool.submit(attempt,sync,app.cancel if cancel else app.commit,t if cancel else draft)
                accepted,other = a.result(),b.result()
                assert accepted != other
                now = app.snapshot()
                if not accepted and cancel:
                    assert now is first
                else:
                    assert now.raw == draft.raw and now.epoch == first.epoch+1
                    assert app.undo(now).raw == seed
                checked['commit_cancel' if cancel else 'two_commits'] += 1
    return dict(checked=checked,nonexclusive=0,unexpected_page=0)


def controls(folder,kernel,seed):
    path = folder/'controls.sqlite'
    blocked = []
    def block(label,fn,*args):
        rejected(fn,*args)
        blocked.append(label)
    with Owner(path,kernel,seed=seed) as app:
        first = app.snapshot()
        t,s = app.bind(0)
        u,v = app.bind(1)
        block('duplicate_binding',app.bind,0)
        block('fake_session',app.ask,Task())
        q = app.ask(t)
        r = app.ask(u)
        block('duplicate_query',app.ask,t)
        block('wrong_station',app.observe,v,q,True)
        block('fake_station',app.observe,Station(),q,True)
        block('copied_ticket',app.observe,s,replace(q),True)
        block('relabelled_ticket',app.observe,v,replace(q,query=r.query),True)
        block('integer_answer',app.observe,s,q,1)
        answer = app.observe(s,q,True)
        block('duplicate_observation',app.observe,s,q,True)
        block('other_task',app.receive,u,r,answer)
        block('fake_reply',app.receive,t,q,Reply(q,True))
        block('copied_reply',app.receive,t,q,replace(answer))
        block('changed_bit',app.receive,t,q,replace(answer,bit=False))
        block('mislabelled_reply',app.receive,u,r,replace(answer,ticket=r))
        app.receive(t,q,answer)
        block('duplicate_delivery',app.receive,t,q,answer)
        block('incomplete_batch',app.preview)
        app.cancel(u)
        draft = app.preview()
        app.cancel(t)
        block('unpublished_cancelled',app.commit,draft)
        block('cancelled_source',app.observe,s,q,False)
        block('cancelled_task',app.receive,t,q,answer)
        t2,s2 = app.bind(0)
        q2 = app.ask(t2)
        assert q.query == q2.query and q.generation != q2.generation
        block('same_name_new_session',app.observe,s2,q,True)
        block('old_answer_after_rebind',app.receive,t2,q2,answer)
        app.receive(t2,q2,app.observe(s2,q2,True))
        next_draft = app.preview()
        assert next_draft.raw == draft.raw
        block('same_bytes_old_draft',app.commit,draft)
        block('recreated_page',app.commit,replace(next_draft))
        current = app.commit(next_draft)
        block('duplicate_commit',app.commit,next_draft)
        block('old_query_after_commit',app.ask,t2)
        block('earlier_undo_handle',app.undo,first)
        t3,s3 = app.bind(0)
        r3 = app.ask(t3)
        expected = app.observe(s3,r3,False)
        restored = app.undo(current)
        assert restored.epoch == 7 and restored.raw == first.raw
        block('draft_rolled_back',app.receive,t3,r3,expected)
        block('undo_twice',app.undo,restored)
        with Owner(path,kernel) as second:
            block('old_owner_read',app.snapshot)
            block('old_owner_write',app.undo,restored)
            a,b = second.bind(0)
            k = second.ask(a)
            block('foreign_era',second.observe,b,q2,True)
            block('foreign_undo',second.undo,restored)
            rr = second.observe(b,k,True)
            pending = (a,b,k,rr)
        with Owner(path,kernel) as third:
            e,f = third.bind(0)
            w = third.ask(e)
            assert k.query == w.query and k.era != w.era
            block('pre_restart_handle',third.receive,pending[0],k,rr)
            block('pre_restart_answer',third.receive,e,w,rr)
            y,z = third.bind(1)
            block('crossed_event_source',third.step,e,z,1,1,0)
            assert third.step(e,f,1,1,0)[0] == 1
            block('event_duplicate',third.step,e,f,1,1,0)
            block('event_gap',third.step,e,f,3,1,0)
            assert third.step(e,f,2,0,0)[0] == 1
            assert third.step(y,z,1,0,100)[0] == 2
            assert third.snapshot().raw == seed
    return dict(rejected=blocked,undo_epoch=restored.epoch,matched_after_undo=True)


class Interrupted(Owner):
    def _point(self,phase):
        if phase == self.interrupt:
            os._exit(61)


def _child(path,kernel,phase,undo):
    # Child-only exit simulates a missing acknowledgement without orderly SQLite close.
    with Interrupted(path,kernel) as app:
        app.interrupt = phase
        if undo:
            app.undo(app.snapshot())
        else:
            exchange(app,0,False)
            exchange(app,1,True)
            app.commit(app.preview())
    raise AssertionError('fail point not reached')


def interruptions(folder,kernel,seed):
    mp = multiprocessing.get_context('fork')
    outcomes = []
    for undo in (False,True):
        for phase in ('staged','written','committed'):
            path = folder/('run%d_%s.sqlite'%(undo,phase))
            with Owner(path,kernel,seed=seed) as parent:
                exchange(parent,0,False)
                exchange(parent,1,True)
                changed = parent.preview()
                if undo:
                    parent.commit(changed)
            child = mp.Process(target=_child,args=(path,kernel,phase,undo))
            child.start()
            child.join(20)
            if child.is_alive():
                child.terminate()
                child.join()
                raise RuntimeError('isolated child timeout')
            assert child.exitcode == 61
            with Owner(path,kernel) as after:
                actual = after.snapshot()
                changed_expected = undo != (phase == 'committed')
                assert actual.raw == (changed.raw if changed_expected else seed)
                assert actual.epoch == 5+int(undo)+int(phase == 'committed')
                rejected(after.commit,changed)
                rejected(after.preview)
                outcomes.append(dict(action='undo' if undo else 'publish',at=phase,
                                     changed=changed_expected,epoch=actual.epoch))
    return outcomes


def limits(folder,kernel,seed):
    # The same observable stream can describe one error from d=8 or two from d=0.
    # In the bad case the trusted station itself has selected a wrong source twice.
    observations = []
    outputs = []
    for d,lies in [(0,(0,1)),(8,(1,))]:
        path = folder/('trusted%d.sqlite'%d)
        with Owner(path,kernel,seed=seed) as app:
            trace = []
            for j in range(9):
                t,s = app.bind(0)
                q = app.ask(t)
                if q is None:
                    break
                bit = (d >= q.query.age) != (j in lies)
                r = app.observe(s,q,bit)
                app.receive(t,q,r)
                current = app.commit(app.preview())
                trace.append([q.query.age,bit,current.digest])
            assert app.ask(t) is None
            app.step(t,s,1,1,0)
            decision = app.step(t,s,2,0,1)[0]
            assert decision == 1
            observations.append(trace)
            outputs.append(dict(true_limit=d,at_age=1,returned='done',
                                expected='done' if d>=1 else 'expired_or_missing'))
    assert observations[0] == observations[1]

    # Reopening an older, internally consistent copy needs a trusted external recency anchor.
    a = folder/'before.sqlite'
    b = folder/'copy.sqlite'
    with Owner(a,kernel,seed=seed) as app:
        old = app.snapshot()
        with sqlite3.connect(a) as src, sqlite3.connect(b) as dst:
            src.backup(dst)
        src.close()
        dst.close()
        exchange(app,0,True)
        now = app.commit(app.preview())
    with Owner(b,kernel) as earlier:
        previous = earlier.snapshot()
        assert previous.raw == old.raw and previous.epoch < now.epoch
    return dict(observations=[[q,b] for q,b,_ in observations[0]],worlds=outputs,
                same_model_history=True,old_database_accepted=True,
                old_epoch=previous.epoch,new_epoch=now.epoch)


def check_all(work):
    for name,digest in {
        'native.py':'cefcaa241e5aaeb6ecc7e91a920e25f37e12c0246a973d99a22b94b1a6314b18',
        'noisy.hepta':'c7661503f35f380989cf3abf969c6b1083b74b709a1a32a0dc60fa9f0c4aec6f'}.items():
        assert sha((D.parent/'joint_noisy_hia'/name).read_bytes()) == digest
    raw = [(work/'expiry'/f'robust{i}.u8').read_bytes() for i in range(9)]
    assert [sha(x) for x in raw] == PINS
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        root = Path(tmp)
        os.environ['TMPDIR'] = tempfile.tempdir = str(root)
        kernel = Kernel(work/'deps',root)
        return dict(deployed=False,build=kernel.identity,replay=replay(root,kernel,raw),
                    routes=routes(root,kernel,raw[0]),controls=controls(root,kernel,raw[0]),
                    interleavings=interleavings(root,kernel,raw[0]),
                    contenders=contenders(root,kernel,raw[0]),
                    interruptions=interruptions(root,kernel,raw[0]),limitations=limits(root,kernel,raw[0]))


if __name__ == '__main__':
    print(json.dumps(check_all(Path(sys.argv[1]).resolve()),sort_keys=True,indent=1))
