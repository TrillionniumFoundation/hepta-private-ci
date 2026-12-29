"""Single-statement schema lookup with exact duplicate-name fallback, for diagnostics only."""
from contextlib import closing
from hashlib import sha1,sha256
from pathlib import Path
from statistics import mean,median
from tempfile import TemporaryDirectory
import json,re,sqlite3,sys,time
from sqlcost import MEM,read,connection

PIN='c6a1234cc65b763bc0d9464480104bb8647de679ee5b9725f7fa9f5244902399'
SOURCE='codex-rs/hepta-memory/src/cognitive_store.rs'
PRE='''WITH required_names(name, ordinal) AS (VALUES '''
OLD=''' ) SELECT s.rowid AS schema_rowid, s.type, s.sql
         FROM required_names r
         LEFT JOIN sqlite_schema s ON s.rowid = (
             SELECT rowid FROM sqlite_schema WHERE name = r.name LIMIT 1
         )
         ORDER BY r.ordinal'''[1:]
NEW=''') , matches AS (
             SELECT name, min(rowid) AS hit, count(*) AS hits
             FROM sqlite_schema
             WHERE name IN (SELECT name FROM required_names)
             GROUP BY name
         )
         SELECT s.rowid AS schema_rowid, s.type, s.sql
         FROM required_names r
         LEFT JOIN matches m ON m.name = r.name
         LEFT JOIN sqlite_schema s ON s.rowid = CASE WHEN m.hits > 1 THEN (
             SELECT rowid FROM sqlite_schema WHERE name = r.name LIMIT 1
         ) ELSE m.hit END
         ORDER BY r.ordinal'''.replace(') ,', '),')
ANCHOR='.push_bind(ordinal)'
ALT='.push(ordinal)'
def check(ok,msg):
    if not ok:raise ValueError(msg)
def patch(src):
    begin=src.index("async fn read_required_schema_objects<'c>")
    end=src.index("async fn verify_migration_ledger(",begin)
    frag=src[begin:end]
    check(frag.count(OLD)==frag.count(ANCHOR)==frag.count(PRE)==1,'lookup drift')
    return src[:begin]+frag.replace(OLD,NEW).replace(ANCHOR,ALT)+src[end:]
def statements(names):
    args=tuple(y for j,n in enumerate(names) for y in (n,j))
    a=PRE+', '.join('(?, ?)' for _ in names)+OLD
    b=PRE+', '.join(f'(?, {i})' for i,_ in enumerate(names))+NEW
    return (a,args),(b,names)
def inputs(root,pins):
    check(sha256(pins.read_bytes()).hexdigest()==PIN,'pins')
    src=read(root,SOURCE,MEM)
    data=src.split('const REQUIRED_SCHEMA_OBJECTS')[1].split('];')[0]
    names=re.findall(r'"([a-z0-9_]+)",\s*"(?:table|trigger|index)"',data)
    check(len(names)==len(set(names))==131,'names')
    statements=[]
    hashes=json.loads(pins.read_bytes())['sha256']
    for name in sorted(k for k in hashes if k.startswith('codex-rs/hepta-memory/migrations/') and k.endswith('.sql')):
        raw=(root/name).read_bytes()
        check(sha256(raw).hexdigest()==hashes[name],'migration')
        statements.append(raw.decode())
    check(len(statements)==16,'migration count')
    return names,statements,src
def seed(vault,names,sql,builder=statements):
    with connection(vault) as db:
        for stmt in sql:db.executescript('BEGIN;\n'+stmt+'\nCOMMIT;')
        check(db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()==(0,0,0),'checkpoint')
        a,b=builder(names)
        expected=db.execute(*a).fetchall()
        check(len(expected)==len(names) and all(v[0] for v in expected) and db.execute(*b).fetchall()==expected,'baseline')
    return expected,vault.read_bytes()
def controls(vault,names,builder=statements):
    attempts=0
    ambiguous=[]
    with connection(vault) as db:
        table=next(t for t, in db.execute("SELECT name FROM sqlite_schema WHERE type='table' ORDER BY rowid") if t in names)
        check(re.fullmatch('[a-z0-9_]+',table),'table')
        for case in ('intact','extra','duplicate'):
            if case=='extra':db.execute('CREATE TABLE unrelated_check (val INTEGER)')
            if case=='duplicate':db.execute('CREATE TRIGGER '+table+' AFTER INSERT ON '+table+' BEGIN SELECT 1; END')
            for rev in (0,1):
                db.execute(f'PRAGMA reverse_unordered_selects={rev}')
                for auto in (1,0):
                    db.execute(f'PRAGMA automatic_index={auto}')
                    for request in [names,names[::-1],names+['absent'],[table]*4,['absent',table],['absent'],
                                    names[::3],['NO_SUCH_NAME'],['x*','?','%','never\x00literal']]:
                        a,b=builder(request)
                        x=db.execute(*a).fetchall()
                        y=db.execute(*b).fetchall()
                        check(x==y and len(y)==len(request),'order/class/definition')
                        if case=='duplicate' and request==names:ambiguous.append(x[names.index(table)][1])
                        attempts+=1
    check(set(ambiguous)=={'table','trigger'},'duplicate branch untested')
    return dict(comparisons=attempts,duplicate_first_classes=ambiguous)
def experiment(vault,names,expected,data,builder=statements):
    # A single SQLite statement for each independent open. Time only the query,
    # after rechecking each newly copied store, with statement caching disabled.
    pairs=[]
    versions=builder(names)
    paths=[vault.parent/'a.sqlite',vault.parent/'b.sqlite']
    runs=[]
    for j in range(4):
        totals=[0,0]
        samples=[[],[]]
        for i in range(64):
            for arm in (0,1) if (i+j)%2==0 else (1,0):
                p=paths[arm]
                p.write_bytes(data)
                with connection(p) as db:
                    check(db.execute('PRAGMA quick_check(1)').fetchall()==[('ok',)] and
                          db.execute('PRAGMA foreign_key_check').fetchall()==[],'integrity')
                    start=time.process_time_ns()
                    rows=db.execute(*versions[arm]).fetchall()
                    ns=time.process_time_ns()-start
                    check(rows==expected,'timed rows')
                    totals[arm]+=ns
                    samples[arm].append(ns)
                p.unlink()
        runs.append(dict(reference_ns=totals[0],candidate_ns=totals[1],delta_ns=totals[1]-totals[0],
                   reference_median_ns=median(samples[0]),candidate_median_ns=median(samples[1])))
    return dict(pairs=runs,per_arm_per_pair=64,
                mean_delta_ns=mean(o['delta_ns'] for o in runs),opens=4*2*64)
def run(root,pins):
    names,sql,src=inputs(root,pins)
    candidate=patch(src).encode()
    with TemporaryDirectory() as d:
        target=Path(d)/'blank.sqlite'
        expected,b=seed(target,names,sql)
        tests=controls(target,names)
        perf=experiment(target,names,expected,b)
    oid=sha1(b'blob '+str(len(candidate)).encode()+b'\x00'+candidate).hexdigest()
    return dict(component='sqlite3',version=sqlite3.sqlite_version,qualification=False,agentd=False,
                source_blob=MEM,proposed_source_blob=oid,
                candidate_source_sha256=sha256(candidate).hexdigest(),
                migrations=len(sql),required_names=len(names),controls=tests,timings=perf)
if __name__=='__main__':
    if not __debug__:raise ValueError('assertions required')
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
