"""Diagnose observer versus complete-panel time budgets without changing either budget."""
from collections import Counter
from contextlib import ExitStack,closing
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic,sleep

from cache_tasks import require
from settle_payer_review import read
from settle_proxy import session
from settle_service import TEST
from settle_store import Store,prepare


class Slow:
    def __init__(self,phase,store,span):
        self.store,self.phase,self.span = store,phase,span
        self.arrivals = []

    def ask(self,i,line,stop):
        self.arrivals.append(round(1000*(monotonic()-self.start)))
        if self.phase=="B" and self.span[i]:
            sleep(self.span[i]/1000)
        return self.store.score(i,line)


def experiment(binary,z,native,span):
    with TemporaryDirectory(prefix="sim-") as temp,ExitStack() as stack:
        root = Path(temp)
        address = str(root/"socket")
        case = root/"case"
        prepare(z,native,"clock",case)
        assigned = json.loads((case/"assignment").read_bytes())
        scorers = {k:Slow(k,stack.enter_context(closing(Store(case/k,v))),span)
                   for k,v in assigned["pins"].items()}
        listener = stack.enter_context(socket.socket(socket.AF_UNIX))
        listener.bind(address)
        listener.listen(1)
        listener.settimeout(50)
        env = dict(os.environ,TMPDIR=temp,RUST_MIN_STACK="8388608",HEPTA_TEST_CACHE_SOCKET=address,
                   HEPTA_TEST_CACHE_DEFERRED="1",HEPTA_TEST_CACHE_SLOT="0")
        env.pop("HEPTA_TEST_CACHE_PREPAID",None)
        proc = subprocess.Popen([binary,"--ignored","--exact",TEST,"--test-threads=1"],env=env,
                                stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        begin = monotonic()
        for scorer in scorers.values():
            scorer.start = begin
        finished = False
        try:
            conn,_ = listener.accept()
            with conn,conn.makefile("rwb") as stream:
                conn.settimeout(110)
                session(stream,0,assigned["ids"],scorers,False,sha256())
                finished = True
        except (ValueError,OSError):
            pass
        finally:
            try:
                out,err = proc.communicate(timeout=25)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=25)
                raise
        outcome = next((s for s in ("missing computed terminal response","ValidityWindow","ContextMismatch")
                        if s.encode() in out+err),"unknown")
        if not proc.returncode:
            require(finished and b"1 passed" in out,"success")
            outcome = "complete"
        return dict(exit=proc.returncode,outcome=outcome,elapsed_ms=round(1000*(monotonic()-begin)),
                    arrivals_ms={k:s.arrivals for k,s in scorers.items()})


def check(data):
    require(data["image"]==read("release_build")["sha"] and data["slot"]==0 and data["mode"]=="clock","image")
    failures = Counter()
    for item in data["delays"]:
        span,arrivals = item["schedule_ms"],item["arrivals_ms"]
        require(len(span)==10 and min(span)>=0 and len(arrivals["A"])==6,"input")
        sequence = sum((arrivals[k] for k in "ABC"),[])
        require(sequence==sorted(sequence) and sequence[-1]<=item["elapsed_ms"],"arrival")
        n = len(arrivals["B"])
        require(1<=n<=10,"progress")
        for j,v in enumerate(arrivals["B"]):
            end = (arrivals["B"]+[item["elapsed_ms"]])[j+1]
            require(end-v+1>=span[j],"delay")
        done = item["exit"]==0
        require(done==(item["outcome"]=="complete") and len(arrivals["C"])==int(done),"use")
        if done:
            require(n==10,"panel")
        failures[item["outcome"]] += 1
    require(sum(failures.values())==12 and failures["complete"]==3,"trials")
    for j,trial in enumerate(data["cross"]):
        require(trial["test"]==j+1 and trial["code"]==101 and trial["ac"]==[[6,3],[0,0]],"early stop")
        require(len(trial["completed_hops_ms"])==trial["b_calls"]==[8,7,1][j],"calls")
        require(trial["b"]==[[8,0],[7,0],[10,0]][j] and trial["relay_ms"]>=sum(trial["completed_hops_ms"]),"relay")
    return dict(outcomes=dict(failures),cross_failures=len(data["cross"]))


if __name__=="__main__":
    os.umask(0o077)
    observed = read("delay")
    result = check(observed)
    if len(sys.argv)>1:
        binary,archive,kernel = map(Path,sys.argv[1:])
        require(sha256(binary.read_bytes()).hexdigest()==observed["image"],"original program")
        result = {v["label"]:experiment(binary.resolve(),archive,kernel,v["schedule_ms"]) for v in observed["delays"]}
    print(json.dumps(result,sort_keys=True,indent=2))
