"""Supervise a frozen policy, independently registered TaskFlow reads and delayed public delivery."""
from hashlib import sha256
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
from urllib.parse import unquote

import socket
from year_clock import outcome
from year_policy import kernel
from sense_prepare import check,put

HERE = Path(__file__).resolve().parent
C = "508572e15a79803ab55a2349585f12938ec5707bb21fa321a57de9721dd8261c"
TOOL = "5f73ed993fef0c38eca712c8da06c4db48936074cf611cfe62a3f32afa8dfdf6"


def digest(data):
    return sha256(data).hexdigest()


def encode(data):
    return (json.dumps(data,separators=(",",":"),sort_keys=True)+"\n").encode()


def ask(raw,path):
    tool = HERE/"year_tool.py"
    if digest(tool.read_bytes())!=TOOL:
        raise ValueError("catalogue identity")
    setup = dict(jsonrpc="2.0",method="initialize",id=100,params=dict(protocolVersion="2025-06-18",
                 capabilities={},clientInfo=dict(name="hepta-effect-fixture",version="1")))
    ready = dict(jsonrpc="2.0",method="notifications/initialized")
    child = subprocess.run([sys.executable,"-B","-I","-S",tool,path],input=encode(setup)+encode(ready)+raw+b"\n",
                           capture_output=True,check=True,timeout=2)
    info,reply = list(map(json.loads,child.stdout.splitlines()))
    if (info["id"]!=100 or reply["id"]!=json.loads(raw)["id"] or reply["result"]["isError"]
            or reply["jsonrpc"]!="2.0" or child.stderr):
        raise ValueError("tool frame")
    item, = reply["result"]["content"]
    match = re.fullmatch(r"annual=(-?[0-9]{1,17})",item["text"])
    if item["type"]!="text" or not match:
        raise ValueError("tool output")
    return int(match[1])


class Provider(BaseHTTPRequestHandler):
    def log_message(self,*_):
        pass

    def respond(self,status,payload=None):
        data = b"" if payload is None else encode(payload)
        self.send_response(status)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Content-Type","application/json")
        self.end_headers()
        if data:
            self.wfile.write(data)

    def do_POST(self):
        h = self.server
        try:
            n = int(self.headers.get("Content-Length","-1"))
            if not 0<n<=4096 or self.path!="/dispatch":
                raise ValueError("dispatch")
            self.connection.settimeout(2)
            raw = self.rfile.read(n)
            obj = json.loads(raw)
            i = obj["id"]
            k = self.headers["idempotency-key"]
            if (type(i) is not int or not 0<=i<30 or not re.fullmatch("provider-effect:v1:[0-9a-f]{64}",k)
                    or self.headers["x-hepta-effect-payload-sha256"]!=digest(raw)):
                raise ValueError("operation")
            with h.guard:
                call,row,t = h.current
                request = dict(name="annual",arguments=dict(series=row,step=t))
                if (i!=call or obj!=dict(jsonrpc="2.0",id=i,method="tools/call",params=request)):
                    raise ValueError("intent")
                h.posts.append(i)
                if k in h.acks or (h.out/("result-"+str(i))).exists():
                    self.respond(409)
                    return
                units = ask(raw,h.out/("offer-"+str(i)))
                record = encode(dict(key=k,payload=digest(raw),units=units,series=row,step=t))
                with (h.out/("result-"+str(i))).open("xb") as f:
                    f.write(record)
                    f.flush()
                    os.fsync(f.fileno())
                ack = dict(effect_key=k,payload_sha256=digest(raw),provider_operation_id_sha256=digest(record),status="completed")
                h.acks[k] = (i,ack)
                h.units[i] = units
            if i in h.lost:
                self.close_connection = True
                return
            self.respond(200,ack)
        except (KeyError,TypeError,ValueError,subprocess.SubprocessError) as error:
            h.errors.append(type(error).__name__)
            self.respond(400)

    def do_GET(self):
        h = self.server
        k = unquote(self.path.removeprefix("/status/"))
        with h.guard:
            if not self.path.startswith("/status/") or k not in h.acks:
                h.errors.append("Unknown")
                self.respond(404)
                return
            i,ack = h.acks[k]
            h.lookups.append(i)
            if (self.headers.get("idempotency-key")!=k or
                    self.headers.get("x-hepta-effect-payload-sha256")!=ack["payload_sha256"]):
                h.errors.append("lookup")
                self.respond(400)
                return
            if i==h.lost[1] and h.lookups.count(i)==1:
                self.respond(503)
                return
            self.respond(200,ack)


