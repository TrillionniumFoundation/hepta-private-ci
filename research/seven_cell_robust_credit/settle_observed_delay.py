"""Inject waiting at the two observed-panel barriers in isolation. No change to test limits."""
from contextlib import closing,ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns as now,sleep

from cache_tasks import HERE,require
from settle_observed import Observed,unpack
from settle_panel import evidence
from settle_proxy import session
from settle_service import TEST
from settle_store import Store,prepare

WAITS = [(0,0),(6,0),(0,6),(11,0),(0,11),(6,6),(7,7),(8,8),(9,7),(7,9),(0,0)]


def trial(binary,archive,sensor,pause):
    with TemporaryDirectory(prefix="observed-",dir="/tmp") as d,ExitStack() as stack:
        case = Path(d)/"case"
        prepare(archive,sensor,"clock",case)
        info = json.loads((case/"assignment").read_bytes())
        stores = {k:stack.enter_context(closing(Store(case/k,p))) for k,p in info["pins"].items()}
        ids = info["ids"]
        events = []
        def milestone(label):
            events.append([label,now()-t0])
        class Here:
            def __init__(self,k):
                self.phase = k
            def ask(self,i,line,stop):
                require(not stop,"restart")
                milestone(self.phase)
                return stores[self.phase].score(i,line)
        issued = []
        def rpc(query):
            j = len(issued)
            milestone("input"+str(j))
            if j==0:
                actions,stamp = unpack(query,ids,"clock",0)
                bits = [stores["B"].score(i,line)[0] for i,line in enumerate(actions)]
                key = [*evidence("clock",0,actions,bits),stamp]
                result = ["scored",*key,bits]
            else:
                require(j==1 and query==["replayed",*issued[0][1:-1]],"confirmation")
                result = ["verified",*query[1:]]
            issued.append(result)
            milestone("ready"+str(j))
            if pause[j]:
                sleep(pause[j])
            milestone("sent"+str(j))
            return result
        verifier = Observed("clock",ids,rpc)
        scorers = {"A":Here("A"),"C":Here("C"),"B":verifier}
        address = str(Path(d)/"peer")
        s = stack.enter_context(socket.socket(socket.AF_UNIX))
        s.settimeout(40)
        s.bind(address)
        s.listen(1)
        env = dict(os.environ,TMPDIR=d,RUST_MIN_STACK="8388608",HEPTA_TEST_CACHE_SOCKET=address,
                   HEPTA_TEST_CACHE_SLOT="0",HEPTA_TEST_CACHE_DEFERRED="1",HEPTA_TEST_CACHE_OBSERVED="1")
        env.pop("HEPTA_TEST_CACHE_PREPAID",None)
        t0 = now()
        process = subprocess.Popen([binary,"--ignored","--exact",TEST,"--test-threads=1"],env=env,
                                   stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        error = None
        try:
            conn,_ = s.accept()
            with conn,conn.makefile("rwb") as stream:
                conn.settimeout(60)
                session(verifier.wire(stream,0),0,ids,scorers,False,sha256(),observed=True)
        except (OSError,ValueError) as exc:
            error = type(exc).__name__
        finally:
            try:
                out,err = process.communicate(timeout=35)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=20)
                raise
        milestone("end")
        raw = out+b"\n"+err
        tags = [s for s in ("ValidityWindow","ContextMismatch","missing computed terminal response",
                            "deadline","timed out","timeout","broken pipe") if s.lower().encode() in raw.lower()]
        sites = [m.decode() for m in re.findall(rb"([a-zA-Z0-9_]+\.rs:\d+:\d+)",raw)]
        counts = {p:list(v.db.execute("SELECT COUNT(*),COUNT(hit),COALESCE(SUM(paid),0) "
                                     "FROM settlement").fetchone()) for p,v in stores.items()}
        if not process.returncode:
            require(error is None and b"1 passed" in out and TEST.encode() in out,"trial")
        return dict(exit=process.returncode,error=error,tags=tags,sites=sites,actions=counts,
                    spent_ns=events[-1][1],events=events,observations=len(verifier.rows),
                    replayed=len(verifier.times),barriers=len(issued),wait_seconds=pause,
                    source=sha256(raw).hexdigest())


def check(summary):
    build = json.loads((HERE/"settle_observed_build.json").read_bytes())
    require(summary["build"]==build["sha"] and len(summary["cases"])==len(WAITS),"build")
    result = []
    for entry,w in zip(summary["cases"],WAITS,strict=True):
        require(tuple(entry["wait_seconds"])==w and entry["observations"]==10,"case")
        events = entry["events"]
        names = [v for v,_ in events]
        times = [t for _,t in events]
        require(times==sorted(times) and times[-1]==entry["spent_ns"] and names[:6]==["A"]*6,"clock")
        for j in range(entry["barriers"]):
            i = names.index("input"+str(j))
            require(names[i+1:i+3]==["ready"+str(j),"sent"+str(j)] and
                    times[i+2]-times[i+1]>=10**9*w[j],"injection")
        require(entry["actions"]["A"]==[6,6,3] and entry["actions"]["B"][:2]==[10,10],"before")
        if entry["exit"]==0:
            require(entry["replayed"]==10 and entry["actions"]["C"][:2]==[1,1] and
                    entry["barriers"]==2 and entry["error"] is None,"success")
        result.append([entry["exit"],entry["replayed"],entry["actions"]["C"][0]])
    return result


if __name__=="__main__":
    if len(sys.argv)==1:
        print(check(json.loads((HERE/"settle_observed_delay.json").read_bytes())))
    else:
        binary,archive,sensor = [Path(v).resolve() for v in sys.argv[1:]]
        bundle = dict(build=sha256(binary.read_bytes()).hexdigest(),cases=[])
        require(bundle["build"]==json.loads((HERE/"settle_observed_build.json").read_bytes())["sha"],"binary")
        for span in WAITS:
            bundle["cases"].append(trial(binary,archive,sensor,span))
            print(json.dumps(bundle["cases"][-1],sort_keys=True),flush=True)
        check(bundle)
