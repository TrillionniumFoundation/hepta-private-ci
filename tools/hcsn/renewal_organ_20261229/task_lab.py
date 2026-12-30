"""Offline synthetic-only Android/SQLite fixture. No custom input or external services."""
from datetime import date
from hashlib import sha256
from pathlib import Path
import argparse
import json
import task_organ as flow
import task_frames as wire
import role_stream as rs
import task_sql as sql

check=wire.check
EXPECTED="4ae5a849afe4b0c09477f0f207bcf34e8d3d02f1df31167b0145a4a6db7b2823"

def program(drafts):
    statement=["BEGIN IMMEDIATE;",
        "CREATE TABLE pending(i INTEGER NOT NULL,k INTEGER NOT NULL,x INTEGER NOT NULL CHECK(x BETWEEN 0 AND 255),PRIMARY KEY(i,k));",
        "CREATE TABLE batches(i INTEGER PRIMARY KEY,n INTEGER NOT NULL);"]
    encoded=[wire.encode(d) for d in drafts]
    for i,row in enumerate(encoded,1):
        statement.append(f"INSERT INTO batches VALUES({i},{len(row)});")
        content=",".join(f"({i},{j},{v})" for j,v in enumerate(row))
        statement.append(f"INSERT INTO pending VALUES {content};")
        statement.append(f"INSERT OR IGNORE INTO pending VALUES {content};")
    statement+=["COMMIT;","BEGIN IMMEDIATE;","DELETE FROM batches;","DELETE FROM pending;","ROLLBACK;"]
    return "\n".join(statement),"SELECT i,n,k,x FROM batches JOIN pending USING(i) ORDER BY i,k;"

def restore(rows):
    saved={}
    for i,n,k,x in rows:
        check(1<=i<=4 and 0<=k<n<=768 and 0<=x<256,"range")
        size,buf=saved.setdefault(i,(n,bytearray()))
        check(n==size and k==len(buf),"out of order")
        buf.append(x)
    check(set(saved)=={1,2,3,4} and all(n==len(b) for n,b in saved.values()),"missing")
    return [wire.decode(bytes(saved[i][1])) for i in range(1,5)]

def main(android):
    rs.verify()
    result=flow.process(rs.cell.h.CarryAssembly(),flow.EXAMPLE,date(2026,12,30))
    digest=sha256((json.dumps(result,indent=2,sort_keys=True,ensure_ascii=False)+"\n").encode()).hexdigest()
    check(digest==EXPECTED,"synthetic fixture only")
    original=result["drafts"]
    query=program(original)
    execute=sql.android_process() if android else sql.run_local
    rows=execute(query)
    check(restore(rows)==original,"sender / receiver")
    failures=0
    for changes in (rows[:-1],rows+rows[:1],list(reversed(rows))):
        try:
            restore(changes)
        except ValueError:
            failures+=1
    check(failures==3,"negative controls")
    return dict(input_hash=digest,bytes=len(rows),reopen=len(original),actions=0,
                transport="android_sqlite" if android else "local_sqlite",
                fields=sum(len(d["parameters"]) for d in original),rejections=failures)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--android",action="store_true")
    print(json.dumps(main(p.parse_args().android),sort_keys=True,indent=2))
