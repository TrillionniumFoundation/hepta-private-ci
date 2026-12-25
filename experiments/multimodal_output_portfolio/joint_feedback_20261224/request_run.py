"""Invoke an unmodified Agentd integration test or a distinct local protocol replay."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from request_host import start,serve,check,numbers

TEST="learning_fit::orders::release_only_confirmed_orders"


class LocalPeer:
    def __init__(self,i):
        self.i=i
        self.buf=bytes((1,i))
        self.sent=[]

    def sendall(self,msg):
        check(not self.buf and len(msg)==2 and msg[0]==self.i and msg[1]<=1,"order")
        if not self.sent:
            self.buf=b"\x02"+msg
        else:
            check(self.sent==[msg],"delivery")
        self.sent.append(msg)

    def recv(self,n):
        part,self.buf=self.buf[:1],self.buf[1:]
        return part


def simulate(state):
    for i in range(84):
        peer=LocalPeer(i)
        state.deliver(peer)
        check(len(peer.sent)==2,"messages")
    return state.settle()


def sha(path):
    h=sha256()
    with open(path,"rb") as f:
        while chunk:=f.read(1<<20):
            h.update(chunk)
    return h.hexdigest()


def trial(folder,lib,shared,force,destination,agent=None):
    os.umask(0o077)
    begin=perf_counter_ns()
    where=Path(destination)
    with ExitStack() as stack:
        state=start(stack,folder,lib,shared,force)
        loaded=perf_counter_ns()
        if agent is None:
            info=dict(host="memory simulator")
            wall=perf_counter_ns()
            stats=simulate(state)
            finished=perf_counter_ns()
        else:
            root=stack.enter_context(TemporaryDirectory(prefix="req",dir="/tmp"))
            addr=root+"/control"
            sock=stack.enter_context(socket.socket(socket.AF_UNIX))
            sock.bind(addr)
            sock.listen(4)
            pool=stack.enter_context(ThreadPoolExecutor(1))
            exe,cli,cwd=map(lambda p:Path(p).resolve(),agent)
            env=dict(os.environ,HEPTA_COGNITIVE_TEST_CODEX_EXE=str(cli),
                     HEPTA_TEST_SOCKET_TMPDIR=root,HEPTA_NATIVE_CAPTURE_TEST_TMPDIR=root,
                     HEPTA_TEST_HIA_ORDER_SOCKET=addr,RUST_TEST_THREADS="1")
            env.pop("HEPTA_TEST_HIA_ORDER_BATCH",None)
            paths=[exe,cli]
            info=dict(host="Agentd test",binary=sha(exe),cli=sha(cli),test=TEST)
            def invoke():
                cmd=[str(exe),"--exact",TEST,"--nocapture"]
                result=subprocess.run(cmd,env=env,cwd=cwd,timeout=420,stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT)
                with (where/"private.log").open("xb") as f:
                    f.write(result.stdout)
                check(result.returncode==0 and result.stdout.count(b"test result: ok. 1 passed;")==5,
                      "driver and four children")
                return sha256(result.stdout).hexdigest()
            future=pool.submit(invoke)
            wall=perf_counter_ns()
            stats=serve(sock,state)
            completed=future.result()
            finished=perf_counter_ns()
            check([sha(p) for p in paths]==[info["binary"],info["cli"]],"binary changed")
            info.update(log_hash=completed,processes=5,driver_decisions=88,ledger_entries=176)
        stats.update(info,lib=shared,load_ns=loaded-begin,wall_ns=finished-wall)
        with (where/"private.json").open("xb") as f:
            f.write(numbers(state.results))
        with (where/"receipt.json").open("xb") as f:
            f.write(numbers(stats))
    return stats


if __name__=="__main__":
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument("folder",type=Path)
    ap.add_argument("library",type=Path)
    ap.add_argument("destination",type=Path)
    ap.add_argument("--agent",nargs=3,metavar=("TEST_EXE","CLI","PACKAGE"))
    ap.add_argument("--force",action="store_true")
    ns=ap.parse_args()
    ns.destination.mkdir(mode=0o700)
    print(trial(ns.folder,ns.library,json.loads(Path("sense-build.json").read_text())["shared"],
                ns.force,ns.destination,ns.agent))
