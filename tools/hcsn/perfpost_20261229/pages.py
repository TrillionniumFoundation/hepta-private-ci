"""Isolated SQLite component, same SQL migrations with 1, 2 and 4 KiB pages."""
import json,os,sqlite3,sys,time
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from statistics import mean
from lookup import inputs,statements,check
from onebind import queries
from sqlcost import connection

PAGES=(4096,1024,2048)
OWNER='00000000-0000-4000-8000-000000000031'
BODY=b'component-readback'

def image(file,page,sql,names):
    with closing(sqlite3.connect(file,isolation_level=None,cached_statements=0)) as db:
        db.execute('PRAGMA page_size='+str(page))
        check(db.execute('PRAGMA journal_mode=WAL').fetchone()==('wal',),'WAL')
        for pragma in ('synchronous=FULL','foreign_keys=ON','recursive_triggers=ON'):db.execute('PRAGMA '+pragma)
        for stmt in sql:db.executescript('BEGIN;\n'+stmt+'\nCOMMIT;')
        check(db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()==(0,0,0),'checkpoint')
        check(db.execute('PRAGMA page_size').fetchone()==(page,),'page')
        check(db.execute('SELECT count(*) FROM cognitive_meta').fetchone()==(0,),'blank')
        rows=db.execute(*statements(names)[0]).fetchall()
    data=file.read_bytes()
    file.unlink()
    return data,rows
def install(path,data,expected,request,page,marker,observe):
    now=time.process_time_ns
    t0=now()
    with path.open('xb') as f:
        check(f.write(data)==len(data),'copy')
        f.flush()
        os.fsync(f.fileno())
    handle=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(handle)
    finally:os.close(handle)
    t1=now()
    with connection(path) as db:
        check(db.execute('PRAGMA page_size').fetchone()==(page,),'open')
        db.execute('INSERT INTO cognitive_meta VALUES(1,1,?)',(OWNER,))
        t2=now()
        check(db.execute('PRAGMA quick_check(1)').fetchall()==[('ok',)],'quick')
        check(db.execute('PRAGMA foreign_key_check').fetchall()==[],'fk')
        t3=now()
        check(db.execute(*request).fetchall()==expected,'objects')
        t4=now()
        if observe:
            db.execute('BEGIN IMMEDIATE')
            db.execute("INSERT INTO source_ledger VALUES(?,1,?,'agent_private',NULL,'component',?,?,1,1)",
                       (marker,OWNER,BODY,sha256(BODY).hexdigest()))
            db.execute('COMMIT')
            check(db.execute('SELECT source_id,content FROM source_ledger').fetchall()==[(marker,BODY)],'source')
        size=Path(str(path)+'-wal').stat().st_size
        t5=now()
    t6=now()
    with connection(path) as db:
        check(db.execute('SELECT owner_agent_id FROM cognitive_meta').fetchone()==(OWNER,),'owner')
        check(db.execute('SELECT source_id FROM source_ledger').fetchall()==([(marker,)] if observe else []),'isolation')
    path.unlink()
    return [t1-t0,t2-t1,t3-t2,t4-t3,t5-t4,t6-t5,t6-t0,size]
def experiment(root,pins):
    os.umask(0o077)
    names,sql,_=inputs(root,pins)
    fields='copy_ns open_ns check_ns lookup_ns record_ns close_ns total_ns wal_bytes'.split()
    rows=[]
    with TemporaryDirectory(dir='.') as work:
        folder=Path(work)
        seeds={n:image(folder/'seed',n,sql,names) for n in PAGES}
        reference=seeds[4096][1]
        check(all(v[1]==reference for v in seeds.values()),'definitions')
        for policy,stmt in zip(['reference','single_json_bind'],queries(names),strict=True):
            batches=[]
            for b in range(3):
                results={str(n):[0]*len(fields) for n in PAGES}
                for j in range(64):
                    for i in range(3):
                        page=PAGES[(j+b+i)%3]
                        v=install(folder/'local.sqlite',seeds[page][0],reference,stmt,page,f'x{j}',j%4!=0)
                        results[str(page)]=[x+y for x,y in zip(results[str(page)],v,strict=True)]
                batches.append({k:dict(zip(fields,v,strict=True)) for k,v in results.items()})
            reduced={str(n):{f:mean(x[str(n)][f] for x in batches) for f in fields} for n in PAGES}
            rows.append(dict(policy=policy,mean=reduced,batches=batches))
        lengths={str(n):len(seeds[n][0]) for n in PAGES}
    return dict(sqlite3=sqlite3.sqlite_version,component_only=True,qualification=False,
                pages=list(PAGES),lengths=lengths,claims=[],rows=rows)
if __name__=='__main__':
    if not __debug__:raise ValueError('assertions required')
    print(json.dumps(experiment(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
