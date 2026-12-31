"""All test books are fabricated in an isolated temporary directory. Linux, CPU only."""
from collections import Counter
from contextlib import closing
from itertools import product
from pathlib import Path
import hashlib
import json
import multiprocessing as mp
import os
import sqlite3
import sys
import tempfile

import numpy as np

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D))
if not __debug__:
    raise RuntimeError('tests require assertions')
for path,expected in {
    'joint_noisy_owner/owner.py':'af722646601f131fd6ef67e9a31f81f3da1a933e7ce99cae5c914931a3a0e4e4',
    'joint_noisy_hia/native.py':'cefcaa241e5aaeb6ecc7e91a920e25f37e12c0246a973d99a22b94b1a6314b18',
    'joint_noisy_hia/noisy.hepta':'c7661503f35f380989cf3abf969c6b1083b74b709a1a32a0dc60fa9f0c4aec6f'
}.items():
    assert hashlib.sha256((D.parent/path).read_bytes()).hexdigest() == expected
from frontier import Book, Session, Kernel, sha, LIMIT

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


def reject(fn,*args):
    try:
        fn(*args)
    except (ValueError,sqlite3.DatabaseError):
        return
    raise AssertionError('accepted mismatched history')


def exchange(app,c,b):
    t,s = app.bind(c)
    q = app.ask(t)
    r = app.observe(s,q,b)
    app.receive(t,q,r)
    return q


def capture(book):
    # Closed SQLite files, no in-flight transaction and no WAL.
    for path in (book.pages,book.witness):
        assert not Path(str(path)+'-wal').exists()
        assert not Path(str(path)+'-journal').exists()
    return book.pages.read_bytes(),book.witness.read_bytes(),book.inspect()


def rewind(book,images,i,j):
    # Offline fault injection in an isolated copy. Never invoke with live connections.
    book.pages.write_bytes(images[i][0])
    book.witness.write_bytes(images[j][1])


def real_pages(root,kernel,pages):
    book = Book(root/'replay',kernel,pages[0]).create()
    checkpoints = [capture(book)]
    source = np.random.default_rng(6310201).permutation(np.tile(np.arange(16),2))
    total = 0
    with Session(book) as app:
        checkpoints.append(capture(book))
        for i in range(8):
            p = app.snapshot()
            for c in range(32):
                q = p.ask(c)
                if q is not None:
                    answer = bool(source[c]>=q.age) != (i == c%6)
                    assert exchange(app,c,answer).query == q
                    total += 1
            proposed = app.preview()
            seal = app.proposed_receipt(proposed)
            assert book.locate(seal) == 'absent'
            assert app.commit(proposed).raw == pages[i+1]
            assert book.locate(seal) == 'recorded'
            checkpoints.append(capture(book))
        restored = app.undo(app.snapshot())
        assert restored.raw == pages[7] and restored.epoch == 14
        checkpoints.append(capture(book))
    with Session(book) as app:
        checkpoints.append(capture(book))
        assert app.snapshot().raw == pages[7]
        reject(app.undo,app.snapshot())
    assert total == 222
    assert [x[2].seq for x in checkpoints] == list(range(len(checkpoints)))
    with closing(sqlite3.connect(book.witness)) as db:
        witness_bytes, = db.execute('SELECT sum(length(event)) FROM ledger').fetchone()
    with closing(sqlite3.connect(book.pages)) as db:
        raw_bytes, = db.execute('SELECT sum(length(raw)) FROM ledger').fetchone()
    return checkpoints,dict(replies=total,readbacks=len(pages),last=checkpoints[-1][2]._asdict(),
            epochs=[s.epoch for _,_,s in checkpoints],event_bytes=witness_bytes,
            stored_page_bytes=raw_bytes,sqlite_files=[book.pages.stat().st_size,
                                                     book.witness.stat().st_size])


