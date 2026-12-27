"""Two stdio peers. AC keeps the original Rust socket, B scores only realized B actions."""
from contextlib import closing,ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns as now

from cache_tasks import encoded,require
from settle_payer import Scorer,ask
from settle_proxy import session
from settle_service import TEST
from settle_split_setup import combined
from settle_store import Store,token


def receive():
    line = sys.stdin.buffer.readline(512)
    require(0<len(line)<512 and line.endswith(b"\n"),"frame")
    data = json.loads(line)
    require(encoded(data)==line,"canonical")
    return data


def send(data):
    sys.stdout.buffer.write(encoded(data))
    sys.stdout.buffer.flush()


def record(root,result):
    with (root/"observed").open("xb") as log:
        log.write(encoded(result))


def verify_reply(request,reply):
    require(isinstance(reply,list) and len(reply)==4 and encoded(reply[:3])==encoded(request),"echo")
    bit = reply[-1]
    require(type(bit)==int and bit in (0,1),"score")
    return bit


def evaluate(root):
    manifest = json.loads((root/"assignment").read_bytes())
    require(set(manifest["pins"])=={"B"} and not any((root/k).exists() for k in "AC"),"B only")
    mode = manifest["mode"]
    pin = manifest["pins"]["B"]
    folder = root/"B"
    turns = []
    channel = sha256()
    with closing(Store(folder,pin,lambda i,s:ask(folder,pin,i,s)[0])) as scorer:
        send(["ready","B",mode])
        for i in range(80):
            query = receive()
            started = now()
            require(type(query)==list and len(query)==3 and query[0]==mode and
                    type(query[1])==int and query[1]==i,"order")
            score,reason = scorer.score(i,query[2])
            require(reason=="new","repeated")
            reply = [*query,score]
            channel.update(encoded(query))
            channel.update(encoded(reply))
            turns.append(now()-started)
            send(reply)
    require(receive()==["close",mode],"end")
    record(root,dict(mode=mode,role="B",channel=channel.hexdigest(),service_ns=turns))
    send(["done","B",mode,channel.hexdigest()])


class Remote:
    def __init__(self,mode,ids):
        self.mode = mode
        self.channel = sha256()
        self.times = []

    def ask(self,index,line,stop):
        require(not stop and index==len(self.times),"B sequence")
        request = [self.mode,index,line]
        started = now()
        send(request)
        reply = receive()
        elapsed = now()-started
        hit = verify_reply(request,reply)
        self.times.append(elapsed)
        self.channel.update(encoded(request))
        self.channel.update(encoded(reply))
        return hit,"new"


def experiment(root,binary,worker=Remote,*,prepaid=False,observed=False,assemble=combined,scorer=Scorer):
    require(not (prepaid and observed),"conflicting settlement")
    info = json.loads((root/"assignment").read_bytes())
    require(set(info["pins"])==set("AC") and not (root/"B").exists(),"AC only")
    mode = info["mode"]
    ids = assemble(root,(root/"public").read_bytes())
    image = token(binary.read_bytes())
    logs = []
    transcript = sha256()
    remote = worker(mode,ids)
    elapsed = []
    with ExitStack() as context:
        scorers = {"B":remote}
        for key in "AC":
            peer = scorer(root/key,info["pins"][key])
            context.callback(peer.close)
            scorers[key] = peer
        folder = context.enter_context(TemporaryDirectory(prefix="bx-"))
        addr = str(Path(folder)/"peer")
        require(len(os.fsencode(addr))<104,"socket path")
        listener = context.enter_context(socket.socket(socket.AF_UNIX))
        listener.settimeout(45)
        listener.bind(addr)
        listener.listen(1)
        send(["ready","AC",mode])
        require(receive()==["begin",mode],"start")
        for slot in range(8):
            start = now()
            env = dict(os.environ,TMPDIR=folder,RUST_MIN_STACK="8388608",HEPTA_TEST_CACHE_SOCKET=addr,
                       HEPTA_TEST_CACHE_SLOT=str(slot),HEPTA_TEST_CACHE_DEFERRED="1")
            env.pop("HEPTA_TEST_CACHE_PREPAID",None)
            env.pop("HEPTA_TEST_CACHE_OBSERVED",None)
            if observed:
                env["HEPTA_TEST_CACHE_OBSERVED"] = "1"
            if prepaid:
                env["HEPTA_TEST_CACHE_PREPAID"] = "1"
            proc = subprocess.Popen([binary,"--ignored","--exact",TEST,"--test-threads=1"],env=env,
                                    stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                conn,_ = listener.accept()
                with conn,conn.makefile("rwb") as stream:
                    conn.settimeout(110)
                    wire = remote.wire(stream,slot) if prepaid or observed else stream
                    logs.append(session(wire,slot,ids,scorers,False,transcript,observed=observed))
                out,err = proc.communicate(timeout=30)
                require(proc.returncode==0 and b"1 passed" in out and TEST.encode() in out,"Rust result")
            except Exception:
                if proc.poll() is None:
                    try:
                        out,err = proc.communicate(timeout=15)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        out,err = proc.communicate(timeout=30)
                else:
                    out,err = proc.communicate(timeout=30)
                import re
                raw = out+b"\n"+err
                tags = [w for w in ("validitywindow","contextmismatch","missing computed terminal response","timeout","timed out","deadline","expired","aborted","busy","broken pipe",
                                "panic","assertion","unexpected","refused","interrupted") if w.encode() in raw.lower()]
                lines = [s.decode() for s in re.findall(rb"([a-zA-Z0-9_]+\.rs:\d+:\d+)",raw)]
                with (root/"failure").open("xb") as failed:
                    failed.write(encoded(dict(slot=slot,code=proc.returncode,b_calls=len(remote.times),
                                              elapsed_ns=now()-start,tags=tags,where=lines,
                                              digest=token(out+err),busy=b"Error: Busy" in out+err)))
                raise
            elapsed.append(now()-start)
    require(len(remote.times)==80 and image==token(binary.read_bytes()),"completion")
    extra = remote.summary() if prepaid or observed else {}
    record(root,dict(mode=mode,role="AC",channel=remote.channel.hexdigest(),roundtrip_ns=remote.times,**extra,
                     elapsed_ns=elapsed,binary=image,assignment=token(encoded(ids)),
                     transcript=transcript.hexdigest(),logs=logs))
    send(["done","AC",mode,remote.channel.hexdigest()])


if __name__=="__main__":
    os.umask(0o077)
    if os.isatty(0):
        import tty
        tty.setraw(0)
    role,folder,*args = sys.argv[1:]
    root = Path(folder)
    require(not (root/"observed").exists() and not (root/"failure").exists(),"existing result")
    if role=="B":
        require(not args,"evaluator args")
        evaluate(root)
    else:
        require(role=="AC" and len(args)==1,"actor args")
        experiment(root,Path(args[0]).resolve())
