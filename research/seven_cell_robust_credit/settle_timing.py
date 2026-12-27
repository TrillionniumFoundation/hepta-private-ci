"""Single-host, separate-process ordinary replay with original Rust timeouts and receipts."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns as now

from cache_tasks import HERE,encoded,require
from settle_observed import Observed,settle
from settle_observed_check import run as review
from settle_observed_local import relay
from settle_proxy import Scorer
from settle_resident import THIS as RESIDENT,launch,read
from settle_split import experiment
from settle_split_setup import prepare
from settle_store import token


SELF = HERE/"settle_timing.py"
CASES = ("serial","resident","grouped")
REQUIRED = {"cpu.max":"25000 100000","memory.max":"2147483648","memory.swap.max":"0","pids.max":"256"}


def scope():
    index = Path("/proc/self/cgroup").read_text().strip()
    require(index.startswith("0::/"),"unified cgroup")
    return Path("/sys/fs/cgroup")/index[4:]


def limits():
    folder = scope()
    current = {k:(folder/k).read_text().strip() for k in REQUIRED}
    require(current==REQUIRED,"unexpected control")
    return current


def usage():
    path = scope()
    stat = dict(row.split() for row in (path/"cpu.stat").read_text().splitlines())
    cpu = {k:int(stat[k]) for k in ("usage_usec","nr_periods","nr_throttled","throttled_usec")}
    for name in ("memory.peak","pids.peak","memory.swap.peak"):
        if (path/name).is_file():
            cpu[name] = int((path/name).read_text())
    return cpu


class TimedStream:
    def __init__(self,link,events):
        self.link,self.events = link,events

    def write(self,v):
        return self.link.write(v)

    def flush(self):
        self.link.flush()
        self.events.append(now())

    def read(self,n):
        return self.link.read(n)

    def readline(self,n):
        result = self.link.readline(n)
        self.events.append(now())
        return result


class Timed(Observed):
    def __init__(self,*args):
        super().__init__(*args)
        self.barriers = []

    def wire(self,stream,slot):
        row = [now()]
        self.barriers.append(row)
        return super().wire(TimedStream(stream,row),slot)

    def summary(self):
        report = super().summary()
        report["wire_ns"] = [[b-a for a,b in zip(row,row[1:])] for row in self.barriers]
        # I, 6 A, 10 O, 10 B, 1 V, 1 C and the final R.
        require(len(self.barriers)==8 and all(len(row)==61 for row in self.barriers),"thirty exchanges")
        return report


def execute(program,mode,variant,ac,b,binary):
    with ExitStack() as stack:
        def spawn(role,folder,*args):
            return stack.enter_context(subprocess.Popen([sys.executable,"-B","-S",program,role,folder,
                                     variant,*args],stdin=subprocess.PIPE,stdout=subprocess.PIPE))
        scoring = spawn("B",b)
        agent = spawn("AC",ac,binary)
        try:
            channel = relay(mode,agent.stdin,agent.stdout,scoring.stdin,scoring.stdout)
            for proc in (agent,scoring):
                require(proc.wait(timeout=35)==0 and not proc.stdout.read(1),"child")
        finally:
            for proc in (agent,scoring):
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=20)
    return channel


def child(role,root,variant,binary=None,*,assemble=None):
    limits()
    info = json.loads((root/"assignment").read_bytes())
    pins = info["pins"]
    require(set(pins)==set(role),"separation")
    assembly = {} if assemble is None else {"assemble":assemble}
    if variant=="serial":
        if role=="B":
            settle(root)
        else:
            experiment(root,binary,Timed,observed=True,**assembly)
        return
    with TemporaryDirectory(prefix="p-",dir="/tmp") as tmp,ExitStack() as stack:
        addresses = {key:stack.enter_context(launch(root/key,pin,str(Path(tmp)/key))) for key,pin in pins.items()}
        if role=="B":
            settle(root,reader=lambda i,s:read(addresses["B"],pins["B"],i,s),panels=variant=="grouped")
        else:
            class Persistent(Scorer):
                def __init__(self,folder,pin):
                    super().__init__(folder,pin)
                    self.args = [sys.executable,"-B","-S",RESIDENT,"score",folder,pin,addresses[folder.name]]
            experiment(root,binary,Timed,observed=True,scorer=Persistent,**assembly)


def trial(binary,z,sensor,root,mode,variant):
    cap = limits()
    before = usage()
    start = now()
    require(mode in ("clock","value") and variant in CASES,"test design")
    expected = json.loads((HERE/"settle_observed_build.json").read_bytes())["sha"]
    require(token(binary.read_bytes())==expected,"observed artifact")
    root.mkdir(mode=0o700)
    ac,b = root/"actor",root/"judge"
    prepare(z,sensor,b,mode,"B")
    prepare(z,sensor,ac,mode,"AC")
    with (ac/"public").open("xb") as out:
        out.write((b/"public").read_bytes())
    marked = now()
    channel = execute(SELF,mode,variant,ac,b,binary)
    dispatched = now()
    after = usage()
    left,right = review(z,ac),review(z,b)
    require(left["channel"]==channel==right["channel"] and left["stamps"]==right["stamps"],"identity")
    counts = {**left["counts"],**right["counts"]}
    if variant!="serial":
        for k in "ABC":
            value = json.loads(((b if k=="B" else ac)/k/"invocations").read_bytes())
            require(value==counts[k][2],"issued reads")
    obs = json.loads((ac/"observed").read_bytes())
    return dict(mode=mode,variant=variant,limits=cap,prior=before,after=after,
                setup_ns=marked-start,run_ns=dispatched-marked,review_ns=now()-dispatched,
                actor=left,judge=right,wire_ns=obs["wire_ns"],counts=counts)


if __name__=="__main__":
    os.umask(0o077)
    role,*argv = sys.argv[1:]
    if role=="trial":
        binary,z,sensor,root,mode,variant = argv
        result = trial(Path(binary).resolve(),Path(z),Path(sensor),Path(root),mode,variant)
        sys.stdout.buffer.write(encoded(result))
    else:
        folder,variant,*argv = argv
        require(role in ("AC","B") and variant in CASES and len(argv)==int(role=="AC"),"role")
        child(role,Path(folder),variant,Path(argv[0]) if argv else None)
