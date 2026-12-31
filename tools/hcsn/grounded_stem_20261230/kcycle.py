"""Consume digit proposals and clock observations only. No ground truth or remote device."""
from contextlib import closing
from functools import lru_cache
from pathlib import Path
from hashlib import sha256
import json,sqlite3,sys,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
import kcycle_cases as c
from meta_source import SourceSet,need

ARMS=['coded','static','single','repeat','no_clock']
def validate(r,tasks):
    need(type(r) is dict and set(r)=={'model','routes','clock','image','audio','other'},'input fields')
    need(r['model']==c.MODEL and c.digest(r['routes'])==c.digest(c.routes()),'K')
    need(c.digest(r['clock'])==c.digest(c.CLOCK),'clock')
    for key,size in [('image',2007),('audio',600),('other',8)]:
        v=r[key]
        need(type(v) is list and (len(v)==size or (key=='other' and not v)),'source count')
        need(all(type(row) is list and len(row)==2 and
                 all(type(x) is int and -1<=x<=9 for x in row) for row in v),'proposal')
    ids={row[0] for row in r['routes']}
    need(type(tasks) is list and len(tasks)==5980,'task count')
    for x in tasks:
        need(type(x) is list and len(x)==6 and all(type(n) is int for n in x),'record')
        i,v,a,b,d,t=x
        need(i in ids and -1<=v<2007 and -1<=b<600 and t in (0,2,3,63)
             and all(-9<=j<600 and j!=-1 for j in (a,d)) and (a<0)==(d<0),'index')

def fuse(vm):
    from hia_action import choose_receipt
    log=dict(calls=0,ticks=0,program=None)
    stream=sha256()
    @lru_cache(None)
    def gate(x,y,z):
        feats=[[int(n==d) for n in (x,y,z)] for d in range(10)]
        r=choose_receipt(feats,[1,1,1],3,1)
        need(r['status']=='returned' and r['word_bits']==64 and
             r['values'][1:]==list(map(sum,feats)),'HIA')
        need(log['program'] in (None,r['program_sha256']),'graph')
        log['program']=r['program_sha256']
        log['ticks']+=r['steps']
        log['calls']+=1
        stream.update(bytes.fromhex(r['input_sha256']))
        return r['values'][0]
    return gate,log,stream

def book(path,targets):
    db=sqlite3.connect(path,isolation_level=None)
    db.executescript("""
      PRAGMA journal_mode=DELETE;
      PRAGMA synchronous=FULL;
      CREATE TABLE stock(i INTEGER PRIMARY KEY,c INTEGER,z INTEGER,m INTEGER,n INTEGER CHECK(n BETWEEN 100 AND 110));
      CREATE TABLE journal(id INTEGER PRIMARY KEY,city INTEGER,n INTEGER,restored INTEGER);
    """)
    db.executemany('INSERT INTO stock VALUES (?,?,?,?,100)',targets)
    return db

def rows(db):
    return db.execute('SELECT i,c,z,m,n FROM stock ORDER BY i').fetchall()

def observed(path,original):
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as reader:
        actual=rows(reader)
    need(len(actual)==26 and all(x[:4]==y[:4] for x,y in zip(original,actual)),'route')
    return [(x[0],x[-1]-y[-1]) for x,y in zip(actual,original) if x!=y]

def act(db,path,original,tx,route,digit,probes):
    i=route[0]
    delta=1+digit
    db.execute('BEGIN IMMEDIATE')
    db.execute('INSERT INTO journal VALUES(?,?,?,0)',(tx,i,delta))
    z=db.execute('UPDATE stock SET n=n+? WHERE i=? AND c=? AND z=? AND m=? AND n=100',
                 (delta,*route))
    need(z.rowcount==1,'precondition')
    db.commit()
    seen=observed(path,original)
    need(seen==[(i,delta)],'effect')
    db.execute('BEGIN IMMEDIATE')
    target,undo=db.execute('SELECT city,n FROM journal WHERE id=? AND restored=0',(tx,)).fetchone()
    need(db.execute('UPDATE stock SET n=n-? WHERE i=? AND n=?',(undo,target,100+undo)).rowcount==1,'undo')
    need(db.execute('UPDATE journal SET restored=1 WHERE id=? AND restored=0',(tx,)).rowcount==1,'receipt')
    db.commit()
    need(not observed(path,original),'restore')
    if not probes:
        try:
            db.execute('INSERT INTO journal VALUES(?,?,?,0)',(tx,i,delta))
        except sqlite3.IntegrityError:
            probes.append('repeat')
        need(probes==['repeat'],'duplicate')
        need(db.execute('UPDATE journal SET restored=1 WHERE id=? AND restored=0',(tx,)).rowcount==0,'repeat undo')
        probes.append('repeat_undo')
        other=next(x[0] for x in original if x[0]!=i)
        db.execute('BEGIN IMMEDIATE')
        db.execute('UPDATE stock SET n=n+? WHERE i=?',(delta,other))
        diff=[(v[0],v[-1]-100) for v in rows(db) if v[-1]!=100]
        need(diff==[(other,delta)] and diff!=seen,'wrong row')
        db.rollback()
        need(not observed(path,original),'abort')
        probes.append('equal_total_wrong_row')
    return list(seen[0])

def run(root,data,tasks):
    validate(data,tasks)
    source=SourceSet(root)
    vm=source.bind()
    gate,log,stream=fuse(vm)
    routes={x[0]:x for x in data['routes']}
    clock=dict(zip((0,2,3,63),data['clock']))
    results=[]
    def sound(a,h):
        return data['audio'][a][h] if a>=0 else data['other'][-a-2][h]
    with tempfile.TemporaryDirectory(prefix='kcycle-') as name:
        path=Path(name).resolve()/'fixture.sqlite'
        probes=[]
        tx=n=0
        with closing(book(path,data['routes'])) as db:
            original=rows(db)
            for addr,v,a,b,d,age in tasks:
                if a<0 and not data['other']:
                    results.append(None)
                    continue
                route=routes[addr]
                key=2*(sum(route)%5)+1
                def image(h):
                    return data['image'][v][h] if v>=0 else -1
                def invert(h):
                    z=data['audio'][b][h] if b>=0 else -1
                    return (key-z)%10 if z>=0 else -1
                x,y,z=image(0),sound(a,0),invert(0)
                choice=gate(x,y,z)
                baseline=image(1) if image(1)==sound(a,1)==invert(1) else -1
                proposals=(choice,baseline,gate(x,y,x),gate(x,y,sound(d,0)),choice)
                trial=[]
                for arm,p in zip(ARMS,proposals,strict=True):
                    tx+=1
                    if p<0 or (arm!='no_clock' and clock[age][1]!=1):
                        trial.append([p,0,0])
                        continue
                    need(p<=9,'quantity')
                    trial.append([p,*act(db,path,original,tx,route,p,probes)])
                    n+=1
                results.append(trial)
            need(rows(db)==original and db.execute('SELECT count(*),coalesce(sum(restored),0) FROM journal').fetchone()==(n,n),'ledger')
            need(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'check')
    need(not path.parent.exists(),'cleanup')
    log.update(inputs=stream.hexdigest(),loaded=len(source.check()))
    return dict(schema='kcycle.v1',readout=c.digest(data),tasks=c.digest(tasks),arms=ARMS,
                vm=log,sqlite=sqlite3.sqlite_version,rows=results,restored=n,probes=probes,removed=True)

if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),c.load(sys.argv[2]),c.load(sys.argv[3])),separators=(',',':')))
