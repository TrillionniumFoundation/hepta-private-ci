"""Contended multiprocess replay on real R9 ranking jobs. Run with python -B."""
from collections import Counter
import json
import multiprocessing as mp
import os
import sqlite3
from pathlib import Path
import tempfile

from sink import connect, execute, fenced_sink, head, initial, initialize, native, native_build
from check import verify, inputs

if not __debug__:
    raise RuntimeError('assertions are required')


def run_worker(channel, path, lib, tasks):
    db = connect(path)
    tool = native(*lib)
    db.execute('PRAGMA busy_timeout=0')
    try:
        db.execute('BEGIN IMMEDIATE')
    except sqlite3.OperationalError as exc:
        # Require real SQLITE_BUSY from an overlapping transaction, not a timing guess.
        assert exc.sqlite_errorname == 'SQLITE_BUSY', exc
    else:
        raise AssertionError('expected contention on test barrier')
    channel.send((os.getpid(), 'busy'))
    assert channel.recv() == 'go'
    db.execute('PRAGMA busy_timeout=20000')
    results = [execute(db, tool, *task) for task in tasks]
    db.close()
    channel.send(results)
    channel.close()


class Tournament:
    def __init__(self, lib):
        self.lib = lib
        self.phases = {}
        self.context = mp.get_context('spawn')

    def compete(self, name, path, lanes, observe=None):
        """Hold one writer lock per DB until each independent peer reports contention."""
        assert name not in self.phases
        paths = [path] * len(lanes) if isinstance(path, Path) else path
        assert len(paths) == len(lanes)
        locks = {p: connect(p) for p in paths}
        workers = []
        counters = Counter()
        replies = []
        try:
            for db in locks.values():
                db.execute('BEGIN IMMEDIATE')
            for target, tasks in zip(paths, lanes):
                assert tasks
                parent, child = self.context.Pipe()
                proc = self.context.Process(target=run_worker, args=(child, target, self.lib, tasks))
                proc.start()
                child.close()
                workers.append((proc, parent))
            assert len({proc.pid for proc, _ in workers}) == len(workers)
            for proc, channel in workers:
                assert channel.poll(40) and channel.recv() == (proc.pid, 'busy')
            if observe:
                observe(locks[path])
            for db in locks.values():
                db.commit()
            for _, channel in workers:
                channel.send('go')
            for tasks, (proc, channel) in zip(lanes, workers):
                if len(tasks[0]) == 4:
                    assert len(tasks) == 1 and tasks[0][-1] in ('before', 'after')
                    proc.join(40)
                    assert proc.exitcode == 71
                    assert channel.poll(5)
                    try:
                        channel.recv()
                    except EOFError:
                        counters['unknown'] += 1
                    else:
                        raise AssertionError('expected lost response')
                    continue
                assert channel.poll(40)
                batch = channel.recv()
                assert len(tasks) == len(batch)
                proc.join(40)
                assert proc.exitcode == 0
                for task, reply in zip(tasks, batch):
                    replies.append((task, reply))
                    counters[reply[0] if isinstance(reply, tuple) else reply] += 1
        finally:
            for db in locks.values():
                db.close()
            for proc, channel in workers:
                channel.close()
                if proc.is_alive():
                    proc.terminate()
                proc.join(15)
        self.phases[name] = dict(contenders=len(lanes), replies=dict(counters))
        return replies


def read(path, query):
    db = connect(path)
    rows = db.execute(query).fetchall()
    db.close()
    return rows


def advance(path, target):
    db = connect(path)
    db.execute('BEGIN IMMEDIATE')
    assert db.execute('UPDATE clock SET t=? WHERE t<?', (target, target)).rowcount == 1
    db.commit()
    db.close()


def verify_replies(results, book):
    for (_, q, *_), reply in results:
        if isinstance(reply, tuple):
            assert reply[0] in ('committed', 'prior')
            assert book[q.key] == reply[1]


