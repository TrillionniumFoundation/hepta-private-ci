"""Trusted local processes. The only consume operation is an insert in a reader's SQLite file."""
import base64
import json
import os
from hashlib import sha256
from pathlib import Path
import socket
import select
import sqlite3
import uuid
import struct
import sys

for env in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS'):
    os.environ[env] = '1'

HERE = Path(__file__).resolve().parent
R14 = Path(os.environ.get('R14', HERE.parents[1]/'decentralized-cell-learning-r14-20261213')).resolve()
R13 = R14.parent/'decentralized-cell-learning-r13-20261212'
sys.path.insert(0, str(R14/'shadow'))
from node import Source, Replica, check, PACK, bounded, parse

if not __debug__:
    raise RuntimeError('assertions required')

SOURCES = tuple(range(4))


def pack(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def checksum(blob):
    return sha256(blob).hexdigest()


def send(conn, data):
    raw = pack(data)
    conn.sendall(struct.pack('<I', len(raw))+raw)
    return len(raw)+4


def recv(conn):
    size, = struct.unpack('<I', conn.recv(4, socket.MSG_WAITALL))
    check(0 < size <= 1_000_000, 'message size')
    blob = conn.recv(size, socket.MSG_WAITALL)
    check(len(blob) == size, 'truncated')
    return json.loads(blob), size+4


class Blocked(Exception):
    pass


def call(s, command, *args, meter=None):
    token = uuid.uuid4().hex
    s.settimeout(0.35 if meter is not None else 10)
    outbound = send(s, [token, command, args])
    if meter is not None:
        meter[0] += outbound
        meter[2] += 1
    # A request buffered on a link can arrive when the far end restarts.
    for _ in range(16):
        (reply, ok, value), inbound = recv(s)
        if meter is not None:
            meter[1] += inbound
        if reply == token:
            if not ok:
                raise Blocked(value)
            return value
    raise Blocked('too many delayed replies')


class Home:
    """One event-loop owner. Every rights or ticket mutation is local to this database."""
    def __init__(self, root, slot, new):
        self.slot = slot
        self.store = Source(root/f'home{slot}.db', slot, create=new)
        with self.store.tx() as db:
            if new:
                db.execute('CREATE TABLE permits(id TEXT PRIMARY KEY, rev, state)')
                db.execute('CREATE TABLE cuts(u,g,v, PRIMARY KEY(u,g))')
            else:
                db.execute('SELECT * FROM permits LIMIT 1')
                db.execute('SELECT * FROM cuts LIMIT 1')

    def status(self, user, generation):
        db = self.store.db
        cut = db.execute('SELECT v FROM cuts WHERE u=? AND g=?', (user,generation)).fetchone()
        check(cut is not None, 'no recorded cut')
        count, = db.execute("SELECT count(*) FROM permits WHERE state='open' AND rev<?", cut).fetchone()
        return [cut[0], count, count == 0]

    def handle(self, op, args):
        store, db = self.store, self.store.db
        if op == 'grant':
            u, g, role = args
            old = db.execute('SELECT g,retired FROM rights WHERE u=?', (u,)).fetchone()
            if old and old[1] and g > old[0]:
                check(self.status(u, old[0])[2], 'outstanding readers')
            return store.decide(u, g, role, True)
        if op == 'retire':
            u, g, role = args
            # R14 commits event removal first. A restart in between requires retry of
            # this command. A missing cut cannot issue an ack or admit a rejoin.
            if not db.execute('SELECT v FROM cuts WHERE u=? AND g=?', (u,g)).fetchone():
                row = db.execute('SELECT g FROM rights WHERE u=?', (u,)).fetchone()
                check(row == (g,), 'unknown generation')
                store.decide(u, g, role, False)
                with store.tx() as cur:
                    cur.execute('INSERT INTO cuts SELECT ?,?,v FROM snapshot', (u,g))
            return self.status(u,g)
        if op == 'status':
            return self.status(*args)
        if op == 'init':
            users, obs, terminal = args
            for user in users:
                for role in ('user','provider'):
                    store.decide(user,0,role,True)
            return [store.observe(obs), store.feedback(terminal)]
        if op == 'observe':
            return store.observe(args[0])
        if op == 'feedback':
            return store.feedback(args[0])
        if op == 'view':
            # Negative control only. No authorization accompanies this view.
            return checksum(store.packet())
        if op == 'reserve':
            rid, known = args
            with store.tx() as tx:
                msg = store._packet(tx)
                rev = PACK.unpack_from(msg)[2]
                token = checksum(msg)
                prev = tx.execute('SELECT rev,state FROM permits WHERE id=?', (rid,)).fetchone()
                if prev is None:
                    tx.execute("INSERT INTO permits VALUES (?,?,'open')", (rid,rev))
                else:
                    check(prev == (rev,'open'), 'old or settled reservation')
            return [rid, self.slot, rev, token,
                    None if known == token else base64.b64encode(msg).decode()]
        if op == 'validate':
            rid, rev = args
            with store.tx() as tx:
                permit = tx.execute('SELECT rev,state FROM permits WHERE id=?', (rid,)).fetchone()
                current, = tx.execute('SELECT v FROM snapshot').fetchone()
                check(permit == (current,'open') and current == rev, 'snapshot moved')
                return [rid, self.slot, current]
        if op == 'settle':
            rid, state = args
            check(state in ('aborted','consumed'), 'nonfinal')
            with store.tx() as tx:
                old = tx.execute('SELECT state FROM permits WHERE id=?', (rid,)).fetchone()
                if old is None:
                    check(state == 'aborted', 'consume without reservation')
                    tx.execute("INSERT INTO permits VALUES (?,-1,'aborted')", (rid,))
                else:
                    check(old[0] in ('open',state), 'conflicting outcome')
                    tx.execute('UPDATE permits SET state=? WHERE id=?', (state,rid))
            return [rid,state]
        raise ValueError('unknown owner operation')


class Reader:
    """One reader process, with durable intents and a transactionally coupled consumer."""
    def __init__(self, root, slot, new):
        self.slot, self.root = slot, root
        self.store = Replica(root/f'reader{slot}.db', len(SOURCES), create=new)
        self.meter = [0,0,0]
        with self.store.tx() as tx:
            if new:
                tx.execute('CREATE TABLE reader_slot(slot INTEGER)')
                tx.execute('INSERT INTO reader_slot VALUES (?)', (slot,))
                tx.execute('CREATE TABLE intent(id TEXT PRIMARY KEY,state TEXT,body TEXT)')
                tx.execute('CREATE TABLE used(id TEXT PRIMARY KEY,receipt TEXT)')
            check(tx.execute('SELECT slot FROM reader_slot').fetchall() == [(slot,)], 'wrong reader slot')
            # A restart never tries to consume an old prepared result.
            tx.execute("UPDATE intent SET state='aborted',body=NULL WHERE state IN ('pending','armed')")

    def ask(self, index, cmd, *args):
        return call(self.outgoing[index], cmd, *args, meter=self.meter)

    def settle(self, rid):
        state, = self.store.db.execute('SELECT state FROM intent WHERE id=?', (rid,)).fetchone()
        check(state in ('aborted','consumed'), 'unresolved intent')
        absent = []
        for i in SOURCES:
            try:
                reply = self.ask(i, 'settle', rid, state)
                check(reply == [rid, state], 'receipt mismatch')
            except (Blocked,OSError):
                absent.append(i)
        return [state, absent]

    def arm(self, rid, bits, force):
        check(rid.startswith(f'{self.slot}/') and len(rid)<=80, 'reader scope')
        for b in bits:
            bounded(b,1<<61)
        with self.store.tx() as tx:
            check(not tx.execute('SELECT 1 FROM intent WHERE id=?',(rid,)).fetchone(), 'consumed or repeated id')
            tx.execute("INSERT INTO intent VALUES (?,'pending',NULL)", (rid,))
        try:
            db = self.store.db
            local = {p: checksum(pkt) for p,pkt in db.execute('SELECT p,packet FROM latest')}
            frontier, revisions = [], []
            for i in SOURCES:
                take = self.ask(i, 'reserve', rid, None if force else local.get(i))
                name, owner, rev, token, body = take
                check((name, owner) == (rid, i), 'reservation binding')
                if body is not None:
                    msg = base64.b64decode(body, validate=True)
                    check(parse(msg)[:2] == (i, rev), 'origin')
                    self.store.deliver(msg, bytes.fromhex(token))
                else:
                    check(local.get(i)==token,'cache miss')
                revisions.append(rev)
                frontier.append(bytes.fromhex(token))
            n, head, actions, terminal = self.store.predict(frontier, bits)
            check(bool(n), 'empty model')
            # Requests are served by independent homes. No lock crosses this RPC.
            for i,rev in enumerate(revisions):
                check(self.ask(i,'validate',rid,rev) == [rid,i,rev], 'old validation')
            proposal = dict(model=head, count=n, terminals=terminal, actions=actions,
                            input_digest=checksum(pack(bits)), revisions=revisions,
                            frontier=[x.hex() for x in frontier])
            with self.store.tx() as tx:
                made = tx.execute("UPDATE intent SET state='armed',body=? WHERE id=? AND state='pending'",
                                  (pack(proposal).decode(),rid)).rowcount
                check(made==1,'no pending request')
            return [rid, revisions]
        except Exception:
            with self.store.tx() as tx:
                tx.execute("UPDATE intent SET state='aborted',body=NULL WHERE id=?", (rid,))
            self.settle(rid)
            raise

    def use(self, rid, deferred):
        with self.store.tx() as tx:
            row = tx.execute("SELECT body FROM intent WHERE id=? AND state='armed'", (rid,)).fetchone()
            check(row is not None, 'not armed')
            proposal = json.loads(row[0])
            # This local journal is the actual, unique consumption sink in the lab.
            # External side effects cannot be inferred from such a journal.
            tx.execute('INSERT INTO used VALUES (?,?)', (rid,checksum(pack(proposal))))
            tx.execute("UPDATE intent SET state='consumed',body=NULL WHERE id=?", (rid,))
        if not deferred:
            self.settle(rid)
        return proposal

    def handle(self, op, args):
        if op == 'read':
            rid, bits, force = args
            self.arm(rid, bits, force)
            return self.use(rid, False)
        if op == 'arm':
            return self.arm(*args)
        if op == 'consume':
            return self.use(*args)
        if op == 'settle':
            return self.settle(*args)
        if op == 'count':
            return self.store.db.execute('SELECT count(*) FROM used WHERE id=?', args).fetchone()[0]
        if op == 'meter':
            result, self.meter = self.meter, [0,0,0]
            return result
        if op == 'peek':
            # Counterexample only. Simulate a queued read with no reservation.
            first = [self.ask(i, 'view') for i in SOURCES]
            guess = self.store.predict([bytes.fromhex(z) for z in first], args[0])
            second = [self.ask(i, 'view') for i in SOURCES]
            check(first == second, 'snapshots differ')
            return [guess[1], guess[2]]
        raise ValueError('unknown reader operation')


def daemon(root, name, new, config):
    root = Path(root)
    obj = (Home if name[0]=='p' else Reader)(root, int(name[1]), new)
    incoming = [socket.socket(fileno=fd) for fd in config[0]]
    obj.outgoing = [socket.socket(fileno=fd) for fd in config[1]]
    print('ready', flush=True)
    while True:
        waiting, _, _ = select.select(incoming, [], [])
        conn = waiting[0]
        (token, op, args), _ = recv(conn)
        if op == 'stop':
            send(conn,[token,True,None])
            break
        try:
            if conn != incoming[0]:
                check(op in ('reserve','validate','settle','view'), 'read channel')
                if op != 'view':
                    reader = incoming.index(conn)-1
                    check(args[0].startswith(f'{reader}/'), 'wrong reader channel')
            reply = [token, True, obj.handle(op,args)]
        except (ValueError,PermissionError,Blocked,OSError,sqlite3.IntegrityError) as err:
            reply = [token, False, str(err)]
        send(conn, reply)
    obj.store.close()
    for conn in incoming+obj.outgoing:
        conn.close()


if __name__=='__main__':
    daemon(sys.argv[1],sys.argv[2],sys.argv[3]=='new',json.loads(sys.argv[4]))
