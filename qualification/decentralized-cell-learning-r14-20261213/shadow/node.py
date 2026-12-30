"""Opt-in local callbacks and versioned shadow reads. Only trusted hosts assign ids and grants."""
from contextlib import contextmanager, ExitStack, closing
from hashlib import sha256
from pathlib import Path
import os
import sqlite3
import struct
import zlib

import numpy as np

SCHEMA = sha256(b'public-trace.first.61.27.v1').digest()
MAGIC = sha256(b'hepta.r14.shadow.g62.y27.terminal2.turn64.v1' + SCHEMA).digest()
LIMIT = 65536
Q = 1 << 24
PACK = struct.Struct('>32sBQQQQQ')
BODY = 62 * 89 * 4


def check(ok, message):
    if not ok:
        raise ValueError(message)


def bounded(n, limit=2**31):
    check(type(n) is int and 0 <= n < limit, 'bounded integer required')
    return n


def stats(events):
    x = np.empty((len(events),62), dtype=np.int64)
    y = np.zeros((len(events),27), dtype=np.int64)
    if events:
        b, a = np.array(events, dtype=np.int64).T
        x[:,:61] = (b[:,None] >> np.arange(61)) & 1
        x[:,61] = 1
        y[np.arange(len(events)),a] = 1
    return np.hstack((x.T@x, x.T@y))


def digest(w):
    # Fixed generation 1 for bit comparison with observer/observe.rs.
    # Authority and liveness use a distinct per-origin frontier.
    stamps = []
    for label, h in [(b'observer:first',w[:14]),(b'observer:last',w[14:])]:
        v = np.vstack((h,np.zeros((2,62),dtype=np.int64)))
        raw = (b'hepta.neuron.cell-head.v1' + struct.pack('>Q',len(label)) + label +
               struct.pack('>Q',1) + SCHEMA + struct.pack('>4Q',61,len(h),0,61*len(v)) +
               v[:,:61].astype('>i8').tobytes() + struct.pack('>Q',len(v)) +
               v[:,61].astype('>i8').tobytes())
        stamps.append(sha256(raw).digest())
    return sha256(b''.join(stamps)).hexdigest()


def fit(s):
    check(0 < s[61,61] <= LIMIT, 'empty or oversized training set')
    w = np.linalg.solve(s[:,:62]+4*np.eye(62), s[:,62:]).T
    scale = Q
    while scale * np.abs(w).sum(axis=1).max() + 64 > 8*Q:
        scale *= .5
    z = np.copysign(np.floor(np.abs(w)*scale+.5),w).astype('i8')
    check(np.abs(z).sum(axis=1).max() <= 8*Q, 'score range')
    return z


