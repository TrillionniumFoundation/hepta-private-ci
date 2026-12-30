"""Integer Q38 reference on SQLite. Remote mode only targets one authorized Android.

Programs are generated from fixed SQL and checked integers. The transient private
store contains only our synthetic numeric rows. No system or app data is read.
"""
from pathlib import Path
import sqlite3
import shutil
import subprocess
import tempfile
import numpy as np

Q=1<<24
S=1<<38


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def integers(row):
    return "("+",".join(str(int(x)) for x in row)+")"


def inserts(table,rows):
    require(table in ("weights","inputs","ranking"),"table")
    return "\n".join("INSERT INTO "+table+" VALUES "+",".join(
        integers(r) for r in rows[s:s+128])+";" for s in range(0,len(rows),128))


def recurrence(co):
    require(co.ndim==4 and co.shape[0]==5 and co.shape[2:]==(4,21),"coefficients")
    require(co.dtype.kind=="i" and int(co.min())>=0 and int(co.max())<=S,"alphabet")
    require((co[0]+co[1]+co[2]<=S).all() and (co[3]+co[4]<=S).all(),"nonconvex")
    n=co.shape[1]
    rows=[(i,t+1,j)+tuple(co[:,i,t,j]) for i in range(n) for t in range(4) for j in range(21)]
    # Q*S+S-1 fits a signed SQLite integer; both numerators use the OLD state.
    b="(w.db*x.b+w.g*x.a+w.rb*16777216+x.bc)"
    a="(w.da*x.a+w.ra*16777216+x.ac)"
    return f"""
BEGIN;
CREATE TABLE weights(i,t,j,db,g,rb,da,ra,PRIMARY KEY(i,t,j));
{inserts('weights',rows)}
CREATE TABLE states AS
WITH RECURSIVE x(i,t,j,b,a,bc,ac) AS (
  SELECT i,0,j,8388608,8388608,0,0 FROM weights WHERE t=1
  UNION ALL
  SELECT x.i,w.t,x.j,{b}/{S},{a}/{S},{b}%{S},{a}%{S}
  FROM x JOIN weights w ON x.i=w.i AND x.j=w.j AND w.t=x.t+1
) SELECT * FROM x WHERE t>0;
COMMIT;
""", "SELECT i,t,j,b,a,bc,ac FROM states ORDER BY i,t,j;"


def ballot(decoded,priority):
    require(decoded.ndim==3 and decoded.shape[1:]==(4,14) and decoded.dtype.kind=="i" and
            int(decoded.min())>=0 and int(decoded.max())<=31,"symbols")
    require(sorted(priority.tolist())==list(range(7)),"priority")
    x=decoded.reshape(-1,2,2,7)
    data=[(i,j)+tuple(int(v)*(Q//32) for v in x[i,:,:,j].ravel())
          for i in range(len(x)) for j in range(7)]
    tie=[(label,pos) for pos,label in enumerate(priority)]
    half=S//2
    # First average the two temporal halves; then combine unigram and phrase.
    return f"""
BEGIN;
CREATE TABLE inputs(i,j,p,q,r,s,PRIMARY KEY(i,j));
CREATE TABLE ranking(j PRIMARY KEY,pos);
{inserts('inputs',data)}
{inserts('ranking',tie)}
CREATE TABLE scores AS WITH first AS (
 SELECT i,j,(p*{half}+r*{half})/{S} AS a,(q*{half}+s*{half})/{S} AS b FROM inputs)
 SELECT i,j,(a*{half}+b*{half})/{S} AS val FROM first;
CREATE TABLE winner AS
 SELECT i,j FROM (SELECT i,j,ROW_NUMBER() OVER(PARTITION BY i ORDER BY val DESC,pos) AS rn
 FROM scores JOIN ranking USING(j)) WHERE rn=1;
CREATE TABLE draft(id INTEGER PRIMARY KEY, first_id INTEGER, second_id INTEGER);
INSERT INTO draft SELECT a.i/2,a.j,b.j FROM winner a JOIN winner b ON b.i=a.i+1 WHERE a.i%2=0;
COMMIT;
""", "SELECT id,first_id,second_id FROM draft ORDER BY id;"


def run_local(program):
    statement,query=program
    with tempfile.TemporaryDirectory(prefix="hcsn-sql-") as tmp:
        db=Path(tmp)/"draft.db"
        connection=sqlite3.connect(str(db))
        try:
            connection.executescript(statement)
        finally:
            connection.close()
        connection=sqlite3.connect(str(db))
        try:
            require(connection.execute("PRAGMA quick_check").fetchall()==[("ok",)],"integrity")
            return connection.execute(query).fetchall()
        finally:
            connection.close()


def android_process():
    """Check normal Android bridge state. Never establish or change a pairing."""
    adb=shutil.which("adb")
    require(adb is not None,"bridge unavailable")
    status=subprocess.run([adb,"devices"],timeout=12,capture_output=True,text=True,check=True)
    states=[r.split() for r in status.stdout.splitlines()[1:] if r.strip()]
    require(len(states)==1 and len(states[0])==2 and states[0][1]=="device","need one authorized runtime")
    serial=states[0][0]
    def execute(program):
        statement,query=program
        require("END_HCSN" not in statement+query,"delimiter")
        body="""set -eu
umask 077
d=$(mktemp -d /data/local/tmp/hcsn_fixture.XXXXXXXX)
case "$d" in /data/local/tmp/hcsn_fixture.????????) ;; *) exit 12 ;; esac
db="$d/draft.db"
finish() {
  rm -f "$db" "$db-journal" "$db-wal" "$db-shm"
  rmdir "$d"
}
trap finish EXIT
sqlite3 -batch -bail "$db" <<'END_HCSN'
"""+statement+"""
END_HCSN
sqlite3 -batch -bail -noheader "$db" <<'END_HCSN'
PRAGMA quick_check;
"""+query+"""
END_HCSN
"""
        p=subprocess.run([adb,"-s",serial,"shell","-T","sh"],input=body,
                         text=True,capture_output=True,timeout=60)
        require(p.returncode==0,"Android SQL execution failed, code "+str(p.returncode))
        data=p.stdout.splitlines()
        require(data and data[0]=="ok","Android integrity check")
        return [tuple(map(int,row.split("|"))) for row in data[1:]]
    return execute
