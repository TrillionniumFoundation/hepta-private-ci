"""Local fixed receipt replay. Default offline. Optional pre-authorized Android test endpoint only."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
import json
import os
import re
import shutil
import sqlite3
import struct
import subprocess
import sys

PINS={
    "japp_cpu.json": "8b989a61202516b81c52ed4903d60e45d1b14cc6fcf23eb2a78e40a50aeaadeb",
    "pcast_cpu.json": "e4bf8fac1ccdbc49cb689e34fe70fb0237a04d388adbb5c2ba3505b6a6b6b386",
    "regional_hosts.json": "a3735922ea848c571d03288cd015ae0376e355ade140b5d447c504e69e4ae5c1",
    "kroute_sqlite.py": "60695649be957193edd5e636a59e60d8ecd1e60aaf8dc74b48f6f4c605de9d75",
    "kroute_android.py": "b6e2ac185b8263c7bba5fea163c1c22a073a6c74881f530d83d19cdb483fa81c",
    "kroute_packet.json": "947b899f694c69112716ed8c2f5d47cdddf8f0c4fe5136d478eaed608f3c398f",
    "kroute_android.json": "ee98e9300a6d7449797dff1e87bec04f22e078c7e3dadcc9746381a6c0f038bd",
    "jguard_index.py": "85d80345408c4eecbacfcf7b8cd7c1b198ef5f1ab3ed3d15ca7334ea347f037d",
    "jhandoff_owner.py": "9450eb4cb45e2712ea683236ed6c5aac270acf4b2595ce0c19b3e140a52f1a02"
}
NAMES=("main.db","proof.db")
PREFACE=("PRAGMA main.journal_mode=DELETE;PRAGMA ack.journal_mode=DELETE;PRAGMA temp_store=MEMORY;"
         "PRAGMA main.synchronous=FULL;PRAGMA ack.synchronous=FULL;")
MAP=(0,1,3)


def need(ok,code="invariant"):
    if not ok:
        raise RuntimeError(code)


def sha(b):
    return sha256(b).hexdigest()


def compact(x):
    return json.dumps(x,separators=(",",":")).encode("ascii")


def stage(root):
    raw=sys.stdin.buffer.read(98305)
    need(len(raw)<=98304,"packet size")
    def unique(pairs):
        need(len(dict(pairs))==len(pairs),"duplicate member")
        return dict(pairs)
    files=json.loads(raw.decode("utf8"),object_pairs_hook=unique)
    need(type(files) is dict and set(files)==set(PINS),"packet names")
    for k,v in files.items():
        need(type(v) is str and sha(v.encode())==PINS[k],"packet hash "+k)
    for k,v in files.items():
        (root/k).write_bytes(v.encode())
    sys.path.insert(0,str(root))
    import kroute_android as kernel
    import jguard_index as witness
    import jhandoff_owner as owner
    import kroute_sqlite as db
    for module in (kernel,witness,owner,db):
        need(Path(module.__file__).resolve().parent==root,"source path")
    app=json.loads(files["japp_cpu.json"])
    hist=json.loads(files["kroute_android.json"])["reply"]
    rows=owner.source()
    need(app["schema"]=="japp.v1" and app["removed"] and not app["device_calls"]
         and not app["external_grant"] and app["source"]==owner.SOURCE,"desktop receipt")
    need(app["generations"]==[0,1,2] and app["totals"]==[600,860,600] and app["workbook"]["terminal"]
         and app["hepta"]["withdrawn"] and app["hepta"]["original_preserved"],"desktop terminal")
    books=app["workbook"]["archive_sha256"]
    need(len(set(books))==3 and app["hepta"]["actual_result"]["sha256"]==books[1],"saved workbook")
    need(app["plan"]==owner.PLAN==hist["history"][1]["plan"]==sha(compact(rows)),"plan")
    need(all(re.fullmatch("[A-Z]{2}",k) and type(x) is type(y) is int for k,x,y in rows),"values")
    need(hist["history"][0]==hist["history"][2] and hist["packet"]==kernel.PACKET,"K")
    for i in range(3):
        v=[[k,x,y if i==1 else x,y-x if i==1 else 0] for k,x,y in rows]
        need(sha(compact(v))==app["digest_states"][i],"desktop row identity")
    sql=kernel.scripts(files["kroute_packet.json"].encode())
    need(all(op.startswith("BEGIN IMMEDIATE;") and op.endswith("COMMIT;") for op in sql[1]),"K ABI")
    return app,hist,rows,sql,witness,owner


class Offline:
    def __init__(self,root):
        self.root=root
        self.info=dict(mode="offline",sqlite=sqlite3.sqlite_version)
    def run(self,sql,bad=False):
        with closing(sqlite3.connect(self.root/NAMES[0],isolation_level=None)) as con:
            con.execute("ATTACH DATABASE ? AS ack",(str(self.root/NAMES[1]),))
            out=[]
            start=0
            src=PREFACE+sql
            try:
                for j,c in enumerate(src):
                    if c==";" and sqlite3.complete_statement(src[start:j+1]):
                        cur=con.execute(src[start:j+1])
                        out.extend("|".join(map(str,row)) for row in cur)
                        start=j+1
                need(not src[start:].strip(),"incomplete statement")
            except sqlite3.IntegrityError as e:
                need(bad and "CHECK constraint failed" in str(e),"SQL refusal")
                return []
            need(not bad,"invalid statement accepted")
            need(out[:2]==["delete","delete"],"journal mode")
            return out[2:]
    def copy(self,reset=False):
        for n in NAMES:
            a,b=self.root/n,self.root/(n+".initial")
            if reset:
                a,b=b,a
            shutil.copyfile(a,b)
            need(sha(a.read_bytes())==sha(b.read_bytes()),"copy")
    def cleanup(self):
        pass


class Android:
    """One already enrolled SDK 37 test target, no discovery beyond the existing adb listing."""
    def __init__(self):
        p=subprocess.run(["adb","devices"],capture_output=True,timeout=15,stdin=subprocess.DEVNULL)
        need(p.returncode==0 and not p.stderr,"existing server required")
        lines=p.stdout.decode("ascii").splitlines()
        targets=[s.split() for s in lines[1:] if s.strip()]
        need(lines and lines[0].startswith("List of devices attached") and
             len(targets)==1 and len(targets[0])==2 and targets[0][1]=="device","single existing target")
        self.serial=targets[0][0]
        need(self.shell("getprop ro.build.version.sdk")=="37"
             and self.shell("getprop ro.product.cpu.abi")=="x86_64","test platform")
        self.base=self.shell("umask 077; mktemp -d /data/local/tmp/hepta-jp-XXXXXXXX")
        need(re.fullmatch("/data/local/tmp/hepta-jp-[A-Za-z0-9]{8}",self.base),"private folder")
    def verify_cli(self):
        v=self.shell("cd "+self.base+" && umask 077 && HOME=$PWD TMPDIR=$PWD SQLITE_TMPDIR=$PWD "
                     'sqlite3 -batch -bail :memory: "select sqlite_version();"')
        need(v=="3.50.6","test SQLite")
        self.info=dict(mode="android-test",sqlite=v,sdk=37,abi="x86_64",app_launches=0)
    def shell(self,cmd,body=b"",bad=False):
        p=subprocess.run(["adb","-s",self.serial,"shell","-T",cmd],input=body,capture_output=True,timeout=30)
        if bad:
            need(p.returncode!=0 and b"CHECK constraint failed" in p.stdout+p.stderr,"remote SQL refusal")
            return ""
        need(p.returncode==0,"test shell")
        return p.stdout.decode("utf-8").strip()
    def run(self,sql,bad=False):
        need(all(not line.lstrip().startswith(".") for line in sql.splitlines()),"SQL only")
        raw=(".bail on\n.headers off\n.mode list\nATTACH DATABASE 'proof.db' AS ack;"+PREFACE+sql+"\n").encode("ascii")
        out=self.shell("cd "+self.base+" && umask 077 && HOME=$PWD TMPDIR=$PWD SQLITE_TMPDIR=$PWD "
                       "sqlite3 -batch -bail main.db",raw,bad).splitlines()
        if not bad:
            need(out[:2]==["delete","delete"],"journal mode")
        return out[2:]
    def copy(self,reset=False):
        for n in NAMES:
            a,b=n,n+".initial"
            if reset:
                a,b=b,a
            self.shell("cd "+self.base+" && umask 077 && cp "+a+" "+b+" && cmp -s "+a+" "+b)
    def cleanup(self):
        debris=" ".join(n+s for n in NAMES for s in ("",".initial","-journal","-wal","-shm"))
        self.shell("cd "+self.base+" && rm -f "+debris+" && cd /data/local/tmp && rmdir "+self.base)
        self.shell("test ! -e "+self.base)


def guard(expr):
    return "INSERT INTO guard VALUES(CASE WHEN ("+expr+") THEN 1 ELSE 0 END);"


class Replay:
    def __init__(self,root,app,hist,rows,sql,witness,owner):
        self.root=root
        self.app,self.hist,self.rows,self.owner=app,hist,rows,owner
        self.schema,self.ops,self.query=sql
        self.books=app["workbook"]["archive_sha256"]
        self.binding=sha(compact([PINS["japp_cpu.json"],app["plan"],self.books,app["digest_states"],hist["packet"]]))
        self.sid=sha(compact([self.binding,uuid4().hex]))[:32]
        self.W=root/"W"
        witness.enroll(self.W,self.sid)
        self.zero=(self.W/"index.db").read_bytes()
        self.wcalls=self.snapshots=0

    def ask(self,action,pair,answer):
        a,b=pair
        p="J2 "+self.owner.base(self.sid,"A")[3:]+str(uuid4())+f" {action} {MAP[a]} {MAP[b]}"
        proc=subprocess.run([sys.executable,"-IB",str(self.root/"jguard_index.py"),"ok"],
              cwd=self.W,env=dict(PATH=os.environ["PATH"],HOME=str(self.root),TMPDIR=str(self.root)),
              input=(p+"\n").encode("ascii"),capture_output=True,timeout=30)
        self.wcalls+=1
        result="hold" if answer=="hold" else p+" "+answer
        need(proc.returncode==0 and proc.stdout==(result+"\n").encode("ascii"),"witness "+action)

    def mark(self,n):
        return [self.sid,self.binding,self.books[n],self.app["digest_states"][n],self.hist["history"][n]["weight"]]

    def log(self,n,kind):
        fields=self.mark(n)
        need(all(re.fullmatch("[a-f0-9]+",s) for s in fields) and kind in ("init","commit","repair"),"log fields")
        return "INSERT INTO ack.history VALUES("+str(n)+",'"+kind+"','"+"','".join(fields)+"');"

    def initialize(self):
        q=self.schema+"""BEGIN IMMEDIATE;
        CREATE TABLE allowed(k TEXT PRIMARY KEY,x INTEGER NOT NULL,y INTEGER NOT NULL);
        CREATE TABLE stock(k TEXT PRIMARY KEY,n INTEGER NOT NULL);
        CREATE TABLE prior(k TEXT PRIMARY KEY,n INTEGER NOT NULL);
        CREATE TABLE ack.history(g INTEGER PRIMARY KEY,kind TEXT,id TEXT,binding TEXT,book TEXT,state TEXT,weight TEXT);
        INSERT INTO stock SELECT region,100 FROM hits WHERE owner<>0 GROUP BY region;"""
        q+="".join(f"INSERT INTO allowed VALUES('{k}',{x},{y});" for k,x,y in self.rows)
        q+=self.log(0,"init")+self.stock_guard(0)+"COMMIT;"
        return q

    def stock_guard(self,n):
        col="y" if n==1 else "x"
        return guard(f"""(SELECT count(*) FROM stock)=6 AND
        (SELECT count(*) FROM stock JOIN allowed USING(k) WHERE n={col})=6 AND
        (SELECT count(*) FROM prior)={6 if n==1 else 0} AND
        (SELECT count(*) FROM generation WHERE n={n})=1""")

    def proof_guard(self,n):
        return guard(f"""(SELECT max(g) FROM ack.history)={n} AND
        (SELECT count(*) FROM ack.history WHERE g={n} AND id='{self.sid}' AND binding='{self.binding}'
         AND book='{self.books[n]}' AND state='{self.app["digest_states"][n]}')=1""")

    def transition(self,n,*,wrong=False):
        # Extend only the envelope of the pinned K transaction. No separate commit between ledgers.
        core=self.ops[n][len("BEGIN IMMEDIATE;"):-len("COMMIT;")]
        q="BEGIN IMMEDIATE;"+self.proof_guard(n)+self.stock_guard(n)+core
        if n==0:
            q+="""INSERT INTO prior SELECT k,n FROM stock;
            UPDATE stock SET n=100+10*(SELECT count(*) FROM hits WHERE owner<>0 AND region=stock.k);"""
        else:
            q+="UPDATE stock SET n=(SELECT prior.n FROM prior WHERE prior.k=stock.k);DELETE FROM prior;"
        q+=self.log(n+1,"commit")
        if wrong:
            q+="UPDATE stock SET n=310-n WHERE k IN ('EU','NA');"+guard("(SELECT sum(n) FROM stock)=860")
        return q+self.stock_guard(n+1)+self.proof_guard(n+1)+"COMMIT;"

    def repair(self):
        # Both local databases are at the original 23-row state. Never replay the 26-row save.
        return ("BEGIN IMMEDIATE;"+self.proof_guard(0)+self.stock_guard(0)+
                "UPDATE generation SET n=2 WHERE n=0;"+self.log(2,"repair")+
                self.proof_guard(2)+self.stock_guard(2)+"COMMIT;")

    def snapshot(self,n,*,repaired=False):
        query=self.query+"""
        SELECT 'boundary';PRAGMA ack.integrity_check;PRAGMA main.journal_mode;PRAGMA ack.journal_mode;
        PRAGMA main.synchronous;PRAGMA ack.synchronous;
        SELECT k,100,n,n-100 FROM stock ORDER BY k;
        SELECT g,kind,id,binding,book,state,weight FROM ack.history ORDER BY g;"""
        out=self.target.run(query)
        j=out.index("boundary")
        pre,post=out[:j],out[j+1:]
        need(pre[:3]==["ok",str(n),str(3 if n==1 else 0)],"primary")
        parts=pre[3:1020]
        need(len(parts)==1017 and all(re.fullmatch("[a0-9]{27}",v) for v in parts),"K layout")
        weight=sha(b"".join(struct.pack("<27f",*[int(u,16) for u in v]) for v in parts))
        active=pre[1020:-6]
        counts=[int(v.split("|")[1]) for v in pre[-6:]]
        ref=self.hist["history"][n]
        need(weight==ref["weight"] and counts==ref["counts"] and len(active)==ref["rows"]
             and sha("".join(v.replace("|",",")+"\n" for v in active).encode("ascii"))==ref["body"],"K readback")
        need(post[:5]==["ok","delete","delete","2","2"],"durable journals")
        rows=[]
        for line in post[5:11]:
            k,*values=line.split("|")
            rows.append([k,*map(int,values)])
        state=sha(compact(rows))
        need(state==self.app["digest_states"][n] and sum(r[2] for r in rows)==self.app["totals"][n],"four columns")
        phases=[0,2] if repaired else list(range(n+1))
        expected=[[str(i),"init" if not i else "repair" if repaired else "commit",*self.mark(i)] for i in phases]
        need([l.split("|") for l in post[11:]]==expected,"receipt ledger")
        self.snapshots+=1
        return dict(stage=n,weight=weight,cities=len(active),counts=counts,rows=rows,book=self.books[n],state=state,
                    entries=phases,terminal_repaired=repaired)

    def run(self,target):
        self.target=target
        target.run(self.initialize())
        first=self.snapshot(0)
        target.copy()
        self.ask("read",(0,0),"0 0 read")
        # Discard the first decision at the projector. A new process observes the mismatch.
        self.ask("put",(0,0),"0 1 changed")
        self.ask("read",(0,0),"hold")
        self.ask("sync",(0,0),"1 1 sync")
        target.run(self.transition(0,wrong=True),True)
        need(self.snapshot(0)==first,"cross-database negative rollback")
        target.run(self.transition(0))
        saved=self.snapshot(1)
        self.ask("put",(1,1),"1 1 repeat")
        target.run(self.transition(0),True)
        need(self.snapshot(1)==saved,"duplicate")
        self.ask("stop",(1,1),"1 3 changed")
        target.run(self.transition(1))
        last=self.snapshot(2)
        need(first["rows"]==last["rows"] and first["weight"]==last["weight"],"inverse")
        self.ask("stop",(2,2),"3 3 repeat")
        target.run(self.transition(0),True)
        need(self.snapshot(2)==last,"ABA")
        target.copy(reset=True)
        need(self.snapshot(0)==first,"paired reset")
        self.ask("put",(0,0),"hold")
        self.ask("read",(0,0),"hold")
        self.ask("sync",(0,0),"3 3 sync")
        target.run(self.repair())
        restored=self.snapshot(2,repaired=True)
        self.ask("read",(2,2),"3 3 read")
        self.ask("put",(2,2),"hold")
        need(restored["rows"]==last["rows"] and restored["weight"]==last["weight"],"terminal recovery")
        counter=None
        if type(target) is Offline:
            # Only in the disposable offline fixture. No second projected application.
            target.copy(reset=True)
            need(self.snapshot(0)==first,"offline initial")
            (self.W/"index.db").write_bytes(self.zero)
            self.ask("put",(0,0),"0 1 changed")
            counter=True
        return dict(schema="jphone.v1",target=target.info,app=PINS["japp_cpu.json"],binding=self.binding,
                    packet=self.hist["packet"],plan=self.app["plan"],timeline=[first,saved,last],repair=restored,
                    reopens=self.snapshots,witness_processes=self.wcalls,paired_rollback_reaccepted=False,
                    simultaneous_rollback_reaccepted=counter,stale_sql_rejections=2,same_total_wrong_rows="rejected",
                    device_replayed_after_terminal=False,external_authority=False)


if __name__=="__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode and sys.argv[1:] in ([],["--offline"],["--android-test"]),
         "python3 -IB jphone.py [--offline|--android-test]")
    with TemporaryDirectory(prefix="jguard-jphone-") as tmp:
        root=Path(tmp).resolve()
        app=Replay(root,*stage(root))
        target=Android() if sys.argv[1:]==["--android-test"] else Offline(root)
        try:
            if type(target) is Android:
                target.verify_cli()
            result=app.run(target)
        finally:
            target.cleanup()
    need(not root.exists(),"cleanup")
    print(json.dumps(dict(result,removed=True),sort_keys=True))
