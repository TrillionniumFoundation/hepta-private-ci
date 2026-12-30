"""One durable latest-head anchor, plus immutable-by-name, independently verified packets."""
from contextlib import contextmanager
import json
import os
import secrets
import sqlite3
import tempfile

from package import Refused, need, pack, sha

MAX_PACKET = 131072


def flush_dir(path):
    fd = os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@contextmanager
def db(home,create=False):
    path = home/'trusted'/'latest.db'
    if create:
        need(not home.exists(),'exists')
        home.mkdir(mode=0o700)
        (home/'objects').mkdir(mode=0o700)
        path.parent.mkdir(mode=0o700)
        flush_dir(home)
        flush_dir(home.parent)
    else:
        need(path.is_file(),'missing_anchor')
    mode = 'rwc' if create else 'rw'
    c = sqlite3.connect(path.as_uri()+'?mode='+mode,uri=True,timeout=20,isolation_level=None)
    try:
        need(c.execute('PRAGMA journal_mode=DELETE').fetchone()[0]=='delete','journal_mode')
        c.execute('PRAGMA synchronous=FULL')
        if create:
            c.execute('CREATE TABLE latest (id INTEGER PRIMARY KEY CHECK(id=1), anchor BLOB NOT NULL)')
            flush_dir(path.parent)
        yield c
    finally:
        c.close()


def current(c):
    row = c.execute('SELECT anchor FROM latest WHERE id=1').fetchone()
    need(row is not None,'missing_anchor')
    return json.loads(row[0])


def token(head):
    return {k:head[k] for k in ('line','seq','tick','object')}


def fetch(home,plan,ticket=None):
    with db(home) as c:
        head = current(c)
    for name in ('input','version','plan','total'):
        need(head[name]==plan.binding[name],'wrong_'+name)
    if ticket is not None:
        need(pack(token(head))==pack(ticket),'stale_ticket')
    p = home/'objects'/(head['object']+'.json')
    try:
        with p.open('rb') as f:
            raw = f.read(MAX_PACKET+1)
    except FileNotFoundError:
        raise Refused('missing_packet') from None
    need(len(raw)<=MAX_PACKET and sha(raw)==head['object'],'packet_digest')
    data = json.loads(raw)
    need(pack(data)==raw,'encoding')
    need(type(data) is dict and set(data)=={'meta','registers','reverse','prefix'},'packet_fields')
    need(pack(data['meta'])==pack({k:v for k,v in head.items() if k!='object'}),'packet_binding')
    need(data['prefix']==plan.prefix(head['tick']),'wrong_prefix')
    plan.validate(head['tick'],data['registers'],data['reverse'])
    return head,data


def persist(home,raw):
    folder = home/'objects'
    digest = sha(raw)
    need(len(raw)<=MAX_PACKET,'packet_size')
    with tempfile.NamedTemporaryFile(dir=folder,delete=False) as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,folder/(digest+'.json'))
    flush_dir(folder)
    return digest


def publish(home,plan,old,tick,state,reverse,hook=lambda point:None):
    plan.validate(tick,state,reverse)
    if old is None:
        need(tick==0,'initial')
        meta = dict(plan.binding,line=secrets.token_hex(16),seq=0,tick=0,previous=None)
    else:
        need(old['tick']<tick<=plan.total,'advance')
        meta = dict(plan.binding,line=old['line'],seq=old['seq']+1,tick=tick,previous=old['object'])
    raw = pack(dict(meta=meta,prefix=plan.prefix(tick),registers=state,reverse=reverse))
    hook('candidate_ready')
    with db(home,create=old is None) as c:
        c.execute('BEGIN IMMEDIATE')
        try:
            if old is not None:
                need(pack(current(c))==pack(old),'lost_race')
            head = dict(meta,object=persist(home,raw))
            hook('object_durable')
            if old is None:
                c.execute('INSERT INTO latest VALUES(1,?)',(pack(head),))
            else:
                cur = c.execute('UPDATE latest SET anchor=? WHERE id=1 AND anchor=?',
                                (pack(head),pack(old)))
                need(cur.rowcount==1,'lost_race')
            hook('before_commit')
            c.execute('COMMIT')
        except BaseException:
            if c.in_transaction:
                c.execute('ROLLBACK')
            raise
    hook('after_commit')
    return head
