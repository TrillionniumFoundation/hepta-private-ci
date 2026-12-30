"""Supplementary local DB clients and deliberate child exits. The Android reader is unchanged."""
from contextlib import closing
import json,os,sqlite3,subprocess,sys,tempfile
from pathlib import Path
from source import HERE,db
from inbox import init,note,read,draft,intervene,release,after,withdraw,require,audit,authorized
from calc import review

LABELS=("stable","revoke","rotate","during","withdraw_after_read","successor",
        "exit_uncommitted","exit_staged","exit_released")


def crashed(root,kind,row,reply):
    # Only the parent creates the temporary database and defines the child entry point.
    child='''import json,os,sys
from pathlib import Path
from source import db
from inbox import draft,release,require
kind,row,reply=json.load(sys.stdin)
c=db(Path.cwd()/"isolated.sqlite")
row=tuple(row)
if kind=="exit_uncommitted":
    c.execute("BEGIN IMMEDIATE")
    c.execute("INSERT INTO draft VALUES(?,?,?,?,?,?,?,?)",row)
    os._exit(73)
if kind=="exit_staged":
    draft(c,row)
    os._exit(74)
if kind=="exit_released":
    require(release(c,row,[tuple(x) for x in reply])=="released")
    os._exit(75)
raise ValueError("bad local fixture")
'''
    env=dict(PATH="/usr/bin:/bin",PYTHONPATH=str(HERE),HOME=str(root),TMPDIR=str(root))
    proc=subprocess.run([sys.executable,"-B","-c",child],input=json.dumps([kind,row,reply]),text=True,
                        cwd=root,env=env,timeout=15)
    require(proc.returncode=={"exit_uncommitted":73,"exit_staged":74,"exit_released":75}[kind])
    return proc.returncode


def exercise(root,values):
    file=root/"isolated.sqlite"
    rows={k:(t,*values) for t,k in enumerate(LABELS,1)}
    init(file,[(r[0],k) for k,r in rows.items()])
    exits={}
    with closing(db(file)) as c:
        for k,row in rows.items():
            if k in ("exit_uncommitted","exit_staged"):
                exits[k]=crashed(root,k,row,[])
            else:draft(c,row)
            intervene(c,row[0],k)
    with closing(db(file,True)) as ro:
        raw=ro.execute("SELECT * FROM draft ORDER BY slot").fetchall()
        require(len(raw)==8 and rows["exit_uncommitted"] not in raw and rows["exit_staged"] in raw)
        require(read(ro,rows["exit_staged"][0]) is None)
    with closing(db(file)) as c,closing(db(file)) as other:
        c.execute("BEGIN IMMEDIATE")
        guarded=[row for row in c.execute("SELECT * FROM draft ORDER BY slot") if authorized(c,row[0])]
        require(len(guarded)==6 and all(row in guarded for name,row in rows.items()
                                    if name not in ("revoke","rotate","exit_uncommitted")))
        other.execute("PRAGMA busy_timeout=1")
        try:
            intervene(other,rows["during"][0],"revoke")
        except sqlite3.OperationalError as e:
            require(e.sqlite_errorcode==sqlite3.SQLITE_BUSY)
        else:raise AssertionError("writer was not serialized")
        # Read linearization is before the queued revocation. Holding a lock across Calc is costly.
        replies,evidence=review(guarded)
        c.commit()
        intervene(other,rows["during"][0],"revoke")
    received={row[0]:[row] for row in replies}
    outcome={}
    with closing(db(file)) as c,closing(db(file,True)) as ro:
        for k,row in rows.items():
            t=row[0]
            reply=received.get(t,[])
            if k=="exit_uncommitted":
                require(not reply and read(ro,t) is None)
                outcome[k]="absent"
                continue
            if k=="exit_released":
                exits[k]=crashed(root,k,row,reply)
                require(read(ro,t)==row and release(c,row,reply)=="replay")
                outcome[k]="one_copy"
                continue
            phase=release(c,row,reply)
            if k in ("revoke","rotate","during"):
                require(phase=="authorization_changed" and read(ro,t) is None)
                outcome[k]="previously_read" if reply else "not_exported"
                continue
            require(phase=="released")
            if k=="withdraw_after_read":
                require(read(ro,t)==row)
                intervene(c,t,"revoke")
                require(withdraw(c,row) and read(ro,t) is None)
                outcome[k]="released_then_retracted"
                continue
            outcome[k]=after(c,ro,k,row,reply)
        terminal=audit(ro)
    require(terminal["remaining"]==4)
    return dict(legacy_exportable=len(raw),guarded_exported=len(guarded),client=evidence,
                exits=exits,writer_busy=True,outcome=outcome,terminal=terminal)


def main():
    import hashlib
    frozen=json.loads((HERE/"RECOVERY_LOCK.json").read_bytes())
    for name,d in frozen.items():require(hashlib.sha256((HERE/name).read_bytes()).hexdigest()==d)
    for name,d in json.loads((HERE/"LOCK.json").read_bytes()).items():
        require(hashlib.sha256((HERE/name).read_bytes()).hexdigest()==d)
    r=json.loads((HERE/"RESULTS.json").read_bytes())
    sample=r["examples"]["stable"]
    require(sample["status"]=="received" and sample["row"]==sample["final"])
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        report=exercise(root,sample["row"][1:])
    require(not root.exists())
    print(json.dumps(dict(source=r["trace"],removed=True,**report),sort_keys=True,indent=2))

if __name__=="__main__":main()
