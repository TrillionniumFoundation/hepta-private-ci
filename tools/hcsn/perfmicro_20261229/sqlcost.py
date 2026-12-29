"""SQL-only component. No service, Agentd, production credentials or user database."""
from contextlib import closing
from hashlib import sha1,sha256
from pathlib import Path
import json,os,re,sqlite3,statistics,sys,tempfile,time

MEM='e5cdd3c8437f361845ffcd72bc55df467fc5bd81'
EVI='464324a8ee402225d44bbab7d360d2037d9a038f'
def read(src,name,pin):
    b=(src/name).read_bytes()
    assert sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==pin
    return b.decode()

def queries(names):
    old='WITH r(name,ord) AS (VALUES '+','.join('(?,?)' for _ in names)+')'
    fields='SELECT s.rowid,s.type,s.sql FROM r LEFT JOIN sqlite_schema s ON s.rowid='
    base=old+' '+fields+'(SELECT rowid FROM sqlite_schema WHERE name=r.name LIMIT 1) ORDER BY r.ord'
    compact='SELECT rowid,type,sql,name FROM sqlite_schema WHERE name IN ('+','.join('?' for _ in names)+')'
    merged=old+''', filtered AS (
      SELECT name,min(rowid) AS hit,count(*) AS hits
      FROM sqlite_schema WHERE name IN (SELECT name FROM r)
      GROUP BY name)
      SELECT s.rowid,s.type,s.sql FROM r LEFT JOIN filtered f ON f.name=r.name
      LEFT JOIN sqlite_schema s ON s.rowid=CASE WHEN f.hits=1 THEN f.hit
      WHEN f.hits IS NULL THEN NULL ELSE (SELECT rowid FROM sqlite_schema WHERE name=r.name LIMIT 1) END
      ORDER BY r.ord'''
    binds=tuple(y for j,t in enumerate(names) for y in (t,j))
    return base,compact,merged,binds

def choices(con,names):
    base,compact,merged,binds=queries(names)
    def normal():
        return con.execute(base,binds).fetchall()
    def lookup():
        # Fallback is restricted to this standalone control. Does not claim
        # SQLite snapshot isolation between these two diagnostic queries.
        rows=con.execute(compact,names).fetchall()
        if len(rows)!=len(names):return normal()
        indexed={k:(rowid,t,sql) for rowid,t,sql,k in rows}
        if len(indexed)!=len(names):return normal()
        return [indexed[k] for k in names]
    return [normal,lookup,lambda:con.execute(merged,binds).fetchall()]

def connection(file):
    db=sqlite3.connect(file,isolation_level=None,cached_statements=0)
    assert db.execute('PRAGMA journal_mode=WAL').fetchone()==('wal',)
    for item in ['synchronous=FULL','foreign_keys=ON','recursive_triggers=ON']:
        db.execute('PRAGMA '+item)
    return closing(db)

def measure(sql,src,size,count):
    def test(tmp):
        root=Path(tmp)
        vault=root/'seed'
        with connection(vault) as db:
            for q in sql:db.executescript('BEGIN;\n'+q+'\nCOMMIT;')
            names=[v[0] for v in db.execute("SELECT name FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%'")]
            if size=='memory':
                data=src.split('const REQUIRED_SCHEMA_OBJECTS')[1].split('];')[0]
                required=re.findall(r'"([a-z0-9_]+)",\s*"(?:table|trigger|index)"',data)
                assert len(required)==131 and set(required)<=set(names)
            else:
                # Evidence has a second recovery module. Exercise all named
                # noninternal objects, not a claim to reproduce that module.
                required=names
            assert len(set(required))==len(required)
            assert db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()==(0,0,0)
        b=vault.read_bytes()
        elapsed=[]
        examples=0
        with connection(vault) as db:
            for case in ('exact','missing','ambiguous'):
                if case=='ambiguous':
                    table=next(a for (a,) in db.execute("SELECT name FROM sqlite_schema WHERE type='table'") if a in required)
                    assert re.fullmatch('[a-z0-9_]+',table)
                    db.execute('CREATE TRIGGER '+table+' AFTER INSERT ON '+table+' BEGIN SELECT 1; END')
                seq=required+(['absent'] if case=='missing' else [])
                for rev in (0,1):
                    db.execute('PRAGMA reverse_unordered_selects='+str(rev))
                    r,t,u=choices(db,seq)
                    assert r()==t()==u()
                    examples+=1
        for j in range(count):
            target=root/(str(j)+'.sqlite')
            target.write_bytes(b)
            now=time.process_time_ns
            t0=now()
            with connection(target) as db:
                t1=now()
                assert db.execute('PRAGMA quick_check(1)').fetchall()==[('ok',)]
                t2=now()
                assert db.execute('PRAGMA foreign_key_check').fetchall()==[]
                t3=now()
                costs=[0]*3
                methods=choices(db,required)
                for k in ([0,1,2] if j%2==0 else [2,1,0]):
                    start=now()
                    rows=methods[k]()
                    costs[k]=now()-start
                    assert len(rows)==len(required) and all(a for a,_,_ in rows)
            elapsed.append([t1-t0,t2-t1,t3-t2,*costs])
            target.unlink()
        columns=['open_pragmas','quick','foreign_key','original','by_name','one_snapshot']
        return dict(sqlite_bytes=len(b),examples=examples,names=len(required),objects=len(names),
                    runs=count,median_cpu_us={k:round(statistics.median(v)/1000,3)
                     for k,v in zip(columns,zip(*elapsed))})
    with tempfile.TemporaryDirectory() as tmp:return test(tmp)

def main(root,pins,count):
    if not __debug__:raise ValueError('assertions required')
    files=json.loads(pins.read_bytes())['sha256']
    result={}
    for kind,oid,k in [('memory',MEM,16),('evidence',EVI,14)]:
        key=f'codex-rs/hepta-{kind}/'
        src=read(root,key+'src/'+('cognitive_store.rs' if kind=='memory' else 'schema_validation.rs'),oid)
        sql=[]
        for name in sorted(f for f in files if f.startswith(key+'migrations/') and f.endswith('.sql')):
            raw=(root/name).read_bytes()
            assert sha256(raw).hexdigest()==files[name]
            sql.append(raw.decode())
        assert len(sql)==k
        result[kind]=measure(sql,src,kind,count)
    return dict(probe='sqlite3-only',version=sqlite3.sqlite_version,formal=False,components=result)

if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3])),indent=2,sort_keys=True))
