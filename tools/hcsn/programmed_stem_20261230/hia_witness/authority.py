"""Witness B only stores digests, clock metadata and a terminal revocation bit."""
from contextlib import contextmanager
import json
import os
import sqlite3
from chain import pack,require,tip,validate,verify


def cut(q,label):
    if q.get('cut')==label:
        os._exit({'b_before_commit':81,'b_after_commit':82}[label])


class Witness:
    def __init__(self,base):
        self.file = base/'ledger.db'

    @contextmanager
    def conn(self,create=False):
        if create:
            require(not self.file.exists(),'already_enrolled')
        else:
            require(self.file.is_file(),'missing_ledger')
        mode = 'rwc' if create else 'rw'
        c = sqlite3.connect(self.file.as_uri()+'?mode='+mode,uri=True,
                            timeout=15,isolation_level=None)
        try:
            require(c.execute('PRAGMA journal_mode=DELETE').fetchone()==('delete',),'journal')
            c.execute('PRAGMA synchronous=FULL')
            yield c
        finally:
            c.close()

    @staticmethod
    def rows(c):
        rows = c.execute('SELECT i,record FROM log ORDER BY i').fetchall()
        result = []
        for i,raw in rows:
            r = json.loads(raw)
            require(pack(r)==raw and r['index']==i,'ledger_bytes')
            result.append(r)
        return validate(result)

    def handle(self,q):
        op = q['op']
        if op=='read':
            with self.conn() as c:
                return dict(chain=self.rows(c))
        require(op in ('enroll','append'),'unknown')
        create = op=='enroll'
        with self.conn(create) as c:
            c.execute('BEGIN IMMEDIATE')
            try:
                if create:
                    c.execute('CREATE TABLE log(i INTEGER PRIMARY KEY, record BLOB NOT NULL)')
                    old = None
                else:
                    chain = self.rows(c)
                    require(pack(tip(chain))==pack(q['expected']),'stale_witness')
                    old = chain[-1]
                row = q['record']
                verify(old,row)
                c.execute('INSERT INTO log VALUES(?,?)',(row['index'],pack(row)))
                cut(q,'b_before_commit')
                c.execute('COMMIT')
                cut(q,'b_after_commit')
            except BaseException:
                if c.in_transaction:
                    c.execute('ROLLBACK')
                raise
        return dict(tip=tip([row]))