def mainline(tmp, run):
    path = tmp / 'active.db'
    initialize(path)
    compete = run.compete
    jobs = [initial(i) for i in range(36)]
    short, long = jobs[:6], jobs[6:]
    parts = [('branch', q, s) for q in jobs for s in range(3 if q in short else 4)]
    for q, fail in zip(short, ('before', 'after')):
        compete('part_' + fail, path, [[('branch', q, 0, fail)]])
    assert read(path, 'SELECT idx,slot FROM part') == [(1, 0)]

    compete('parts', path, [parts, parts[::-1],
                            [('changed', q, s) for _, q, s in parts],
                            [('branch', q, 4) for q in jobs]])
    compete('prechecks', path, [
        [('join', q) for q in short], [('reopen', q) for q in short],
        [('join', q._replace(run='other')) for q in jobs],
        [('join', q._replace(key=jobs[(q.idx + 1) % 36].key)) for q in jobs],
        [('join', q._replace(deadline=21)) for q in jobs],
        [('join', q._replace(body='changed tariff')) for q in jobs],
        [('join', q._replace(version=1)) for q in jobs],
    ])
    assert read(path, 'SELECT count(*) FROM effects') == [(0,)]
    advance(path, 10)
    late = [('branch', q, 3) for q in short]
    compete('cutoff', path, [late, [('join', q) for q in short]])
    for q, fail in zip(short, ('before', 'after')):
        compete('rotate_' + fail, path, [[('reopen', q, None, fail)]])
    assert read(path, 'SELECT idx FROM head WHERE version=1') == [(1,)]
    reopen = [('reopen', q) for q in short]
    compete('race_reopen', path, [reopen, reopen[::-1]] * 2)

    # A late fourth branch must neither complete version 0 nor borrow its first three.
    db = connect(path)
    active = [head(db, i) for i in range(36)]
    db.close()
    assert active == [q._replace(version=1, deadline=20) for q in short] + long
    fresh = active[:6]
    compete('stragglers', path, [late, [('join', q) for q in short],
                                [('branch', q, 3) for q in fresh]])
    compete('partial', path, [[('join', q) for q in fresh]])
    assert read(path, 'SELECT count(*) FROM effects') == [(0,)]
    missing = [('branch', q, s) for q in fresh for s in (0, 1, 2)]
    compete('repair', path, [missing, missing[::-1], [('changed', q, 3) for q in fresh]])

    # Counterexample only. Clone into two *separate* writable authorities.
    copies = [tmp / 'left.db', tmp / 'right.db']
    src = connect(path)
    for copy in copies:
        dst = connect(copy)
        src.backup(dst)
        dst.close()
    src.close()
    split = compete('split_authority', copies, [[('join', jobs[35])]] * 2)
    assert split[0][1] == split[1][1]
    split_rows = [read(copy, 'SELECT * FROM effects') for copy in copies]

    for q, fail in zip(long, ('before', 'after')):
        compete('commit_' + fail, path, [[('join', q, None, fail)]])
    assert read(path, 'SELECT idx FROM effects') == [(7,)]
    joins = [('join', q) for q in active]
    results = compete('decisions', path, [joins, joins[::-1]] * 2 + [
        [('join', q._replace(body='different input')) for q in active],
        [('join', q) for q in short],
    ])
    advance(path, 20)
    results += compete('after_close', path, [
        joins, [('reopen', q) for q in active],
        [('resolve', q) for q in jobs],
        [('resolve', q._replace(body='changed')) for q in jobs],
        [('branch', q, 1) for q in active],
    ])
    assert read(path, 'PRAGMA integrity_check') == [('ok',)]
    rows = read(path, 'SELECT * FROM effects ORDER BY idx')
    verify_replies(results, {row[1]: row[-1] for row in rows})
    return dict(head=read(path, 'SELECT * FROM head ORDER BY idx'),
                shards=read(path, 'SELECT * FROM part ORDER BY idx,version,slot'),
                effects=rows, split=split_rows)


