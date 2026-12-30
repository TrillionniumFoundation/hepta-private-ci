"""Idempotent order-preserving outbox for the symbolic draft frame.

Only the fixed offline test runs Android SQLite. No service endpoint.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import tempfile
from contextlib import closing
import card_field as codec
import edge_sql
check=codec.check
ROOT=Path(__file__).resolve().parent
EXPECTED="c5fdaf8df4a25ae92243bb69071351e58121daf70c4cbb09c34a1e4275a8f180"


def validate(rows):
    check(type(rows) is list and 0<len(rows)<=256 and not len(rows)%2,"whole pairs")
    for k,row in enumerate(rows):
        check(type(row) is list,"frame type")
        item=codec.unframe(k%2,row)
        check(codec.frame(k%2,item)==row,"canonical")
    return rows


def stream_hash(rows):
    import struct
    return sha256(b''.join(struct.pack('<28q',*row) for row in rows)).hexdigest()


def capture(target):
    import card_run
    packet=card_run.card_store.packet
    snapshots=[]
    def observe(rows):
        snapshots.append(validate([r[:] for r in rows]))
        return packet(rows)
    try:
        card_run.card_store.packet=observe
        result=card_run.fixture("local",False)
    finally:
        card_run.card_store.packet=packet
    check(len(snapshots)==1 and stream_hash(snapshots[0])==EXPECTED==result["latent_symbols"],
          "fixture output changed")
    with target.open("x") as stream:
        json.dump(snapshots[0],stream,separators=(",",":"))
        stream.write("\n")


SCHEMA="""
CREATE TABLE IF NOT EXISTS frames (
 batch INTEGER NOT NULL, idx INTEGER NOT NULL, words BLOB NOT NULL CHECK(length(words)=28),
 PRIMARY KEY(batch,idx)
);
CREATE TABLE IF NOT EXISTS log (
 id INTEGER PRIMARY KEY, batch INTEGER NOT NULL, status INTEGER NOT NULL, count_after INTEGER NOT NULL
);
"""
READ="SELECT batch,idx,hex(words) FROM frames ORDER BY batch,idx"


def ingest(batch,rows,abort=False):
    check(type(batch) is int and 0<batch<2**62 and type(abort) is bool,"batch")
    validate(rows)
    # Each word is a full byte here to simplify independent storage checks.
    values=",".join("(%d,X'%s')"%(i,bytes(r).hex()) for i,r in enumerate(rows))
    return SCHEMA+f"""
BEGIN IMMEDIATE;
CREATE TEMP TABLE candidate(idx INTEGER PRIMARY KEY,words BLOB);
INSERT INTO candidate VALUES {values};
CREATE TEMP TABLE disposition AS
SELECT CASE
 WHEN NOT EXISTS(SELECT 1 FROM frames WHERE batch={batch}) THEN 1
 WHEN EXISTS(SELECT idx,words FROM candidate EXCEPT SELECT idx,words FROM frames WHERE batch={batch}) THEN -1
 WHEN EXISTS(SELECT idx,words FROM frames WHERE batch={batch} EXCEPT SELECT idx,words FROM candidate) THEN -1
 ELSE 0 END AS status;
INSERT INTO frames SELECT {batch},idx,words FROM candidate WHERE (SELECT status FROM disposition)=1;
INSERT INTO log(batch,status,count_after) SELECT {batch},status,(SELECT count(*) FROM frames) FROM disposition;
DROP TABLE candidate;
DROP TABLE disposition;
"""+("ROLLBACK;\n" if abort else "COMMIT;\n")


def inspect_program(rows):
    validate(rows)
    n=len(rows)
    # The destination independently returns all 28 scalar values, as integers.
    chars=",".join("instr('0123456789ABCDEF',substr(hex(words),%d,1))-1"%i for i in range(1,57))
    return ("SELECT 0,id,batch,status,count_after FROM log ORDER BY id;\n"
            "SELECT 1,batch,idx,"+chars+" FROM frames ORDER BY batch,idx;")


def trial(rows,runner,abort):
    altered=rows[2:4]+rows[:2]+rows[4:]
    check(altered!=rows,"pair swap")
    initial=ingest(1,rows,abort)
    subsequent=[ingest(1,rows),ingest(1,rows),ingest(1,altered),ingest(1,rows[:-2]),
                ingest(1,rows+rows[:2]),ingest(2,rows[:2])]
    reply=runner(initial,subsequent,inspect_program(rows))
    ops=[] if abort else [(1,1,len(rows))]
    ops.extend([(1,int(abort),len(rows)),(1,0,len(rows)),(1,-1,len(rows)),(1,-1,len(rows)),
                (1,-1,len(rows)),(2,1,len(rows)+2)])
    n=len(ops)
    check([tuple(r) for r in reply[:n]]==[(0,i+1)+q for i,q in enumerate(ops)],"acknowledgements")
    got=[]
    for v in reply[n:]:
        check(len(v)==59 and v[0]==1 and all(0<=x<16 for x in v[3:]),"shape")
        got.append((v[1],v[2],[16*x+y for x,y in zip(v[3::2],v[4::2])]))
    check(got==[(k,i,row) for k,seq in [(1,rows),(2,rows[:2])] for i,row in enumerate(seq)],"raw readback")
    return dict(first_aborted=abort,events=n,first_retry_status=ops[int(not abort)][1],
                conflicts=3,committed=len(got),ordered_words=len(got)*28,complete_reopen=True)


def local(initial,subsequent,query):
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/"drafts.sqlite"
        for statement in [initial]+subsequent:
            with closing(sqlite3.connect(path)) as c:
                c.executescript(statement)
        with closing(sqlite3.connect(path)) as c:
            check(c.execute("PRAGMA quick_check").fetchall()==[("ok",)],"sqlite integrity")
            return [x for q in query.splitlines() for x in c.execute(q)]


def run(backend,source):
    rows=json.loads(source.read_text())
    check(stream_hash(validate(rows))==EXPECTED,"only built-in synthetic replay")
    if backend=='android':
        target=edge_sql.android_process()
        def runner(first,others,q):
            return target((first,"\n".join(others)+q))
    else:
        check(backend=='local',"backend")
        runner=local
    outputs=[trial(rows,runner,b) for b in [True,False]]
    malformed=[rows[:-1],[r[:] for r in rows],[r[:] for r in rows]]
    malformed[1][0][5]=True
    malformed[2][0][27]^=1
    for bad in malformed:
        try:
            ingest(1,bad)
        except ValueError:
            continue
        raise ValueError("invalid submission")
    return dict(backend=backend,sha256=EXPECTED,replays=outputs,malformed_rejected=3,
                service_actions=0,hardware_power_loss=False,production_admission=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path)
    p.add_argument("--capture",action="store_true")
    p.add_argument("--backend",choices=("local","android"),default="local")
    a=p.parse_args()
    if a.capture:
        capture(a.source)
    print(json.dumps(run(a.backend,a.source),sort_keys=True))
