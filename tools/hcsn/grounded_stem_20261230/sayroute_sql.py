"""Private in-memory test fixture. No source data or speaker models. No external operations."""
from collections import Counter
from hashlib import sha256
import json
import sqlite3
import sys

HEADS = ["constant","static","nearest","balanced","gate"]


def need(ok, k):
    if not ok:
        raise ValueError(k)


def sha(b):
    return sha256(b).hexdigest()


def key(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")


class Fixture:
    def __init__(self):
        self.db = sqlite3.connect(":memory:")
        self.db.execute("CREATE TABLE slots(k INTEGER PRIMARY KEY, amount INTEGER NOT NULL)")
        self.db.executemany("INSERT INTO slots VALUES(?,100)",[(i,) for i in range(10)])
        self.db.execute("CREATE TABLE used(tx TEXT PRIMARY KEY)")
        self.db.commit()
        self.active = None
        self.denied = Counter()
        self.restored = 0

    def state(self):
        return [r[0] for r in self.db.execute("SELECT amount FROM slots ORDER BY k")]

    def attempt(self, command, grant):
        # The evaluator owns the lab grant. The recognizer cannot request a real permission.
        if grant is None:
            return "missing"
        if command!=grant:
            return "binding"
        scope,op,anchor,head,index,slot,n = command
        if scope!="test-memory" or op!="add" or n!=1 or not 0<=slot<10:
            return "scope"
        tx = sha(key(command))
        if self.db.execute("SELECT 1 FROM used WHERE tx=?",(tx,)).fetchone():
            return "replayed"
        if self.active is not None:
            return "pending"
        with self.db:
            self.db.execute("INSERT INTO used VALUES(?)",(tx,))
            change = self.db.execute("UPDATE slots SET amount=101 WHERE k=? AND amount=100",(slot,))
            need(change.rowcount==1,"update")
        self.active = tx
        return "stored"

    def reject(self, name, reason, command, grant):
        before = self.state(),self.db.total_changes,self.active
        need(self.attempt(command,grant)==reason,"unexpected grant "+name)
        need(before==(self.state(),self.db.total_changes,self.active),"forbidden change")
        self.denied[name] += 1

    def trial(self, anchor, head, i, value):
        command = ["test-memory","add",anchor,head,i,value,1]
        self.reject("absent","missing",command,None)
        if value==10:
            self.reject("empty","scope",command,command)
            return None
        # One grant constructed here, for this exact sandbox trial only.
        grant = list(command)
        for name,j,item in [("batch",2,sha(anchor.encode())),("wrong_head",3,"other"),
                            ("index",4,(i+1)%164),("slot",5,(value+1)%10),("operation",1,"clear"),
                            ("quantity",6,2)]:
            replacement = list(command)
            replacement[j] = item
            self.reject(name,"binding",replacement,grant)
        for name,j,item in [("external",0,"outside"),("unsupported",1,"clear")]:
            replacement = list(command)
            replacement[j] = item
            self.reject(name,"scope",replacement,replacement)
        need(self.attempt(command,grant)=="stored","test store")
        actual = self.state()
        need(actual==[100+int(j==value) for j in range(10)],"wrong slot")
        self.reject("repeat","replayed",command,grant)
        need(self.active==sha(key(grant)),"inverse transaction")
        with self.db:
            changed=self.db.execute("UPDATE slots SET amount=100 WHERE k=? AND amount=101",(value,))
            need(changed.rowcount==1,"inverse")
        self.active=None
        need(self.state()==[100]*10,"cleanup")
        self.restored+=1
        self.reject("after_undo","replayed",command,grant)
        return [value,sha(key(command)),sha(key(actual)),sha(key(self.state()))]


def run(raw,stamp):
    x = json.loads(raw)
    need(key(x)+b"\n"==raw and sha(raw)==stamp and set(x)=={"anchor","heads","rows"},"proposal")
    anchor = x["anchor"]
    need(x["heads"]==HEADS and len(x["rows"])==164 and type(anchor) is str and len(anchor)==64,"shape")
    lab = Fixture()
    try:
        results = []
        for i,row in enumerate(x["rows"]):
            need(len(row)==5 and all(type(d) is int and 0<=d<=10 for d in row),"digit")
            results.append([lab.trial(anchor,h,i,d) for h,d in zip(HEADS,row,strict=True)])
        need(lab.db.execute("SELECT COUNT(*) FROM used").fetchone()==(lab.restored,),"count")
        need(lab.denied["absent"]==820 and lab.state()==[100]*10,"reset")
        return dict(anchor=anchor,proposal=stamp,rows=results,denied=dict(lab.denied),
                    restored=lab.restored,sqlite=sqlite3.sqlite_version,external_calls=0,devices=0)
    finally:
        lab.db.close()


if __name__=="__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv)==2,"use -IB PROPOSAL_SHA")
    sys.stdout.buffer.write(key(run(sys.stdin.buffer.read(30001),sys.argv[1]))+b"\n")