def cuts(root,kernel,seed,images):
    candidate = Book(root/'cuts',kernel,seed).create()
    counts = Counter()
    stale = Counter()
    floors = Counter()
    n = len(images)-1
    example = None
    for i,j in product(range(n+1),repeat=2):
        rewind(candidate,images,i,j)
        if i != j:
            reject(candidate.inspect)
            reject(Session,candidate)
            counts['held_before_repair'] += 1
        # The floor is a prior confirmed receipt supplied separately from both databases.
        # Stage the checks against the original cut; never fix a rollback silently.
        if max(i,j) < n:
            guarded = Book(candidate.root,kernel,seed,floor=images[-1][2])
            reject(guarded.reconcile)
            reject(Session,guarded)
            floors['current_blocked'] += 1
        if max(i,j) < 8:
            guarded = Book(candidate.root,kernel,seed,floor=images[8][2])
            reject(guarded.reconcile)
            floors['older_blocked'] += 1
        seal,role,delta = candidate.reconcile()
        if max(i,j) == n:
            assert Book(candidate.root,kernel,seed,floor=images[-1][2]).inspect() == seal
            floors['current_passed'] += 1
        if max(i,j) >= 8:
            assert Book(candidate.root,kernel,seed,floor=images[8][2]).inspect() == seal
            floors['older_passed'] += 1
        h = max(i,j)
        assert seal == images[h][2] and delta == abs(i-j)
        assert role == ('pages' if i<j else 'witness' if i>j else 'equal')
        assert candidate.inspect() == seal
        assert candidate.reconcile() == (seal,'equal',0)
        assert candidate.locate(images[-1][2]) == ('absent' if h < n else 'recorded')
        if i == j == n:
            counts['current_both'] += 1
        elif h == n:
            counts['restored_'+role] += 1
        else:
            counts['stale_both_equal' if i==j else 'stale_both_different'] += 1
            latest = images[-1][2]
            if seal.digest != latest.digest:
                stale['different_page'] += 1
            elif seal.epoch != latest.epoch:
                stale['same_page_old_epoch'] += 1
            else:
                stale['same_epoch_old_lease'] += 1
        if (i,j) == (2,2):
            example = dict(recovered_epoch=seal.epoch,actual_epoch=images[-1][2].epoch,
                           recovered_digest=seal.digest,
                           honest_digest_at_old_epoch=images[i][2].digest)
    assert counts == dict(current_both=1,restored_pages=n,restored_witness=n,
                          held_before_repair=n*(n+1),stale_both_equal=n,
                          stale_both_different=n*(n-1))
    # Explicitly compare a fresh valid continuation and a restored old pair.
    rewind(candidate,images,2,2)
    original = Book(root/'original',kernel,seed).create()
    with Session(original) as app:
        for c in range(32):
            q = app.snapshot().ask(c)
            d = np.random.default_rng(6310201).permutation(np.tile(np.arange(16),2))[c]
            exchange(app,c,bool(d >= q.age) != (c%6==0))
        app.commit(app.preview())
    assert original.inspect() == candidate.inspect() == images[2][2]
    with Session(original) as a, Session(candidate) as b:
        for app in (a,b):
            exchange(app,0,True)
            app.commit(app.preview())
        assert original.inspect() == candidate.inspect() and a.snapshot().raw == b.snapshot().raw
    assert sum(stale.values()) == n*n and floors['current_blocked'] == n*n
    return dict(counts=counts,cases=(n+1)**2,common_rollback=example,same_future=True,
                stale=stale,external_floor=floors)