class Store:
    def __init__(self, file, role, create, ddl):
        p = Path(file).resolve()
        if create:
            # Bootstrap is explicit and exclusive. Opening a lost database must fail.
            os.close(os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        self.db = sqlite3.connect(p.as_uri()+'?mode=rw',uri=True,isolation_level=None,timeout=20)
        try:
            self.db.execute('PRAGMA synchronous=FULL')
            self.db.execute('PRAGMA secure_delete=ON')
            if create:
                with self.tx() as db:
                    db.execute('CREATE TABLE identity (role TEXT, contract BLOB)')
                    db.execute('INSERT INTO identity VALUES (?,?)',(role,MAGIC))
                    for stmt in ddl:
                        db.execute(stmt)
            check(self.db.execute('SELECT * FROM identity').fetchall()==[(role,MAGIC)],'wrong store')
        except BaseException:
            self.close()
            raise

    @contextmanager
    def tx(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield self.db
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def close(self):
        self.db.close()


class Source(Store):
    """One disjoint teacher shard. A grant includes permission to release statistics to this test."""
    def __init__(self,file,source,create=False):
        self.source = bounded(source,256)
        super().__init__(file, 'source/'+str(source), create, [
            'CREATE TABLE rights (u PRIMARY KEY,g,user_ok,provider_ok,retired)',
            'CREATE TABLE events (u,g,e,b,a,episode,success,turns,PRIMARY KEY(u,g,e),UNIQUE(u,g,episode))',
            'CREATE TABLE snapshot (v INTEGER, data BLOB)',
            'INSERT INTO snapshot VALUES(0,zeroblob(%d))' % BODY])

    def _update(self,db,change=None):
        if change is None:
            db.execute('UPDATE snapshot SET v=v+1')
        else:
            old, = db.execute('SELECT data FROM snapshot').fetchone()
            total = np.frombuffer(old,'<i4').reshape(62,89) + change
            check(0 <= total[61,61] <= LIMIT and total.min()>=0,'count bound')
            db.execute('UPDATE snapshot SET v=v+1,data=?',(total.astype('<i4').tobytes(),))

    def decide(self,user,g,role,allow):
        bounded(user)
        bounded(g)
        check(role in ('user','provider') and type(allow) is bool,'independent decision required')
        with self.tx() as db:
            old = db.execute('SELECT g,user_ok,provider_ok,retired FROM rights WHERE u=?',(user,)).fetchone()
            if old and (g < old[0] or (g==old[0] and old[3])):
                if allow:
                    raise PermissionError('retired generation')
                return False
            if old and not old[3] and g != old[0]:
                raise PermissionError('withdraw previous generation')
            flags = list(old[1:3]) if old and g==old[0] else [0,0]
            if allow:
                flags[int(role=='provider')] = 1
            else:
                delta = stats(db.execute('SELECT b,a FROM events WHERE u=?',(user,)).fetchall())
                db.execute('DELETE FROM events WHERE u=?',(user,))
                flags = [0,0]
                self._update(db,-delta)
            db.execute('INSERT OR REPLACE INTO rights VALUES(?,?,?,?,?)',(user,g,*flags,int(not allow)))
            return True

    @staticmethod
    def _require(db,u,g):
        if not db.execute('SELECT 1 FROM rights WHERE u=? AND g=? AND user_ok=1 AND provider_ok=1 '
                          'AND retired=0',(bounded(u),bounded(g))).fetchone():
            raise PermissionError('both grants required')

    def observe(self,rows):
        """Append finalized visible actions as an atomic batch. No raw payload accepted."""
        with self.tx() as db:
            fresh = []
            for u,g,e,b,a,episode in rows:
                self._require(db,u,g)
                key = u,g,bounded(e)
                pair = bounded(b,1<<61),bounded(a,27),None if episode is None else bounded(episode)
                last = db.execute('SELECT b,a,episode FROM events WHERE u=? AND g=? AND e=?',key).fetchone()
                if last is not None:
                    check(last==pair,'event changed')
                else:
                    db.execute('INSERT INTO events VALUES(?,?,?,?,?,?,NULL,NULL)',key+pair)
                    fresh.append(pair[:2])
                    check(len(fresh)<=LIMIT,'batch bound')
            if fresh:
                self._update(db,stats(fresh))
            return len(fresh)

    def feedback(self,rows):
        """Independent simulator monitor labels just one registered anchor per episode."""
        with self.tx() as db:
            count = 0
            for u,g,e,r,n in rows:
                self._require(db,u,g)
                key = u,g,bounded(e)
                pair = bounded(r,2),bounded(n,65)
                last = db.execute('SELECT success,turns FROM events WHERE u=? AND g=? AND e=? AND episode IS NOT NULL',key).fetchone()
                check(last is not None,'missing anchor')
                if last == (None,None):
                    db.execute('UPDATE events SET success=?,turns=? WHERE u=? AND g=? AND e=?',pair+key)
                    count += 1
                else:
                    check(last==pair,'terminal changed')
            if count:
                self._update(db)
            return count

    def packet(self):
        with self.tx() as db:
            return self._packet(db)

    def _packet(self,db):
        v,body = db.execute('SELECT * FROM snapshot').fetchone()
        n,m,s,t = db.execute('SELECT COUNT(*),COUNT(success),COALESCE(SUM(success),0),'
                             'COALESCE(SUM(turns),0) FROM events').fetchone()
        return PACK.pack(MAGIC,self.source,v,n,m,s,t)+zlib.compress(body,3)




@contextmanager
def current(files):
    """Local reference barrier only. Lock shard homes in roster order through the decision."""
    with ExitStack() as stack:
        hashes = []
        for p,path in enumerate(files):
            holder = stack.enter_context(closing(Source(path,p)))
            db = stack.enter_context(holder.tx())
            hashes.append(sha256(holder._packet(db)).digest())
        yield tuple(hashes)


def parse(packet):
    check(PACK.size<len(packet)<=PACK.size+BODY+64,'packet size')
    magic,p,v,n,m,s,t = PACK.unpack_from(packet)
    check(magic==MAGIC and v<2**63 and s<=m<=n<=LIMIT and t<=m*64,'contract')
    decoder = zlib.decompressobj()
    raw = decoder.decompress(packet[PACK.size:],BODY+1)
    check(decoder.eof and not decoder.unused_data and len(raw)==BODY,'payload size')
    x = np.frombuffer(raw,'<i4').reshape(62,89).astype('i8')
    check(x[61,61]==n and x.min()>=0 and x.max()<=n and
          np.array_equal(x[:,:62], x[:,:62].T) and np.array_equal(x[:,61],x[:,62:].sum(1)) and
          np.array_equal(x[:,:62].diagonal(),x[:,61]),'invalid moments')
    return p,v,x,m,s,t


class Replica(Store):
    """Trusted snapshots. The caller must supply an independent, fresh full roster each read."""
    def __init__(self,file,width,create=False):
        self.width = bounded(width,257)
        check(width>0,'empty roster')
        super().__init__(file,'reader/'+str(width),create,[
            'CREATE TABLE latest (p PRIMARY KEY,v,packet BLOB)'])

    def deliver(self,msg,expected):
        check(sha256(msg).digest()==expected,'transport mismatch')
        p,v,*_ = parse(msg)
        check(p < self.width,'unregistered')
        with self.tx() as db:
            old = db.execute('SELECT v,packet FROM latest WHERE p=?',(p,)).fetchone()
            if old and v<=old[0]:
                check(v!=old[0] or msg==old[1],'fork at same sequence')
                return 'older' if v<old[0] else 'duplicate'
            db.execute('INSERT OR REPLACE INTO latest VALUES (?,?,?)',(p,v,msg))
            return 'accepted'

    def predict(self,frontier,queries):
        with self.tx() as db:
            rows = db.execute('SELECT p,v,packet FROM latest ORDER BY p').fetchall()
            check(len(rows)==len(frontier)==self.width,'incomplete roster')
            total = np.zeros((62,89),dtype='i8')
            terminals = []
            for i,(p,v,msg) in enumerate(rows):
                check(i==p and sha256(msg).digest()==frontier[i],'stale or wrong frontier')
                src,rev,x,m,s,t = parse(msg)
                check((p,v)==(src,rev),'wrong source')
                total += x
                terminals.append((m,s,t))
            n = int(total[61,61])
            bits = np.asarray([bounded(b,1<<61) for b in queries],dtype='i8')
            if n==0:
                return 0,None,[None]*len(bits),terminals
            w = fit(total)
            x = ((bits[:,None] >> np.arange(61)) & 1)
            return n,digest(w),(x@w[:,:61].T+w[:,61]).argmax(1).tolist(),terminals
