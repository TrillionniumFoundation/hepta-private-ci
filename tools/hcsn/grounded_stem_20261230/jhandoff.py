"""Offline handoff audit. Linux, Python 3.12, java and javac 8+, standard libraries only."""
from pathlib import Path
from subprocess import run, Popen, PIPE
from tempfile import TemporaryDirectory
from uuid import uuid4
import fcntl
import json
import os
import select
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import jhandoff_owner as owner


def check(ok,why="invariant"):
    if not ok:
        raise ValueError(why)


counts=dict(java=0,owner=0)


def call(cwd,args,payload=b"",status=0):
    counts["java" if args[0]=="java" else "owner"]+=1
    p=run(args,input=payload,stdout=PIPE,env=env,cwd=cwd,timeout=40)
    check(p.returncode==status,(args[-1],status,p.returncode))
    if status:
        check(not p.stdout,"early receipt")
        return None
    check(p.stdout.count(b"\n")==1 and p.stdout.endswith(b"\n"),"line")
    return p.stdout[:-1].decode("ascii")


class Lab:
    def __init__(self,name):
        self.home=base/("jhandoff-"+name)
        self.home.mkdir(mode=0o700)
        self.sid=uuid4().hex
        self.rows=owner.provision(self.home,self.sid)
        self.raw=owner.compact(self.rows)

    def route(self,cmd,expect=None,receipt=None):
        place=self.home/"R"
        if receipt is not None:
            (place/"receipt").write_bytes(receipt.encode("ascii"))
        got=call(place,[sys.executable,"-IB",str(HERE/"jhandoff_owner.py"),cmd])
        if expect is not None:
            check(got==expect,("route",cmd,got[:12]))
        return got

    def attempt(self,k,slot="mail0",body=b"",fail="ok"):
        code={"pre":71,"between":72,"post":73,"ok":0}[fail]
        return call(self.home/k,[*java,slot,fail],body,code)

    def mail(self,k,slot,control):
        (self.home/k/slot).write_bytes(control.encode("ascii"))

    def scan(self,k,phase):
        img=owner.image(self.sid,k,phase,self.rows)
        result=self.attempt(k,"read")
        check(result=="view "+phase+" "+owner.digest(img),"view")
        for name in ("fence","stock"):
            check((self.home/k/name).read_bytes()==img,"durable "+name)
        return img

    def ack(self,k,phase):
        return owner.proof(self.sid,k,phase,self.rows)

    def race(self,k,jobs):
        # Independent JVMs announce readiness before attempting the same OS file lock.
        dest=self.home/k
        procs=[]
        try:
            with (dest/"gate").open("r+b") as gate:
                fcntl.lockf(gate,fcntl.LOCK_EX)
                for slot,body in jobs:
                    p=Popen([*java,slot,"queue"],cwd=dest,stdin=PIPE,stdout=PIPE,env=env)
                    procs.append(p)
                    counts["java"]+=1
                    p.stdin.write(body)
                    p.stdin.close()
                for p in procs:
                    check(select.select([p.stdout],[],[],20)[0] and p.stdout.readline()==b"queued\n","queue")
                check(all(p.poll() is None for p in procs),"queue exit")
                fcntl.lockf(gate,fcntl.LOCK_UN)
            result=[]
            for p in procs:
                check(p.wait(timeout=30)==0,"JVM")
                result.append(p.stdout.read().decode("ascii").rstrip("\n"))
            return result
        finally:
            for p in procs:
                if p.poll() is None:
                    p.kill()
                    p.wait()
                p.stdout.close()


def used():
    x=Lab("used")
    packet=(HERE/"pcast_cpu.json").read_bytes()
    a=x.route("send")
    start=x.scan("A","fresh")
    check(x.attempt("A",body=packet)=="hold","receipt as authority")
    x.mail("A","mail0",a)
    x.mail("B","mail0",a)
    check(x.attempt("B",body=x.raw)=="hold","wrong destination")
    check(x.attempt("A",body=packet)=="hold","receipt as proposal")
    wrong=json.loads(x.raw)
    wrong[2][2],wrong[3][2]=wrong[3][2],wrong[2][2]
    check(x.attempt("A",body=owner.compact(wrong))=="hold","same total")
    clock=x.home/"A"/"clock"
    for now in (b"9",b"20"):
        clock.write_bytes(now)
        check(x.attempt("A",body=x.raw)=="hold","validity")
    clock.write_bytes(b"19")
    x.attempt("A",body=x.raw,fail="pre")
    x.scan("A","fresh")
    x.attempt("A",body=x.raw,fail="between")
    saved=owner.image(x.sid,"A","saved",x.rows)
    check((x.home/"A"/"stock").read_bytes()==start and (x.home/"A"/"fence").read_bytes()==saved)
    check(x.attempt("A",body=x.raw)=="repeat "+x.ack("A","saved"),"recover and suppress")
    x.scan("A","saved")
    x.route("move","A move")
    retirement=x.route("send")
    x.mail("A","mail1",retirement)
    x.route("take","hold",x.ack("A","saved"))
    clock.write_bytes(b"25")
    x.attempt("A","mail1",fail="post")
    end=x.scan("A","restored")
    check(start!=end and start.split(b"\n",1)[1]==end.split(b"\n",1)[1],"ABA")
    note=x.attempt("A","mail1")
    check(note=="repeat "+x.ack("A","restored"))
    x.route("take","A restored",note.split(" ",1)[1])
    x.route("take","hold",note.split(" ",1)[1])
    x.route("send","hold")
    clock.write_bytes(b"19")
    check(x.attempt("A",body=x.raw)=="hold","replay after undo")
    for name in ("fence","stock"):
        (x.home/"A"/name).write_bytes(saved)
        x.scan("A","restored")
    x.scan("B","fresh")
    return a