def faults(root,kernel,seed,images):
    book = Book(root/'faults',kernel,seed).create()
    rejected = []
    for role in ('pages','witness'):
        rewind(book,images,2,2)
        file = getattr(book,role)
        off = file.with_suffix('.offline')
        with Session(book) as app:
            exchange(app,0,False)
            draft = app.preview()
            before = book.inspect()
            file.rename(off)
            try:
                for fn in (book.inspect,book.reconcile,app.snapshot,lambda:Session(book),
                           lambda:app.commit(draft)):
                    reject(fn)
                assert not file.exists()
            finally:
                off.rename(file)
            assert book.inspect() == before
            assert app.commit(draft).raw == draft.raw
        rejected.append('offline_'+role)
        for field in ('epoch','version','chain','event','drop','truncated'):
            rewind(book,images,4,4)
            if field == 'truncated':
                file.write_bytes(file.read_bytes()[:257])
            else:
                with closing(sqlite3.connect(file)) as db:
                    if field == 'drop':
                        db.execute('DELETE FROM ledger WHERE seq=2')
                    else:
                        wrong = {'epoch':7,'version':'0'*64,'chain':'0'*64,'event':b'F\x00\x01'}[field]
                        db.execute('UPDATE ledger SET '+field+'=? WHERE seq=2',(wrong,))
                    db.commit()
            reject(book.reconcile)
            reject(Session,book)
            rejected.append(role+'_'+field)
    # A different valid branch cannot be merged even if it is longer or has been undone.
    left = Book(root/'left',kernel,seed).create()
    right = Book(root/'right',kernel,seed).create()
    def compare(label):
        book.pages.write_bytes(left.pages.read_bytes())
        book.witness.write_bytes(right.witness.read_bytes())
        reject(book.inspect)
        reject(book.reconcile)
        rejected.append(label)
    with Session(left) as a, Session(right) as b:
        for app,bit in ((a,False),(b,True)):
            exchange(app,0,bit)
            app.commit(app.preview())
        compare('equal_height_fork')
        a.undo(a.snapshot())
        compare('longer_fork')
        b.undo(b.snapshot())
        x,y = left.inspect(),right.inspect()
        assert x[:4] == y[:4] and x.chain != y.chain
        compare('same_epoch_and_page_after_undo')
    return rejected


class Crash(Session):
    def _point(self,phase):
        if phase == self.stop:
            os._exit(74)


def _change(book,undo,phase,send):
    with Crash(book) as app:
        app.stop = phase
        if undo:
            target = app.snapshot()
        else:
            exchange(app,0,False)
            exchange(app,1,True)
            target = app.preview()
        send.send(app.proposed_receipt(target,undo=undo))
        send.close()
        (app.undo if undo else app.commit)(target)
    raise AssertionError('stop not reached')


def _interrupt_repair(book,stop):
    def hook(name):
        if name == stop:
            os._exit(74)
    book.reconcile(hook)
    raise AssertionError('stop not reached')


def _join(process,expected):
    process.join(30)
    if process.is_alive():
        process.terminate()
        process.join()
        raise RuntimeError('local child timed out')
    assert process.exitcode == expected,process.exitcode


def crashes(root,kernel,seed,images):
    mp_context = mp.get_context('fork')
    writes,repairs = [],[]
    phases = ('staged','witness_pending','witness_durable','page_pending','page_durable','checked')
    for undo,phase in product((False,True),phases):
        book = Book(root/('exit%d_%s'%(undo,phase)),kernel,seed).create()
        if undo:
            with Session(book) as app:
                exchange(app,0,False)
                exchange(app,1,True)
                app.commit(app.preview())
        old = book.inspect()
        receiver,sender = mp_context.Pipe(duplex=False)
        proc = mp_context.Process(target=_change,args=(book,undo,phase,sender))
        proc.start()
        sender.close()
        _join(proc,74)
        planned = receiver.recv()
        receiver.close()
        committed = phase not in phases[:2]
        lagging = phase in phases[2:4]
        if lagging:
            reject(book.inspect)
            reject(Session,book)
        after,low,n = book.reconcile()
        assert (low,n) == (('pages',1) if lagging else ('equal',0))
        assert book.locate(planned) == ('recorded' if committed else 'absent')
        if committed:
            assert planned == after and after.epoch == old.epoch+1
        else:
            # The interrupted process first took a fresh lease, without changing model bits.
            assert after.seq == old.seq+1 and after[1:4] == old[1:4]
        with Session(book) as app:
            assert app.snapshot().digest == after.digest
            assert book.locate(planned) == ('recorded' if committed else 'different')
        writes.append(dict(undo=undo,at=phase,recovered=low,applied=committed,epoch=after.epoch))
    for side,timing in product(('page','witness'),('pending','durable')):
        stop = side+'_'+timing
        book = Book(root/('repair_'+stop),kernel,seed).create()
        rewind(book,images,*((1,5) if side=='page' else (5,1)))
        proc = mp_context.Process(target=_interrupt_repair,args=(book,stop))
        proc.start()
        _join(proc,74)
        seal,_,rows = book.reconcile()
        assert seal == images[5][2] and rows == (4 if timing=='pending' else 0)
        repairs.append(dict(at=stop,replayed_rows=rows))
    return dict(write= writes,repair=repairs)