def play(client,host,jobs,settle):
    applied = []
    paid_loss = stale_loss = avoided = purchases = 0
    with client.makefile("rwb",buffering=0) as source:
        for series in range(6):
            cmd = [sys.executable,"-B","-S",HERE/"year_policy.py",HERE,HERE/"stackA",HERE,str(series)]
            with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as policy:
                try:
                    for j in range(5):
                        idx = series*5+j
                        i,t,g,s,old,signal,truth,buy,credit = jobs[idx]
                        issued = json.loads(policy.stdout.readline(128))
                        check(issued==[i,j,old,buy] and j==t,"policy readback")
                        with host.guard:
                            check(host.current is None,"pending operation")
                            if buy:
                                put(host.out/("offer-"+str(idx)),encode([i,j,signal]))
                                host.current = idx,i,j
                        client.sendall(encode(issued))
                        record = json.loads(source.readline(128))
                        check(record==[i,j,buy,signal if buy else old],"applied")
                        with host.guard:
                            check((host.units[idx]==signal if buy else idx not in host.units),"tool delivery")
                            host.current = None
                        applied.append(record)
                        base,new,delta = outcome(old,signal,truth,s)
                        a,c = divmod(settle(abs(truth-old),abs(truth-record[3]),s),2048)
                        check(a==base and c==(new if buy else base) and delta==credit,"cost")
                        stale_loss += a
                        paid_loss += c
                        avoided += buy*delta
                        purchases += buy
                        if j<4:
                            # Disclose the value only after receipt, including for the unpurchased arm.
                            policy.stdin.write(encode([i,j,signal]))
                            policy.stdin.flush()
                    policy.stdin.close()
                    check(not policy.stdout.read(1) and policy.wait(timeout=5)==0,"end policy")
                except BaseException:
                    policy.kill()
                    raise
        check(not source.read(1),"command count")
    check(avoided==stale_loss-paid_loss-64*purchases,"actual effect")
    return dict(actions=len(applied),buys=purchases,skips=len(applied)-purchases,fee=64*purchases,
                loss=paid_loss,baseline=stale_loss,net=avoided,applied=digest(encode(applied)))


def supervise(jobs,settle):
    owned = [i for i,x in enumerate(jobs) if x[7]]
    check(len(owned)>=2,"need two purchases")
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1",0),Provider) as host, \
            socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as server:
        host.guard = threading.Lock()
        host.posts,host.lookups,host.errors = [],[],[]
        host.units,host.acks = {},{}
        host.current = None
        host.lost = owned[:2]
        host.out = Path(tmp)
        server.bind(str(host.out/"orders"))
        server.listen(1)
        server.settimeout(0.3)
        thread = threading.Thread(target=host.serve_forever,daemon=True)
        thread.start()
        try:
            env = dict(os.environ,HEPTA_QUOTE_PORT=str(host.server_port),HEPTA_QUOTE_OUTPUT=tmp)
            cmd = ["just","test","-p","codex-hepta-agentd","--locked","--lib",
                   "-E","test(year_authorized_readback)","--retries","0"]
            with subprocess.Popen(cmd,env=env) as child:
                while True:
                    try:
                        peer,_ = server.accept()
                        break
                    except TimeoutError:
                        check(child.poll() is None,"no client")
                with peer:
                    peer.settimeout(12)
                    metrics = play(peer,host,jobs,settle)
                check(child.wait(timeout=30)==0,"agentd")
        finally:
            host.shutdown()
            thread.join(timeout=5)
        with host.guard:
            check(not host.errors and host.posts==owned and len(host.acks)==len(owned),"exactly one each")
            check(host.lookups==host.lost+[host.lost[-1]],"lost reply recovery")
            return dict(**metrics,cold_policies=6,dispatches=len(host.posts),results=len(host.units),
                        lost=2,lookups=len(host.lookups),unavailable=1,duplicates=0,skip_calls=0,
                        reopens=len(owned),terminal_replays=len(owned),commands=digest(encode(host.posts)))


def test():
    check(digest((HERE/"year_test.json").read_bytes())==C,"future ledger")
    sample = json.loads((HERE/"year_test.json").read_bytes())["sample"]
    raw = (HERE/"year_jobs").read_bytes()
    check(digest(raw)==sample["orders"],"trial binding")
    jobs = json.loads(raw)
    check(len(jobs)==sample["n"]==30,"sample")
    owned = []
    try:
        details = supervise(jobs,kernel(HERE,owned))
    finally:
        for fd in owned:
            os.close(fd)
    check(all(details[k]==sample[k] for k in ("buys","net")),"ledger")
    names = ["year_provider.py","year_policy.py","year_case.rs","year_tool.py","quote_bind.py",
             "year_cells.hepta","year_clock.py","year_data.py","year_export.json"]
    record = dict(trial=C,jobs=sample["orders"],details=details,code={p:digest((HERE/p).read_bytes()) for p in names})
    print("provider audit",json.dumps(record,sort_keys=True),flush=True)


if __name__=="__main__":
    test()