def transferred(foreign):
    x=Lab("move")
    start=x.scan("A","fresh")
    x.mail("A","mail0",foreign)
    check(x.attempt("A",body=x.raw)=="hold","wrong operation")
    a=x.route("send")
    x.mail("A","mail0",a)
    x.route("move","A move")
    retire=x.route("send")
    x.mail("A","mail1",retire)
    x.attempt("A","mail1",fail="between")
    x.route("show","A move")
    check(x.route("send")==retire,"no activation while pending")
    msg=x.attempt("A","mail1")
    check(msg=="repeat "+x.ack("A","unused"))
    x.scan("A","unused")
    x.route("take","B open",msg.split(" ",1)[1])
    x.route("take","hold",msg.split(" ",1)[1])
    b=x.route("send")
    x.mail("B","mail0",b)
    check(x.attempt("A",body=x.raw)=="hold","old target")
    out=x.race("B",[("mail0",x.raw)]*3)
    ack=x.ack("B","saved")
    check(out.count("changed "+ack)==1 and out.count("repeat "+ack)==2,"concurrent duplicate")
    x.scan("B","saved")
    x.route("stop","B stop")
    x.route("take","hold",msg.split(" ",1)[1])
    x.mail("B","mail1",x.route("send"))
    note=x.attempt("B","mail1")
    check(note=="changed "+x.ack("B","restored"))
    x.route("take","B restored",note.split(" ",1)[1])
    x.route("send","hold")
    x.scan("B","restored")
    check(x.attempt("B",body=x.raw)=="hold")
    # Counterexamples only in the finished fixture. Never use these steps for recovery.
    p=x.home/"A"
    fence=p/"fence"
    final=fence.read_bytes()
    fence.unlink()
    check(x.attempt("A",body=x.raw)=="hold","missing record")
    fence.write_bytes(start)
    x.scan("A","unused")
    (p/"stock").write_bytes(owner.image(x.sid,"A","saved",x.rows))
    check(x.attempt("A",body=x.raw)=="hold","incomparable")
    for name in ("stock","fence"):
        (p/name).write_bytes(start)
    check(x.attempt("A",body=x.raw)=="changed "+x.ack("A","saved"),"paired rollback witness")
    check(final!=start)
    x.route("send","hold")


def contested():
    x=Lab("contested")
    x.mail("A","mail0",x.route("send"))
    x.route("move","A move")
    x.mail("A","mail1",x.route("send"))
    apply,stop=x.race("A",[("mail0",x.raw),("mail1",b"")])
    if apply=="hold":
        phase,result="unused","B open"
    else:
        check(apply=="changed "+x.ack("A","saved"))
        phase,result="restored","A restored"
    check(stop=="changed "+x.ack("A",phase))
    x.scan("A",phase)
    x.route("take",result,stop.split(" ",1)[1])
    check(x.attempt("A",body=x.raw)=="hold")
    if phase=="unused":
        # Already handed off but never applied on B. Close it before teardown.
        x.route("stop","B stop")
        x.mail("B","mail1",x.route("send"))
        note=x.attempt("B","mail1")
        check(note=="changed "+x.ack("B","unused"))
        x.route("take","B unused",note.split(" ",1)[1])
    x.route("send","hold")
    return phase


if __name__=="__main__":
    check(sys.flags.isolated and sys.dont_write_bytecode,"python3 -IB jhandoff.py")
    with TemporaryDirectory(prefix="jhandoff-") as work:
        base=Path(work).resolve()
        env=dict(PATH=os.environ["PATH"],HOME=work,TMPDIR=work,LC_ALL="C.UTF-8")
        jvm=["-XX:-UsePerfData","-Djava.io.tmpdir="+work,"-Duser.home="+work]
        java=["java",*jvm,"-cp",work,"JHandoff"]
        ver=run(["java",*jvm,"-version"],capture_output=True,env=env,cwd=base,check=True,timeout=20)
        version=(ver.stderr or ver.stdout).decode().splitlines()[0]
        run(["javac",*["-J"+o for o in jvm],"-encoding","UTF-8","-source","8","-target","8",
             "-proc:none","-classpath",work,"-d",work,str(HERE/"jhandoff.java")],
             check=True,timeout=60,env=env,cwd=base)
        transferred(used())
        race=contested()
    check(not base.exists(),"cleanup")
    print(json.dumps(dict(schema="jhandoff.v1",java=version,source=owner.SOURCE,plan=owner.PLAN,
        completed_transfer="unused only",on_undo="terminal",same_data_aba=True,negative_missing="hold",
        paired_rollback_reaccepted=True,single_copy_reconciled=True,concurrent_receipts=[1,2],
        interrupted=[71,72,73],race_winner="retire" if race=="unused" else "apply",
        device_operations=0,external_authority=False,removed=True,processes=counts),sort_keys=True))
