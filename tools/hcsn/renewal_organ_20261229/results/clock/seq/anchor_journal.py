"""Reference single-database protocol. Never contact a real service during replay."""
from pathlib import Path
import sqlite3,json,hashlib
from anchor_alarm import ScreenBook
from seq_e import check

def canon(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)

class Journal:
    """Replay on open, CAS on each event. An exception invalidates this handle."""
    def __init__(self,path,versions,weights,study,engine=None,mode='python'):
        check(len(versions)==3 and all(type(v)is str and v for v in (*versions,study)))
        check(weights and all(type(w)is int and w>0 for w in weights))
        code={s:hashlib.sha256(Path(__file__).with_name(s).read_bytes()).hexdigest()
              for s in ('seq_e.py','seq.hepta','seq_anchor.py','anchor_alarm.py','anchor_journal.py')}
        descriptor=canon([list(versions),list(weights),study,code])
        self.book=ScreenBook(*versions,weights,True,engine,mode)
        self.n=0
        self.db=sqlite3.connect(path,isolation_level=None)
        try:
            self.db.execute('PRAGMA synchronous=FULL')
            self.db.execute('BEGIN IMMEDIATE')
            self.db.execute('CREATE TABLE IF NOT EXISTS events (n INTEGER PRIMARY KEY, data TEXT NOT NULL)')
            self.db.execute('INSERT OR IGNORE INTO events VALUES(0,?)',(descriptor,))
            for n,data in self.db.execute('SELECT n,data FROM events ORDER BY n'):
                if n==0:check(data==descriptor,'different genesis')
                else:
                    check(n==self.n+1,'event gap')
                    self.book.apply(*json.loads(data))
                    self.n=n
            self.db.execute('COMMIT')
        except BaseException:
            self.close()
            raise
    def append(self,*event):
        raw=canon(event)
        try:
            self.db.execute('BEGIN IMMEDIATE')
            check(self.db.execute('SELECT MAX(n) FROM events').fetchone()[0]==self.n,'stale writer')
            outcome=self.book.apply(*json.loads(raw))
            self.db.execute('INSERT INTO events VALUES(?,?)',(self.n+1,raw))
            self.db.execute('COMMIT')
            self.n+=1
            return outcome
        except BaseException:
            self.close()
            raise
    def close(self):
        if self.db is not None:
            self.db.close()
            self.db=None
