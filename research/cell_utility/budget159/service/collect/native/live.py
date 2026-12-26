"""Use the native receiver as the only consumer on the active message path."""
from hashlib import sha256
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now

from ..collect import metrics
from ..protocol import GROUPS,M,HERE,check,pins
from ...trial.train import dump,read,seed_at
from .bench import build,LOC,digest
from .bank import Bank


def stage(procs,bank,timers):
    start=now()
    for j,child in enumerate(procs):
        bank.read(j,child.stdout.fileno())
    ready=now()
    decision=bank.close_phase()
    timers.append([ready-start,now()-ready])
    return decision


def command(procs,token):
    for child in procs:
        check(child.stdin.write(token)==1)


def sample(folder,src,model,group,native):
    peers=[]
    times=[]
    bank=Bank(group,native)
    feeds=[]
    try:
        for j in range(M):
            peers.append(sp.Popen([sys.executable,"-B","-m","budget159.service.collect.worker",
                                  str(src),str(model),str(folder),group,str(j)],
                                 stdin=sp.PIPE,stdout=sp.PIPE,bufsize=0))
        decision=stage(peers,bank,times)
        check(bank.use(decision)==0)
        if decision[3]:
            bank.resume(decision)
            command(peers,b'1')
            decision=stage(peers,bank,times)
        used=bank.use(decision)
        command(peers,b'0')
        for peer in peers:
            check(peer.stdout.read(1)==b"" and peer.wait()==0)
        for j in range(M):
            line=[bank.buffer[8+8*j:16+8*j].hex()]
            if bank.phase:
                line.append(bank.buffer[128+8*j:136+8*j].hex())
            feeds.append(line)
    finally:
        for peer in peers:
            if peer.poll() is None:
                peer.kill()
            peer.wait()
            peer.stdin.close()
            peer.stdout.close()
    return feeds,used,times


def run(folder,src,model):
    raw=(HERE/"history.json").read_bytes()
    check(digest(raw)=="7b5935222bb7d1ba2c543b18004a7e24d5bafcf4e17f7112ee7b2ada1c391f66")
    data=read(HERE,"history.json")
    check(data["seed"]==seed_at(HERE/"history.txt") and data["pins"]==pins())
    report=dict(internal=True,history=digest(raw),simulated=True)
    clock={}
    with TemporaryDirectory() as tmp:
        ids,cost,calls,_=build(Path(tmp))
        check(ids==read(LOC,"parity.json")["build"])
        report["hia"]=ids["hia"]["digest"]
        clock["build"]=cost
        for group in GROUPS:
            start=now()
            frames,decision,t=sample(folder,src,model,group,calls["hia"])
            clock[group]=dict(total_ns=now()-start,stages_ns=t)
            # Only now consult the earlier run for agreement.
            ref=data[group]
            check(ref["arms"]["primary"]==decision and ref["frames"]==frames)
            docs=[read(folder,group+"-"+str(j)+".json") for j in range(M)]
            check([[d["tasks"],d["actions"]] for d in docs]==ref["digests"])
            for key,value in metrics(docs).items():
                check(value==ref[key])
            report[group]=dict(decision=decision,stages=len(t),peers=M,
                               actions=ref["meter"]["attempts"],tasks=ref["meter"]["arrivals"])
            print(group,decision,flush=True)
    report["source"]={n:sha256((LOC/n).read_bytes()).hexdigest() for n in ("bank.py","live.py")}
    dump(folder/"active.json",report)
    dump(folder/"active_ns.json",clock)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
