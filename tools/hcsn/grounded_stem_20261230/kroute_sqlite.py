"""Local finite K-slice replay. No host, HIA, application or device-control interface."""
import base64
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile

OLD = '17d0dfc93575748e6677bbe5baa76301843a4f011e08114defe7c8697a220301'
NEW = '87a32361ead15c42e561464c8e41180c0dac76a4b6b5bc2e0dd0731803583c2f'
QUERIES = 'cb2eebd6bde1860d347fc9f33f93816fd19e98b0d48ddc3b2b96b585baf89c36'
LEXICON = 'c792ff15eeb8e886776119aac3777ee229fbe94f3aa3a85580975f0ab4d38293'
KEYS = ('v','old','patch','queries','lex')
H = 1017
COLS = ['d'+str(i) for i in range(27)]
LIST = ','.join(COLS)
CHANGE = 'UPDATE w SET '+','.join(k+'=?' for k in COLS)+' WHERE id=?'


class Invalid(ValueError):
    pass


def require(ok, why):
    if not ok:
        raise Invalid(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def compact(x):
    return json.dumps(x,separators=(',',':'),allow_nan=False).encode('ascii')


def unique(pairs):
    require(len(dict(pairs)) == len(pairs),'duplicate')
    return dict(pairs)


def binary(s,size):
    require(type(s) is str and len(s) == size*4//3,'encoded size')
    raw = base64.b64decode(s,validate=True)
    require(len(raw) == size and base64.b64encode(raw).decode('ascii') == s,'encoding')
    return raw


def digits(b):
    require(type(b) is bytes and len(b) == 12,'word')
    n = int.from_bytes(b,'little')
    a = []
    for _ in range(27):
        n,r = divmod(n,11)
        a.append(r)
    require(n == 0,'word overflow')
    return a


def parse(raw):
    require(0 < len(raw) <= 32768,'packet size')
    if raw.endswith(b'\n'):
        raw = raw[:-1]
    obj = json.loads(raw.decode('ascii'),object_pairs_hook=unique)
    require(type(obj) is dict and set(obj) == set(KEYS) and compact(obj) == raw,'packet')
    require(type(obj['v']) is int and obj['v'] == 1,'version')
    require(sha(compact(obj['queries'])) == QUERIES and sha(compact(obj['lex'])) == LEXICON,'address book')
    old = binary(obj['old'],H*12)
    patch = list(struct.iter_unpack('<H12s',binary(obj['patch'],42)))
    require([p for p,_ in patch] == [2,3,4],'patch order')
    return obj,old,patch,sha(compact([obj[k] for k in KEYS]))


def connect(path):
    db = sqlite3.connect(path,isolation_level=None,timeout=1)
    db.execute('PRAGMA temp_store=MEMORY')
    db.execute('PRAGMA synchronous=FULL')
    require(db.execute('PRAGMA journal_mode=DELETE').fetchone() == ('delete',),'journal mode')
    return db


def value(k):
    return f'(d{k}+11*d{k+1}+121*d{k+2})'


def setup(db,obj,old):
    # Only these fixed expressions construct SQL. All packet data are bound parameters.
    schema = ['id INTEGER PRIMARY KEY CHECK(id BETWEEN 1 AND 1017)']
    schema += [f"{d} INTEGER NOT NULL CHECK(typeof({d})='integer' AND {d} BETWEEN 0 AND 10)" for d in COLS]
    schema.append('CHECK('+value(0)+'=id)')
    for j in range(3,24,3):
        q = value(j)
        schema.append(f'CHECK({q}<=1017 OR {q}=1023)')
    for k in range(3):
        terms = [str((1,i%11,i//11)[k])+'*d'+str(i-1) for i in range(1,25)]
        schema.append('CHECK(('+ '+'.join(terms) +f')%11=d{24+k})')
    db.execute('BEGIN IMMEDIATE')
    db.execute('CREATE TABLE w('+','.join(schema)+')')
    db.execute('CREATE TABLE q(pos INTEGER PRIMARY KEY,id INTEGER UNIQUE,city TEXT UNIQUE)')
    db.execute('CREATE TABLE lex(id INTEGER PRIMARY KEY,kind TEXT,code TEXT)')
    db.execute('CREATE TABLE generation(n INTEGER CHECK(n BETWEEN 0 AND 2))')
    db.execute('INSERT INTO generation VALUES (0)')
    db.execute('CREATE TABLE undo(id INTEGER PRIMARY KEY,prior BLOB NOT NULL,applied BLOB NOT NULL)')
    db.executemany('INSERT INTO q VALUES (?,?,?)',((i,*v) for i,v in enumerate(obj['queries'])))
    db.executemany('INSERT INTO lex VALUES (?,?,?)',obj['lex'])
    db.executemany('INSERT INTO w VALUES ('+','.join(['?']*28)+')',
                   ((i+1,*digits(old[i*12:i*12+12])) for i in range(H)))
    db.execute('CREATE VIEW links AS SELECT id,'+value(6)+' AS owner,'+
               value(9)+' AS zone,'+value(12)+' AS currency FROM w')
    db.execute("""CREATE VIEW hits AS
        SELECT q.pos,q.city,c.owner,co.code AS nation,re.code AS region,mo.code AS money
        FROM q JOIN links AS c ON c.id=q.id
        LEFT JOIN links AS r ON c.owner=r.id
        LEFT JOIN lex AS co ON co.id=c.owner AND co.kind='country'
        LEFT JOIN lex AS re ON re.id=r.zone AND re.kind='region'
        LEFT JOIN lex AS mo ON mo.id=r.currency AND mo.kind='money'""")
    confirm(db,0)
    db.commit()


def row(db,index):
    v = db.execute('SELECT '+LIST+' FROM w WHERE id=?',(index,)).fetchone()
    require(v is not None,'missing address')
    return sum(n*11**j for j,n in enumerate(v)).to_bytes(12,'little')


def confirm(db,phase):
    require(db.execute('SELECT n FROM generation').fetchall() == [(phase,)],'generation')
    require(db.execute('SELECT count(*) FROM undo').fetchone()[0] == (3 if phase == 1 else 0),'journal')
    h = hashlib.sha256()
    n = 0
    for i,*vals in db.execute('SELECT id,'+LIST+' FROM w ORDER BY id'):
        n += 1
        require(i == n,'address')
        h.update(struct.pack('<27f',*vals))
    require(n == H and h.hexdigest() == (NEW if phase == 1 else OLD),'weight')
    return h.hexdigest()


def snapshot(db,phase):
    require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)],'integrity')
    weight = confirm(db,phase)
    rows = db.execute('SELECT pos,city,owner,nation,region,money FROM hits ORDER BY pos').fetchall()
    require([r[0] for r in rows] == list(range(26)),'query coverage')
    active,missing = [],[]
    for pos,name,owner,country,zone,currency in rows:
        if owner == 0:
            require(country is zone is currency is None,'null relation')
            missing.append(pos)
        else:
            require(country and zone and currency,'target type')
            active.append((name,country,zone,currency))
    # The device-side SQL, not a supplied plan or a fixed tally, produces stock quantities.
    bins = db.execute("""SELECT region,count(*),100,100+10*count(*) FROM hits
        WHERE owner<>0 GROUP BY region ORDER BY region""").fetchall()
    require(len(bins) == 6 and sum(r[1] for r in bins) == len(active),'bins')
    body = ''.join(','.join(r)+'\n' for r in active).encode('ascii')
    plan = [[k,x,y] for k,n,x,y in bins]
    return weight,dict(rows=len(active),missing=missing,counts=[r[1] for r in bins],
                       af=dict((k,n) for k,n,x,y in bins)['AF'],body=sha(body),plan=sha(compact(plan)))


def transition(db,phase,patch):
    confirm(db,phase)
    if phase == 0:
        edits = [(i,row(db,i),b) for i,b in patch]
        db.executemany('INSERT INTO undo VALUES (?,?,?)',edits)
    else:
        require(phase == 1,'terminal')
        edits = db.execute('SELECT id,applied,prior FROM undo ORDER BY id').fetchall()
        require([(i,b) for i,b,_ in edits] == patch,'patch identity')
    for i,before,after in edits:
        require(row(db,i) == before,'compare')
        require(db.execute(CHANGE,(*digits(after),i)).rowcount == 1,'lost row')
    if phase == 1:
        db.execute('DELETE FROM undo')
    require(db.execute('UPDATE generation SET n=n+1 WHERE n=?',(phase,)).rowcount == 1,'advance')
    confirm(db,phase+1)


def refuse(db,fn,reason):
    db.execute('SAVEPOINT probe')
    try:
        fn()
    except Invalid as exc:
        require(str(exc) == reason,'unexpected refusal')
    except sqlite3.IntegrityError as exc:
        require(reason == 'constraint' and 'CHECK' in str(exc).upper(),'unexpected SQL error')
    else:
        raise Invalid('missing refusal')
    finally:
        db.execute('ROLLBACK TO probe')
        db.execute('RELEASE probe')


def replay(folder,obj,old,patch,key):
    path = folder/'model.sqlite'
    with closing(connect(path)) as db:
        setup(db,obj,old)
    report = dict(v=1,packet=key,weights=[],history=[],checks=dict(),reopens=0)
    tests = report['checks']
    for phase in range(3):
        with closing(connect(path)) as db:
            report['reopens'] += 1
            db.execute('BEGIN IMMEDIATE')
            w,receipt = snapshot(db,phase)
            report['weights'].append(w)
            report['history'].append(receipt)
            if phase == 0:
                tests['single'] = 0
                for i,_ in patch:
                    for d in COLS:
                        refuse(db,lambda:db.execute(f'UPDATE w SET {d}=({d}+1)%11 WHERE id=?',(i,)),'constraint')
                        tests['single'] += 1
                refuse(db,lambda:db.execute(CHANGE,(*digits(row(db,2)),3)),'constraint')
                tests['wrong_address'] = 1
            if phase == 1:
                refuse(db,lambda:transition(db,0,patch),'generation')
                tests['stale'] = 1
                def drift():
                    was = db.execute('SELECT prior FROM undo WHERE id=2').fetchone()[0]
                    db.execute(CHANGE,(*digits(was),2))
                    confirm(db,1)
                refuse(db,drift,'weight')
                tests['coherent_row'] = 1
                def broken():
                    db.execute('UPDATE undo SET prior=applied WHERE id=2')
                    transition(db,1,patch)
                refuse(db,broken,'weight')
                tests['damaged_undo'] = 1
                report['plan'] = receipt['plan']
            if phase == 2:
                refuse(db,lambda:transition(db,1,patch),'generation')
                tests['repeat_undo'] = 1
            require(snapshot(db,phase) == (w,receipt),'probe rollback')
            if phase != 2:
                transition(db,phase,patch)
            db.commit()
    require(report['history'][0] == report['history'][2],'logical rollback')
    return report


def main():
    packet = parse(sys.stdin.buffer.read(32769))
    with tempfile.TemporaryDirectory(prefix='kroute-') as work:
        folder = Path(work)
        require((folder.stat().st_mode & 0o777) == 0o700,'permissions')
        result = replay(folder,*packet)
    require(not folder.exists(),'cleanup')
    print(json.dumps(dict(result,removed=True),sort_keys=True,separators=(',',':')))


if __name__ == '__main__':
    main()
