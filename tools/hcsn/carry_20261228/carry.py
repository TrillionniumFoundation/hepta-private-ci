"""Local CLI and context-managed Python API. Only this command writes accepted session changes."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from portable import Machine,base,require,FRAME_SIZE

SCHEMA=1


def connect(path):
    uri=Path(path).absolute().as_uri()+'?mode=rw'
    db=sqlite3.connect(uri,uri=True,timeout=20)
    db.execute('PRAGMA trusted_schema=OFF')
    db.execute('PRAGMA synchronous=FULL')
    return db


def exclusive(path):
    return os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)


def initialize(path,backup=None,expected=None):
    state=Path(path)
    m=Machine()
    if backup is not None:
        file=Path(backup)
        require(file.stat().st_size==FRAME_SIZE,'snapshot size')
        data=file.read_bytes()
        require(sha256(data).hexdigest()==expected,'backup digest')
        m.restore(data)
    else:
        require(expected is None,'unexpected backup digest')
        data=m.frame()
    os.close(exclusive(state))
    try:
        with closing(connect(state)) as db,db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('PRAGMA user_version=1')
            db.execute('CREATE TABLE cell (id INTEGER PRIMARY KEY CHECK(id=1),rev INTEGER NOT NULL, body BLOB NOT NULL)')
            db.execute('INSERT INTO cell VALUES(1,?,?)',(m.version,data))
    except Exception:
        state.unlink(missing_ok=True)
        raise
    return m.info()


class Cell:
    """One connection per caller. Writes require the last observed global revision."""
    def __init__(self,path):
        self.machine=Machine()
        self.db=connect(path)
        try:
            require(self.db.execute('PRAGMA user_version').fetchone()==(SCHEMA,),'unknown session')
            self._sync()
        except Exception:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def close(self):
        self.db.close()

    def __exit__(self,*exc):
        self.close()

    def _sync(self):
        row=self.db.execute('SELECT rev, body FROM cell WHERE id=1').fetchone()
        require(row is not None,'missing session')
        self.machine.restore(row[1])
        require(self.machine.version==row[0],'wrong revision')
        return self.machine

    def status(self):
        return self._sync().info()

    def get(self,key):
        return self._sync().lookup(key)

    def _change(self,source,key,action,value,expected):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            m=self._sync()
            m.update(source,key,action,value,expected)
            data=m.frame()
            result=m.lookup(key)
            n=self.db.execute('UPDATE cell SET rev=?, body=? WHERE id=1 AND rev=?',
                              (m.version,data,expected)).rowcount
            require(n==1,'concurrent write')
        return result

    def put(self,source,key,value,expected):
        return self._change(source,key,'put',value,expected)

    def delete(self,source,key,expected):
        return self._change(source,key,'delete',None,expected)

    def undo(self,source,key,expected):
        return self._change(source,key,'undo',None,expected)

    def intent(self,*texts):
        return self._sync().intent(list(texts))[0]

    def events(self,records):
        return self._sync().events(records)[0]

    def backup(self,path):
        m=self._sync()
        data=m.frame()
        with os.fdopen(exclusive(path),'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        return dict(revision=m.version,sha256=sha256(data).hexdigest(),bytes=len(data))


def main():
    p=argparse.ArgumentParser(description='0.1B HCSN local session')
    p.add_argument('--state',required=True,type=Path,help='session SQLite file')
    sub=p.add_subparsers(dest='op',required=True)
    for k in ('init','status','verify'):
        sub.add_parser(k)
    sub.add_parser('intent').add_argument('text',nargs='+')
    sub.add_parser('events').add_argument('path',type=Path)
    sub.add_parser('get').add_argument('key',type=int)
    sub.add_parser('backup').add_argument('path',type=Path)
    r=sub.add_parser('restore')
    r.add_argument('path',type=Path)
    r.add_argument('--sha256',required=True)
    for k in ('put','delete','undo'):
        s=sub.add_parser(k)
        s.add_argument('source',type=int)
        s.add_argument('key',type=int)
        if k=='put':
            s.add_argument('value',type=int)
        s.add_argument('--expect',required=True,type=int)
    a=p.parse_args()
    if a.op=='init':
        return initialize(a.state)
    if a.op=='restore':
        return initialize(a.state,a.path,a.sha256)
    with Cell(a.state) as c:
        if a.op=='status':
            return c.status()
        if a.op=='verify':
            return c.events(base.DEMO)
        if a.op=='events':
            return c.events(json.loads(a.path.read_bytes()))
        if a.op=='intent':
            return c.intent(*a.text)
        if a.op=='backup':
            return c.backup(a.path)
        if a.op=='get':
            return c.get(a.key)
        if a.op=='put':
            return c.put(a.source,a.key,a.value,a.expect)
        if a.op=='undo':
            return c.undo(a.source,a.key,a.expect)
        return c.delete(a.source,a.key,a.expect)


if __name__=='__main__':
    try:
        print(json.dumps(main(),ensure_ascii=False,allow_nan=False))
    except (ValueError,OSError,sqlite3.Error) as error:
        print(json.dumps({'error':str(error)},ensure_ascii=False),file=sys.stderr)
        raise SystemExit(2)
