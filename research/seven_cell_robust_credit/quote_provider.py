"""Loopback fixture for the separately authorised TaskFlow client. No production identity.
Receipts carry the digest of the actual provider record. The tool runs in a separate process.
"""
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

HERE = Path(__file__).resolve().parent
ROWS = [0,3,3,7]


def digest(data):
    return sha256(data).hexdigest()


def encode(data):
    return (json.dumps(data,separators=(",",":"),sort_keys=True)+"\n").encode()


def ask(raw):
    tool = HERE/"quote_tool.py"
    if digest(tool.read_bytes())!="91f09e7f9887bb2e80d58c576ecb5bdfc538a4ca5fbc3d250921e62bb3645241":
        raise ValueError("catalogue identity")
    setup = dict(jsonrpc="2.0",method="initialize",id=100,params=dict(protocolVersion="2025-06-18",
                 capabilities={},clientInfo=dict(name="hepta-effect-fixture",version="1")))
    ready = dict(jsonrpc="2.0",method="notifications/initialized")
    child = subprocess.run([sys.executable,"-B","-I","-S",tool],input=encode(setup)+encode(ready)+raw+b"\n",
                           capture_output=True,check=True,timeout=1)
    info,reply = list(map(json.loads,child.stdout.splitlines()))
    if (info["id"]!=100 or reply["id"]!=json.loads(raw)["id"] or reply["result"]["isError"]
            or reply["jsonrpc"]!="2.0" or child.stderr):
        raise ValueError("tool frame")
    item, = reply["result"]["content"]
    match = re.fullmatch(r"quote-units=([1-9][0-9]?)",item["text"])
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
            if (type(i) is not int or not 0<=i<len(ROWS) or not re.fullmatch("provider-effect:v1:[0-9a-f]{64}",k)
                    or self.headers["x-hepta-effect-payload-sha256"]!=digest(raw)
                    or obj!=dict(jsonrpc="2.0",id=i,method="tools/call",params=dict(name="quote",arguments=dict(row=ROWS[i])))):
                raise ValueError("intent")
            with h.guard:
                h.posts.append(i)
                if k in h.acks or (h.out/("result-"+str(i))).exists():
                    self.respond(409)
                    return
                units = ask(raw)
                record = encode(dict(key=k,payload=digest(raw),units=units))
                with (h.out/("result-"+str(i))).open("xb") as f:
                    f.write(record)
                    f.flush()
                    os.fsync(f.fileno())
                ack = dict(effect_key=k,payload_sha256=digest(raw),provider_operation_id_sha256=digest(record),status="completed")
                h.acks[k] = (i,ack)
                h.units.append(units)
            if i in (1,3):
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
            if i==3 and h.lookups.count(3)==1:
                self.respond(503)
                return
            self.respond(200,ack)


def observe(child):
    with tempfile.TemporaryDirectory() as temp, ThreadingHTTPServer(("127.0.0.1",0),Provider) as host:
        host.guard = threading.Lock()
        host.posts,host.lookups,host.units,host.errors = [],[],[],[]
        host.acks = {}
        host.out = Path(temp)
        thread = threading.Thread(target=host.serve_forever,daemon=True)
        thread.start()
        try:
            code = child(str(host.server_port),temp)
        finally:
            host.shutdown()
            thread.join(timeout=5)
        with host.guard:
            return dict(code=code,posts=host.posts,lookups=host.lookups,units=host.units,errors=host.errors)


def test():
    def child(port,temp):
        env = dict(os.environ,HEPTA_QUOTE_PORT=port,HEPTA_QUOTE_OUTPUT=temp)
        return subprocess.call(["just","test","-p","codex-hepta-agentd","--locked","--lib",
                                "-E","test(quote_authorized_readback)","--retries","0"],env=env)
    result = observe(child)
    print("provider audit",json.dumps(result,sort_keys=True),flush=True)
    expected = dict(code=0,posts=[0,1,2,3],lookups=[1,3,3],units=[13,43,43,19],errors=[])
    return int(result!=expected)


if __name__=="__main__":
    sys.exit(test())
