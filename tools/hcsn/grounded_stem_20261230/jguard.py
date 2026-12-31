"""Exercise the guarded one-row protocol with ordinary processes and three isolated stores."""
from contextlib import closing
from pathlib import Path
from subprocess import PIPE,Popen,run
from tempfile import TemporaryDirectory
from uuid import uuid4
import json
import os
import select
import sqlite3
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import jhandoff_owner as route
import jguard_index as witness

counts=dict(jvm=0,witness=0,router=0)
observed=set()


def need(b,detail="invariant"):
    if not b:
        raise ValueError(detail)


def launch(root,cmd,data=b"",code=0):
    p=run(cmd,cwd=root,env=env,input=data,stdout=PIPE,timeout=40)
    need(p.returncode==code,("exit",code,p.returncode))
    if code:
        need(not p.stdout,"receipt before death")
        return None
    need(p.stdout.count(b"\n")==1 and p.stdout.endswith(b"\n"),"output")
    return p.stdout[:-1].decode("ascii")


class Lab:
    def __init__(self,case):
        self.root=base/("jguard-"+case)
        self.root.mkdir(mode=0o700)
        self.sid=uuid4().hex
        self.authority=self.root/"jhandoff-owner"
        self.authority.mkdir(mode=0o700)
        self.rows=route.provision(self.authority,self.sid)
        self.request=route.compact(self.rows)
        for k in ("A","B"):
            (self.authority/k).rename(self.root/k)
        witness.enroll(self.root/"W",self.sid)
        self.w=(self.root/"W"/"index.db")
        self.zero=self.w.read_bytes()
        self.index(0)

    def index(self,g):
        with closing(sqlite3.connect(self.w.as_uri()+"?mode=ro",uri=True)) as db:
            need(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)])
            need(db.execute("SELECT * FROM witness").fetchall()==[(self.sid,g)],"index state")
        observed.add(g)

    def owner(self,cmd,expected=None,ack=None):
        r=self.authority/"R"
        counts["router"]+=1
        if ack is not None:
            (r/"receipt").write_bytes(ack.split(" ",1)[1].encode("ascii"))
        msg=launch(r,[sys.executable,"-IB",str(HERE/"jhandoff_owner.py"),cmd])
        if expected is not None:
            need(expected==msg,"owner "+cmd)
        return msg

    def deliver(self,k,slot):
        letter=self.owner("send")
        need(letter.startswith(route.base(self.sid,k)))
        (self.root/k/slot).write_bytes(letter.encode("ascii"))

    def check(self,k,phase):
        expected=route.image(self.sid,k,phase,self.rows)
        for name in ("fence","stock"):
            need((self.root/k/name).read_bytes()==expected,"materialization "+name)
        return expected

    def rewind(self,k):
        origin=route.image(self.sid,k,"fresh",self.rows)
        for name in ("fence","stock"):
            (self.root/k/name).write_bytes(origin)

    def call(self,k,op,want,*,fail="ok",stale=None):
        slot=dict(put="mail0",stop="mail1").get(op,op)
        body=self.request if op=="put" else b""
        status={"pre":71,"between":72,"post":73}.get(fail,0)
        local=fail if status else "ok"
        counts["jvm"]+=1
        with Popen([*java,"JGuard",slot,local],stdin=PIPE,stdout=PIPE,cwd=self.root/k,env=env) as p:
            try:
                p.stdin.write(body+b"\n")
                p.stdin.flush()
                need(select.select([p.stdout],[],[],20)[0],"query")
                q=p.stdout.readline()
                need(q.startswith(b"J2 ") and q.endswith(b"\n"),"outbound")
                if stale is not None:
                    need(stale.startswith("J2 ") and not stale.startswith(q[:-1].decode("ascii")+" "),"nonce")
                    reply=stale
                elif fail=="offline":
                    reply=None
                else:
                    where={"wpre":"pre","wpost":"post"}.get(fail,"ok")
                    counts["witness"]+=1
                    reply=launch(self.root/"W",[sys.executable,"-IB",str(HERE/"jguard_index.py"),where],
                                 q,{"wpre":74,"wpost":75}.get(fail,0))
                if reply is not None and fail!="loss":
                    p.stdin.write(reply.encode("ascii")+b"\n")
                p.stdin.close()
                need(p.wait(timeout=30)==status,"JVM exit")
                out=p.stdout.read()
                if status:
                    need(not out and want is None,"partial output")
                else:
                    need(out==(want+"\n").encode("ascii"),(k,op,fail,out[:12]))
                return reply
            finally:
                if p.poll() is None:
                    p.kill()
                    p.wait()

    def ack(self,k,phase,kind="repeat"):
        return kind+" "+route.proof(self.sid,k,phase,self.rows)

    def read(self,k,phase):
        expected=self.check(k,phase)
        want="view "+phase+" "+route.digest(expected)
        before=self.w.read_bytes()
        self.call(k,"read",want)
        self.call(k,"read",want)
        self.check(k,phase)
        need(before==self.w.read_bytes(),"read changed index")

    def deny_with_behind_local(self,k):
        for op in ("read","put"):
            self.call(k,op,"hold")