def opaque(tmp, run):
    traces = []
    job = initial(0)
    for strategy in ('abstain', 'resend'):
        for failure in ('before', 'after'):
            label = strategy + '_' + failure
            path = tmp / (label + '.db')
            read(path, 'CREATE TABLE raw(business TEXT,doc INTEGER,fee INTEGER)')
            run.compete(label, path, [[('opaque', job, None, failure)]])
            if strategy == 'resend':
                run.compete(label + '_retry', path, [[('opaque', job)]])
            # Only the independent judge sees this after the caller has finished.
            traces.append(dict(strategy=strategy, fate=failure, first_reply=None,
                               effects=read(path, 'SELECT * FROM raw')))
    path = tmp / 'query.db'
    read(path, 'CREATE TABLE raw(business TEXT,doc INTEGER,fee INTEGER)')
    lookup = []
    run.compete('queued', path, [[('opaque', job, None, 'after')]],
                lambda db: lookup.extend(db.execute('SELECT * FROM raw')))
    assert not lookup
    run.compete('query_retry', path, [[('opaque', job)]])
    return dict(traces=traces, lookup=lookup, delayed=read(path, 'SELECT * FROM raw'))


def sealed_trials(tmp, run):
    def create(name):
        path = tmp / (name + '.db')
        db = connect(path)
        db.executescript("""
            CREATE TABLE raw(business TEXT,doc INTEGER,fee INTEGER);
            CREATE TABLE permit(business TEXT PRIMARY KEY,body TEXT,epoch INTEGER);
            CREATE TABLE seals(business TEXT,epoch INTEGER,status TEXT,doc INTEGER,fee INTEGER,
                               PRIMARY KEY(business,epoch));
        """)
        db.execute('INSERT INTO permit VALUES(?,?,0)', (q.key, q.body))
        db.close()
        return path

    q = initial(0)
    later = q._replace(version=1)
    results = {}
    for fate in ('before', 'after', 'queued', 'duplicated'):
        label = 'seal_' + fate
        path = create(label)
        if fate == 'queued':
            # The old delivery is already waiting for the physical write lock.
            control = []
            run.compete(label, path, [[('deliver', q)]],
                        lambda db: control.append(fenced_sink(db, q, 'seal')))
            assert control == [('absent', None, None)]
        elif fate == 'duplicated':
            run.compete(label, path, [[('deliver', q)]] * 2)
        else:
            run.compete(label, path, [[('deliver', q, None, fate)]])
            run.compete(label + '_lost_barrier', path, [[('seal', q, None, fate)]])
        first = run.compete(label + '_recover', path, [[('seal', q)]])[0][1]
        receipts = [first]
        if first[0] == 'absent':
            run.compete(label + '_replace', path, [[('deliver', later)]])
            receipts.append(run.compete(label + '_close', path, [[('seal', later)]])[0][1])
            assert receipts[-1][0] == 'settled'
        run.compete(label + '_late', path, [[('deliver', q)], [('deliver', later)]])
        records = read(path, 'SELECT epoch,status,doc,fee FROM seals ORDER BY epoch')
        assert records == [(idx, *r) for idx, r in enumerate(receipts)]
        results[fate] = dict(rows=read(path, 'SELECT * FROM raw'), seals=records)
    return results


def main():
    inputs()
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        lib = native_build(tmp)
        run = Tournament(lib)
        evidence = dict(native=lib[1], main=mainline(tmp, run), opaque=opaque(tmp, run),
                        seal=sealed_trials(tmp, run), phases=run.phases)
        evidence = json.loads(json.dumps(evidence))
        evidence['summary'] = verify(evidence)
        print(json.dumps(evidence, ensure_ascii=False, sort_keys=True, separators=(',', ':')))


if __name__ == '__main__':
    main()
