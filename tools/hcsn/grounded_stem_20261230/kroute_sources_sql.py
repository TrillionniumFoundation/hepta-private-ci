"""Memory-only SQLite acceptance. No device interface, external account, or subprocess."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import kroute_sqlite as base

BOOK='98695cf894a9633dc02bb1cff64fba1454e60e85d30bc7fccc3233433c0b9bf3'
MAX=(1<<30)-1
STEP=2147483649
TOP=2305843008139952127
need=base.require

# generation, links and the externally checked partition are supplied by the parent K store.
INIT=f"""
BEGIN IMMEDIATE;
CREATE TABLE ks_guard(v INTEGER NOT NULL CHECK(v=1));
CREATE TABLE ks_fence(id INTEGER PRIMARY KEY CHECK(id=1),
  seq INTEGER NOT NULL CHECK(typeof(seq)='integer' AND seq BETWEEN 0 AND {MAX}),
  tick INTEGER NOT NULL CHECK(typeof(tick)='integer' AND tick BETWEEN 0 AND {MAX}));
INSERT INTO ks_fence VALUES(1,0,0);
CREATE TABLE ks_cell(k INTEGER NOT NULL CHECK(k IN (2,3)),
  p INTEGER NOT NULL CHECK(p IN (0,1)),
  code INTEGER NOT NULL CHECK(typeof(code)='integer' AND code BETWEEN 0 AND {TOP}),
  PRIMARY KEY(k,p)) WITHOUT ROWID;
INSERT INTO ks_cell VALUES(2,0,0),(2,1,0),(3,0,0),(3,1,0);
CREATE VIEW ks_live AS SELECT
 (SELECT count(*) FROM generation)=1 AND (SELECT n FROM generation)=1
 AND (SELECT count(*) FROM links WHERE id IN (2,3) AND owner=540)=2
 AND (SELECT count(*) FROM ks_cell)=4 AS active;