def recover_used():
    x=Lab("used")
    x.deliver("A","mail0")
    x.call("A","put","hold",fail="offline")
    x.call("A","read","hold",fail="offline")
    x.call("A","put","hold",fail="wpre")
    x.index(0)
    x.check("A","fresh")
    x.call("A","put","hold",fail="wpost")
    x.index(1)
    x.check("A","fresh")
    x.deny_with_behind_local("A")
    x.call("A","sync","hold",fail="offline")
    x.call("A","sync",None,fail="pre")
    x.check("A","fresh")
    x.call("A","sync",None,fail="between")
    need((x.root/"A"/"fence").read_bytes()==route.image(x.sid,"A","saved",x.rows))
    need((x.root/"A"/"stock").read_bytes()==route.image(x.sid,"A","fresh",x.rows))
    x.deny_with_behind_local("A")
    x.call("A","sync","aligned")
    old=x.call("A","put",x.ack("A","saved"))
    x.call("A","put","hold",stale=old)
    x.read("A","saved")
    x.owner("move","A move")
    x.deliver("A","mail1")
    x.call("A","stop",None,fail="post")
    x.index(3)
    x.read("A","restored")
    proof=x.ack("A","restored")
    x.call("A","stop",proof)
    x.owner("take","A restored",proof)
    x.owner("send","hold")
    x.rewind("A")
    # The archived lab entry itself rejects these new directories.
    counts["jvm"]+=1
    need(launch(x.root/"A",[*java,"JHandoff","mail0","ok"],x.request)=="hold")
    x.deny_with_behind_local("A")
    x.call("A","sync","aligned")
    x.read("A","restored")
    x.call("A","put","hold")
    x.index(3)
    terminal=x.w.read_bytes()
    x.w.write_bytes(x.zero)
    for op in ("put","sync","read"):
        x.call("A",op,"hold")
    x.check("A","restored")
    x.w.write_bytes(terminal)
    x.read("A","restored")


def transfer(apply):
    x=Lab("moved" if apply else "unused")
    x.deliver("A","mail0")
    x.owner("move","A move")
    x.deliver("A","mail1")
    x.call("A","stop","hold",fail="loss")
    x.index(2)
    x.owner("show","A move")
    x.check("A","fresh")
    x.deny_with_behind_local("A")
    x.call("A","sync","aligned")
    proof=x.ack("A","unused")
    x.call("A","stop",proof)
    x.owner("take","B open",proof)
    x.deliver("B","mail0")
    if apply:
        issued=x.call("B","put",None,fail="pre")
        x.index(4)
        x.check("B","fresh")
        x.deny_with_behind_local("B")
        x.call("B","sync","aligned")
        x.read("B","saved")
        x.call("B","put",x.ack("B","saved"))
    x.owner("stop","B stop")
    x.deliver("B","mail1")
    phase="restored" if apply else "unused"
    end=x.ack("B",phase,"changed")
    x.call("B","stop",end)
    x.index(6 if apply else 5)
    x.owner("take","B "+phase,end)
    x.owner("send","hold")
    for role in ("A","B"):
        x.rewind(role)
    for role in ("A","B"):
        x.deny_with_behind_local(role)
        if role=="B" and apply:
            x.call("B","put","hold",stale=issued)
        x.call(role,"sync","aligned")
        x.read(role,phase if role=="B" else "unused")
        x.call(role,"put","hold")
    if apply:
        # Deliberate limitation: the current receiver and its only outside index both rewind.
        # B and R are terminal but the offline caller has no authenticated live read of them.
        x.rewind("A")
        x.w.write_bytes(x.zero)
        x.call("A","put",x.ack("A","saved","changed"))
        x.index(1)
        x.read("A","saved")
        x.owner("send","hold")
        x.call("B","sync","hold")
        x.check("B","restored")


def lost_only():
    # Different limitation: no projector has seen W's first committed decision yet.
    x=Lab("no-projection")
    x.deliver("A","mail0")
    x.call("A","put","hold",fail="wpost")
    x.index(1)
    x.check("A","fresh")
    x.w.write_bytes(x.zero)
    x.call("A","put",x.ack("A","saved","changed"))
    x.index(1)
    x.read("A","saved")


if __name__=="__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode,"python3 -IB jguard.py")
    with TemporaryDirectory(prefix="jguard-") as work:
        base=Path(work).resolve()
        env=dict(PATH=os.environ["PATH"],HOME=work,TMPDIR=work,LC_ALL="C.UTF-8")
        jvm=["-XX:-UsePerfData","-Djava.io.tmpdir="+work,"-Duser.home="+work]
        java=["java",*jvm,"-cp",work]
        ver=run(["java",*jvm,"-version"],capture_output=True,env=env,cwd=base,check=True,timeout=20)
        version=(ver.stderr or ver.stdout).decode().splitlines()[0]
        run(["javac",*["-J"+o for o in jvm],"-encoding","UTF-8","-source","8","-target","8",
             "-proc:none","-classpath",work,"-d",work,str(HERE/"jhandoff.java"),str(HERE/"jguard.java")],
             check=True,timeout=60,env=env,cwd=base)
        recover_used()
        transfer(False)
        transfer(True)
        lost_only()
        need(observed==set(range(7)))
    need(not base.exists(),"cleanup")
    print(json.dumps(dict(schema="jguard.v1",java=version,source=route.SOURCE,plan=route.PLAN,
        index_states=sorted(observed),processes=counts,interrupted=[71,72,73,74,75],
        offline="hold",mismatch="hold",explicit_repair=True,replayed_reply="hold",
        paired_rewind_reaccepted=False,paired_and_witness_rewind_reaccepted=True,
        unobserved_decision_reaccepted_if_witness_rewinds=True,device_operations=0,removed=True),sort_keys=True))
