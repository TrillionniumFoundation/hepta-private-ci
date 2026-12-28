"""One fresh systemd scope per role and batch. Record each message before forwarding."""
import json
import os
import signal
from pathlib import Path
import subprocess
import sys
from time import monotonic_ns as now

from sample_calendar import check,wire
from sample_contract import active,answers,collect,panel,release,request,verify_finish

TEST="authbus_dispatch::tests::objective_input_tests::canonical_input::admission_deadline::published_commit::published_terminal_scored_sample_survives_restart"
REQUIRED={"cpu.max":"25000 100000","memory.max":"2147483648","memory.swap.max":"0","pids.max":"256"}


def scope():
    s=Path("/proc/self/cgroup").read_text().strip()
    check(s.startswith("0::/"))
    return Path("/sys/fs/cgroup")/s[4:]


def usage():
    folder=scope()
    stat=dict(line.split() for line in (folder/"cpu.stat").read_text().splitlines())
    cpu={k:int(stat[k]) for k in ("usage_usec","nr_periods","nr_throttled","throttled_usec")}
    for name in ("memory.peak","pids.peak","memory.swap.peak"):
        if (folder/name).is_file():
            cpu[name]=int((folder/name).read_text())
    return cpu


class Peer:
    def __init__(self,root):
        self.root=root
        root.mkdir()
        self.trace=(root/"rows.jsonl").open("xb")
        self.start=now()

    def record(self,which,value):
        data=wire([now()-self.start,which,value])
        check(self.trace.write(data)==len(data))
        self.trace.flush()
        os.fsync(self.trace.fileno())

    def send(self,value):
        data=wire(value)
        self.record("out",value)
        check(sys.stdout.buffer.write(data)==len(data))
        sys.stdout.flush()

    def read(self):
        data=sys.stdin.buffer.readline(65537)
        check(0<len(data)<65537)
        value=json.loads(data)
        check(data==wire(value))
        self.record("in",value)
        return value


class Runner:
    def __init__(self,k,a,folder,command):
        self.k=k
        self.echo=command[-1]=="sample_echo.py"
        # libtest prints the test name inline in single-thread mode. This
        # also affects the read-only child. Only one exact test is eligible.
        env=dict(os.environ,RUST_TEST_THREADS="2",HEPTA_PUBLISHED_TEST_SAMPLE=k+" "+str(a))
        self.stderr=(folder/(k+".err")).open("xb")
        self.out=(folder/(k+".log")).open("xb")
        self.proc=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                   stderr=self.stderr,env=env)

    def line(self):
        data=self.proc.stdout.readline(4097)
        check(len(data)<4097)
        if data:
            self.out.write(data)
            self.out.flush()
        return data

    def result(self,kind):
        for i in range(100):
            data=self.line()
            check(data)
            raw=data.decode().strip()
            if raw.startswith(kind+" "):
                return raw.split()[1:]
            check(not any(marker in raw for marker in ("SAMPLE ","FROZEN ","RECOVERED ")))
        raise ValueError("missing frame")

    def predict(self,stage):
        k,name,run,stamp,p,q,kept=self.result("SAMPLE")
        check(k==self.k and name==stage and kept in ("true","false"))
        return [k,run,stamp,int(p),int(q),kept=="true"]

    def write(self,data):
        check(self.proc.stdin.write(data)==len(data))
        self.proc.stdin.flush()

    def finish(self):
        source,a,run,stamp,p,q,c,kept=self.result("FROZEN")
        k,head,chosen=self.result("RECOVERED")
        check(k==self.k and kept in ("true","false"))
        tail=[]
        for i in range(100):
            line=self.line()
            if not line:
                break
            check(not line.startswith((b"SAMPLE ",b"FROZEN ",b"RECOVERED ")))
            tail.append(line)
        check(not line and self.proc.wait(timeout=8)==0)
        if self.echo:
            check(tail==[b"ECHO-END\n"])
        else:
            check(any(b"1 passed; 0 failed" in row for row in tail))
        return [[source,int(a),run,stamp,int(p),int(q),int(c),kept=="true"],head,chosen]

    def close(self):
        if not self.proc.stdin.closed:
            self.proc.stdin.close()
        self.proc.wait(timeout=35)
        self.proc.stdout.close()
        self.out.close()
        self.stderr.close()


def expired(signum,frame):
    raise TimeoutError("sample handoff")


def inspect(peer,jobs,stage):
    from collections import Counter
    root=scope()
    names=Counter()
    for j in jobs:
        for t in (Path("/proc")/str(j.proc.pid)/"task").iterdir():
            try:
                s=(t/"comm").read_text().strip()
                names[s.split("-")[0]]+=1
            except FileNotFoundError:
                pass
    for tag in ("pids.current","pids.peak","pids.events"):
        names[tag]=(root/tag).read_text().strip()
    with (peer.root/("profile."+stage)).open("xb") as f:
        f.write(wire(dict(names)))


def execute(peer,ix,command):
    op,assigned=peer.read()
    check(op=="batch")
    rows=active(ix,assigned)
    jobs=[]
    signal.signal(signal.SIGALRM,expired)
    signal.alarm(90)
    try:
        for k,a in rows.items():
            jobs.append(Runner(k,a,peer.root,command))
        for stage in ("B","C"):
            batch=[stage,[j.predict(stage) for j in jobs]]
            inspect(peer,jobs,stage)
            request(batch,stage,rows)
            peer.send(batch)
            values=answers(peer.read(),stage,batch[1])
            for j in jobs:
                j.write(values[j.k])
        peer.send(["done",[j.finish() for j in jobs]])
    finally:
        signal.alarm(0)
        with (peer.root/"profile.end").open("xb") as f:
            f.write(wire({k:(scope()/k).read_text().strip() for k in ("pids.events","pids.peak","memory.peak","cpu.stat")}))
        for j in jobs:
            j.close()


def score(peer,ix,data):
    plan=panel(ix,data)
    rows=active(ix,plan)
    check(peer.read()==["start",ix])
    peer.send(["batch",plan])
    for stage in ("B","C"):
        batch=peer.read()
        peer.send(release(data,batch,stage,rows))
    receipt=verify_finish(peer.read(),batch,data)
    peer.record("verified",receipt)


def main(role,folder,ix,program):
    check(role in ("scorer","actor") and ix in range(5))
    os.umask(0o077)
    cap={k:(scope()/k).read_text().strip() for k in REQUIRED}
    check(cap==REQUIRED and os.sched_getaffinity(0)=={1})
    peer=Peer(folder)
    data=collect(ix,Path.cwd().parent/"sample30Eval/private") if role=="scorer" else None
    peer.send(["ready",role,ix,cap,usage()])
    if role=="scorer":
        score(peer,ix,data)
    else:
        if program=="sim":
            check(ix in (3,4))
            command=[sys.executable,"-B","-S","sample_echo.py"]
        else:
            check(Path(program).is_absolute() and Path(program).is_file())
            command=[program,"--exact",TEST,"--nocapture"]
        execute(peer,ix,command)
    peer.send(["end",role,ix,usage()])
    peer.trace.close()


if __name__=="__main__":
    main(sys.argv[1],Path(sys.argv[2]),int(sys.argv[3]),sys.argv[4])
