"""SQLite writer owned by the isolated form. No external calendar or alarm daemon."""
from dataclasses import dataclass
from hashlib import sha256
import sqlite3
from .contract import canonical,decode,digest,instant,require,validate,zone


def matches(r,s):
    if r['object']!=s['object']:
        return False
    if any(k in s and r[k]!=s[k] for k in ('id','title','start_utc')):
        return False
    if 'date' in s or 'time' in s:
        local = instant(r['start_utc']).astimezone(zone(s['timezone']))
        if 'date' in s and local.date().isoformat()!=s['date']:
            return False
        if 'time' in s and local.strftime('%H:%M:%S')!=(s['time'] if len(s['time'])==8 else s['time']+':00'):
            return False
    return True


def conflict(row,s):
    if row['object']!=s['object']:
        return False
    if row['object']=='alarm':
        return row['start_utc']==s['start_utc']
    return row['start_utc']<s['end_utc'] and s['start_utc']<row['end_utc']


@dataclass(frozen=True)
class Inverse:
    before: bytes
    after: str
    serial: int


class Store:
    def __init__(self,path):
        require(not path.exists())
        self.conn = sqlite3.connect(path)
        with self.conn:
            self.conn.execute('CREATE TABLE records(id TEXT PRIMARY KEY,kind TEXT,title TEXT,starts TEXT,ends TEXT,zone TEXT)')
            self.conn.execute('CREATE TABLE metadata(revision INTEGER,serial INTEGER)')
            self.conn.execute('INSERT INTO metadata VALUES(0,0)')
        self.history = []

    def close(self):
        self.conn.close()

    def current(self):
        return [dict(id=i,object=k,title=t,start_utc=a,end_utc=b,timezone=z)
                for i,k,t,a,b,z in self.conn.execute('SELECT id,kind,title,starts,ends,zone FROM records ORDER BY id')]

    def meta(self):
        return self.conn.execute('SELECT revision,serial FROM metadata').fetchone()

    def _insert(self,row):
        self.conn.execute('INSERT INTO records VALUES(?,?,?,?,?,?)',
                          tuple(row[k] for k in ('id','object','title','start_utc','end_utc','timezone')))

    def submit(self,item,rev):
        s = validate(item)['draft']
        before = self.current()
        actual,serial = self.meta()
        if actual!=rev:
            return 'stale_revision',before
        if s['action']=='query':
            return 'listed',[r for r in before if matches(r,s)]
        if s['action']=='set':
            if any(conflict(r,s) for r in before):
                return 'conflict',before
            next_id = serial+1
            row = dict(id=s['object'][0].upper()+str(next_id),object=s['object'],title=s.get('title'),
                       start_utc=s['start_utc'],end_utc=s.get('end_utc'),timezone=s['timezone'])
            outcome = 'added'
        else:
            hits = [row for row in before if matches(row,s)]
            if len(hits)!=1:
                return ('not_found' if not hits else 'ambiguous'),before
            outcome,next_id = 'removed',serial
        with self.conn:
            self.conn.execute('BEGIN IMMEDIATE')
            require(self.meta()==(actual,serial) and self.current()==before)
            if outcome=='added':
                self._insert(row)
            else:
                self.conn.execute('DELETE FROM records WHERE id=?',(hits[0]['id'],))
            self.conn.execute('UPDATE metadata SET revision=?,serial=?',(actual+1,next_id))
            after = self.current()
        self.history.append(Inverse(canonical(before),digest([after,next_id]),serial))
        return outcome,after

    def undo(self,rev):
        actual,serial = self.meta()
        state = self.current()
        if actual!=rev:
            return 'stale_revision',state
        if not self.history:
            return 'no_history',state
        item = self.history[-1]
        if digest([state,serial])!=item.after:
            return 'drift',state
        target = decode(item.before)
        with self.conn:
            self.conn.execute('BEGIN IMMEDIATE')
            require(self.meta()==(actual,serial) and self.current()==state)
            self.conn.execute('DELETE FROM records')
            for row in target:
                self._insert(row)
            self.conn.execute('UPDATE metadata SET revision=?,serial=?',(actual+1,item.serial))
            require(self.current()==target)
        self.history.pop()
        return 'undone',target


def frame(sequence,rev,item):
    return canonical(dict(sequence=sequence,rev=rev,item=item)).hex()


class Port:
    """One-shot exact-frame acceptance. Even a failed form submission spends its grant."""
    def __init__(self,store):
        self.store = store
        self.permit = None
        self.sequence = 0

    def authorize(self,seq,rev,item):
        require(self.permit is None and type(seq) is int and seq==self.sequence+1)
        require(rev==self.store.meta()[0] and type(rev) is int)
        if item!='undo':
            validate(item)
        value = frame(seq,rev,item)
        self.permit = sha256(value.encode('ascii')).digest()
        self.sequence = seq
        return value

    def accept(self,value):
        token,self.permit = self.permit,None
        if (not token or type(value) is not str or not value.isascii() or
                sha256(value.encode('ascii')).digest()!=token):
            return 'rejected',self.store.current()
        obj = decode(bytes.fromhex(value))
        require(obj['sequence']==self.sequence)
        if obj['item']=='undo':
            return self.store.undo(obj['rev'])
        return self.store.submit(obj['item'],obj['rev'])
