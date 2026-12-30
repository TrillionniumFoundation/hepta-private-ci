"""Android-side Q24 by Q31 scores and draft persistence on an authorized test transport."""
import json,time,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import speech_desk as task
import edge_sql
from phase_core import check
import phone_guards as g

def commands(x,rows):
    check(x.shape==(120,121) and abs(x).max()<=2**24 and rows.shape==(4,10,121)
        and abs(rows).max()<=2**31,'range')
    # Coefficients, signed features and ordinal slots only. No labels, paths or raw audio.
    args=edge_sql.inserts('inputs',[(i,k,t) for i,u in enumerate(x) for k,t in enumerate(u)])
    w=edge_sql.inserts('weights',[(a,d,k,t) for a,y in enumerate(rows) for d,z in enumerate(y)
                                    for k,t in enumerate(z)])
    write="""PRAGMA synchronous=FULL;
BEGIN IMMEDIATE;
CREATE TABLE inputs(i INTEGER,k INTEGER,t INTEGER NOT NULL CHECK(abs(t)<=16777216),
   PRIMARY KEY(i,k)) WITHOUT ROWID;
CREATE TABLE weights(a INTEGER,d INTEGER,k INTEGER,v INTEGER NOT NULL CHECK(abs(v)<=2147483648),
   PRIMARY KEY(a,d,k)) WITHOUT ROWID;
CREATE TABLE ranking(a INTEGER,i INTEGER,d INTEGER,score INTEGER NOT NULL CHECK(typeof(score)='integer'),
   PRIMARY KEY(a,i,d)) WITHOUT ROWID;
CREATE TABLE drafts(a INTEGER,i INTEGER,d INTEGER,CHECK(d between 0 and 9),PRIMARY KEY(a,i)) WITHOUT ROWID;
"""+args+'\n'+w+"""
INSERT INTO ranking SELECT a,i,d,sum(v*t) FROM inputs JOIN weights USING(k)
  GROUP BY a,i,d HAVING count(*)=121;
INSERT INTO drafts SELECT DISTINCT a,i,(SELECT t.d FROM ranking t WHERE t.a=s.a AND t.i=s.i
 ORDER BY score DESC,d ASC LIMIT 1) FROM ranking s;
COMMIT;
BEGIN IMMEDIATE;
UPDATE drafts SET d=(d+1)%10;
ROLLBACK;
BEGIN IMMEDIATE;
INSERT OR IGNORE INTO drafts SELECT a,i,d FROM drafts;
COMMIT;
"""
    read="""SELECT a,i,d,score FROM ranking ORDER BY a,i,d;
SELECT a,i,d FROM drafts ORDER BY a,i;
SELECT count(*) FROM inputs;
SELECT count(*) FROM weights;
"""
    return write,read

def run(archive,library):
    waves,y=task.inputs(archive)
    guess=task.predict(waves,library)
    x=g.f.quantize(np.column_stack([task.ev.features(waves)/4,np.ones(len(waves))]))
    spec=json.loads(task.INPUT.read_bytes())
    rows=np.stack([g.merge(*g.endpoints(),spec[k]['steps']) for k in task.ARMS])
    sig=commands(x,rows)
    act=edge_sql.android_process()
    t=time.monotonic()
    dst=act(sig)
    sec=time.monotonic()-t
    check(len(dst)==5282 and dst[-2:]==[(14520,),(4840,)],'database')
    evidence={}
    for j,k in enumerate(task.ARMS):
        values=x@rows[j].T
        expected=[(j,i,d,int(v)) for i,row in enumerate(values) for d,v in enumerate(row)]
        check(dst[1200*j:1200*(j+1)]==expected,'all logits')
        check(dst[4800+j*120:4800+(j+1)*120]==[(j,i,int(v)) for i,v in enumerate(guess[k])],'actions')
        evidence[k]=dict(integer_scores=values.size,agreement=len(y),correct=int(np.sum(guess[k]==y)))
    return dict(arms=evidence,scope='Android SQLite, isolated scratch database, no UI',
        samples=len(y),inserted=480,integer_products=121*4800,integrity_check=True,
        executed_new_process=True,after_rollback=True,external_actions=0,passes=True,
        sql_and_data_bytes=sum(len(s) for s in sig),android_roundtrip_seconds=sec)
if __name__=='__main__':
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True,indent=2))