INSERT INTO ks_guard SELECT coalesce(active,0) FROM ks_live;
DELETE FROM ks_guard;
COMMIT;
""".strip()

def inputs(row):
    need(type(row) is list and len(row)==10 and
         all(type(n) is int and -(MAX+1)<=n<=MAX+1 for n in row),'fixture shape')
    return row

def transaction(row):
    # Every literal is a bounded integer. The issuer identity and epoch are separate inputs.
    f,n,o,s,g,k,p,r,t,d=inputs(row)
    guard=f"""INSERT INTO ks_guard SELECT coalesce(active AND
      {f} BETWEEN 0 AND {MAX-1} AND {n} BETWEEN 0 AND {MAX}
      AND EXISTS(SELECT 1 FROM ks_fence WHERE seq={f} AND tick<={n})
      AND {o} IN (2,3) AND {s} IN (0,1) AND {g}=1 AND {k}={o} AND {p}={s}
      AND {r} BETWEEN 1 AND {MAX} AND {t} BETWEEN 0 AND {n}
      AND {d} IN (-1,1),0) FROM ks_live"""
    where=f'k={k} AND p={p}'
    lo=f'(({r}-1)*{STEP}+1)'
    hi=f'({lo}+{STEP})'
    new=f'({lo}+1+2*({t})+({d}>0))'
    status=f"""SELECT CASE WHEN code<{lo} THEN 'advance'
      WHEN code>={hi} THEN 'late' WHEN code={lo} THEN 'blocked'
      WHEN code={new} THEN 'duplicate' ELSE 'conflict' END
      FROM ks_cell WHERE {where}"""
    update=f"""UPDATE ks_cell SET code=CASE WHEN code<{lo} THEN {new}
      WHEN code>={hi} OR code={new} THEN code ELSE {lo} END WHERE {where}"""
    return ['BEGIN IMMEDIATE',guard,'DELETE FROM ks_guard',status,update,
            f'UPDATE ks_fence SET tick={n},seq=seq+1','COMMIT']

def read(seq,now):
    # The application MUST withhold an answer unless one row is returned.
    need(type(seq) is type(now) is int and 0<=seq<=MAX and 0<=now<=MAX,'query')
    cells=[f'(SELECT {{col}} FROM ages WHERE k={o} AND p={s})' for o in (2,3) for s in (0,1)]
    codes=[x.format(col='code') for x in cells]
    q=[x.format(col='q') for x in cells]
    vote=[f'CASE WHEN {q[i]}>91 AND {q[i+1]}>91 THEN 1 '
          f'WHEN {q[i]}< -91 AND {q[i+1]}< -91 THEN -1 ELSE 0 END' for i in (0,2)]
    return f"""WITH tags AS
       (SELECT k,p,code,CASE WHEN code=0 THEN 0 ELSE (code-1)%{STEP} END AS tag FROM ks_cell),
    ages AS
       (SELECT k,p,code,CASE WHEN tag=0 THEN 0 ELSE
         (CASE WHEN tag%2=1 THEN -1 ELSE 1 END)*(94-min(63,{now}-(tag-1)/2)) END AS q
        FROM tags)
    SELECT seq,tick,{','.join(codes+q+vote)}
    FROM ks_fence,ks_live WHERE active AND seq={seq} AND tick<={now}
    AND NOT EXISTS(SELECT 1 FROM tags WHERE tag>0 AND (tag-1)/2>tick)"""

def fixtures():
    raw=(HERE/'kroute_sources.json').read_bytes()
    need(sha256(raw).hexdigest()==BOOK,'reference file')
    return json.loads(raw)

def scripts():
    # SQL and parameters only. No labels in this workload. The query needs an independent fence.
    return dict(init=INIT,transactions=[';\n'.join(transaction(x['input']))+';'
                         for x in fixtures()['events']])

def memory():
    db=sqlite3.connect(':memory:',isolation_level=None)
    db.execute('PRAGMA temp_store=MEMORY')
    return db

def apply(db,row):
    sql=transaction(row)
    try:
        db.execute(sql[0])
        try:
            db.execute(sql[1])
        except sqlite3.IntegrityError as e:
            need('CHECK' in str(e).upper(),'guard')
            db.rollback()
            return 'reject'
        db.execute(sql[2])
        result=db.execute(sql[3]).fetchall()
        need(len(result)==1,'target')
        need(db.execute(sql[4]).rowcount==1 and db.execute(sql[5]).rowcount==1,'write')
        db.execute(sql[6])
        return result[0][0]
    finally:
        if db.in_transaction:
            db.rollback()

def audit(db,f,t,expected):
    rows=db.execute(read(f,t)).fetchall()
    if expected is None:
        need(not rows,'unexpected response')
        return
    need(len(rows)==1 and all(type(x) is int for x in rows[0]),'typed response')
    got=list(rows[0])
    got[2:6]=map(str,got[2:6])
    need(got==expected,'readback')

def run():
    book=fixtures()
    raw=(HERE/'kroute_packet.json').read_bytes()
    need(sha256(raw).hexdigest()==book['source']['packet'],'packet')
    obj,old,patch,_=base.parse(raw)
    stages=[]
    events=book['events']
    f=t=0
    observed={}
    with closing(memory()) as db, closing(memory()) as obsolete:
        base.setup(db,obj,old)
        stages.append(base.confirm(db,0))
        db.execute('BEGIN IMMEDIATE')
        base.transition(db,0,patch)
        db.commit()
        stages.append(base.confirm(db,1))
        db.executescript(INIT)
        db.backup(obsolete)
        audit(db,0,0,[0,0,*(['0']*4),*([0]*6)])
        for i,event in enumerate(events):
            row=event['input']
            status=apply(db,row)
            need(status==event['status'],'classification '+str(i))
            observed[status]=observed.get(status,0)+1
            if status!='reject':
                f+=1
                t=row[1]
            # A second in-memory SQLite connection sees a backup of each completed state.
            with closing(memory()) as replica:
                db.backup(replica)
                base.confirm(replica,1)
                audit(replica,f,t,event['after'])
                audit(replica,f+1,t,None)
                audit(replica,f,t-1,None)
                if i==3:
                    q=replica.execute(read(f,13)).fetchall()
                    need(len(q)==1 and q[0][-2:]==(0,0),'silent expiry')
            if i==0:
                audit(obsolete,f,t,None)
                need(apply(obsolete,events[1]['input'])=='reject','old local copy')
                need(apply(obsolete,row)=='advance','retain paired rollback counterexample')
        need(observed==book['counts'] and f==22,'coverage')
        db.execute('BEGIN IMMEDIATE')
        base.transition(db,1,patch)
        db.commit()
        stages.append(base.confirm(db,2))
        audit(db,f,t,None)
        need(apply(db,[f,t,2,0,1,2,0,7,t,1])=='reject','revoked epoch')
        need(stages==book['source']['weights'] and base.confirm(db,2)==stages[0],'partition')
    return dict(schema='kroute.sources.sqlite.v1',sqlite=sqlite3.sqlite_version,book=BOOK,
        weights=stages,counts=observed,replicas=len(events),fence=f,clock=t,
        paired_rollback_reaccepted=True,revoked_refused=True)

if __name__=='__main__':
    need(sys.argv[1:] in ([],['--scripts']),'usage')
    print(json.dumps(scripts() if sys.argv[1:] else run(),sort_keys=True))