def _recover(book,barrier,send):
    barrier.wait(timeout=15)
    send.send(book.reconcile())
    send.close()


def _compete(book,barrier,send):
    with Session(book) as app:
        barrier.wait(timeout=15)
        try:
            exchange(app,0,True)
            app.commit(app.preview())
            send.send('committed')
        except ValueError:
            send.send('fenced')
    send.close()


def _parallel(task,book,n=4):
    ctx = mp.get_context('fork')
    sync = ctx.Barrier(n)
    pipes = [ctx.Pipe(duplex=False) for _ in range(n)]
    jobs = [ctx.Process(target=task,args=(book,sync,writer)) for _,writer in pipes]
    for job in jobs:
        job.start()
    for _,writer in pipes:
        writer.close()
    for job in jobs:
        _join(job,0)
    results = [reader.recv() for reader,_ in pipes]
    for reader,_ in pipes:
        reader.close()
    return results


def concurrency(root,kernel,seed,images):
    book = Book(root/'parallel',kernel,seed).create()
    counters = {}
    for side,ends in [('witness',(8,1)),('pages',(1,8))]:
        rewind(book,images,*ends)
        results = _parallel(_recover,book)
        assert all(seal == images[8][2] for seal,_,_ in results)
        assert sorted(n for _,_,n in results) == [0,0,0,7]
        counters[side] = dict(Counter(role for _,role,_ in results))
    active = Book(root/'owners',kernel,seed).create()
    writers = Counter(_parallel(_compete,active))
    assert writers == dict(committed=1,fenced=3) and active.inspect().epoch == 6
    with Session(active) as stale:
        old = stale.snapshot()
        exchange(stale,1,False)
        draft = stale.preview()
        with Session(active) as present:
            assert present.snapshot().raw == old.raw
            reject(stale.commit,draft)
    limited = Book(root/'bounded',kernel,seed).create()
    for _ in range(LIMIT-1):
        Session(limited).close()
    head = limited.inspect()
    reject(Session,limited)
    assert limited.inspect() == head
    return dict(recovery=counters,owners=dict(writers),record_limit=LIMIT,stale_rejected=True)


def unconfirmed(root,kernel,seed):
    # One leg is lost before the second ever receives the change. There is no final ack.
    class Lost(Exception):
        pass
    class AfterVote(Session):
        def _point(self,phase):
            if phase == 'witness_durable':
                raise Lost
    book = Book(root/'interrupted_and_rewound',kernel,seed).create()
    with AfterVote(book) as app:
        old = capture(book)
        exchange(app,0,True)
        draft = app.preview()
        proposed = app.proposed_receipt(draft)
        try:
            app.commit(draft)
        except Lost:
            pass
        else:
            raise AssertionError('expected interruption')
    reject(book.inspect)
    book.witness.write_bytes(old[1])
    assert book.inspect() == old[2] and book.locate(proposed) == 'absent'
    return dict(acknowledged=False,earlier_vote_visible=False,accepted_old_pair=True)


def run(work):
    pages = [(work/'expiry'/f'robust{i}.u8').read_bytes() for i in range(9)]
    assert [sha(p) for p in pages] == PINS
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        root = Path(tmp)
        os.environ['TMPDIR'] = tempfile.tempdir = str(root)
        kernel = Kernel(work/'deps',root)
        images,replay = real_pages(root,kernel,pages)
        seed = pages[0]
        return dict(deployed=False,build=kernel.identity,replay=replay,
                    paired_prefixes=cuts(root,kernel,seed,images),
                    rejected=faults(root,kernel,seed,images),
                    interruptions=crashes(root,kernel,seed,images),
                    concurrency=concurrency(root,kernel,seed,images),
                    interrupted_then_rewound=unconfirmed(root,kernel,seed))


if __name__ == '__main__':
    print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,indent=1))
