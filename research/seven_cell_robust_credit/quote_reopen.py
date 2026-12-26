"""A new provider process per connection. The supervisor owns the socket, never the provider key index."""
from http.server import HTTPServer
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace

from quote_provider import Provider, digest, encode

HERE = Path(__file__).resolve().parent


def sync(path):
    fd = os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def restore(path):
    found = {}
    for file in sorted(path.glob("result-*")):
        if not re.fullmatch("result-[0-3]",file.name) or file.is_symlink() or file.stat().st_size>512:
            raise ValueError("result member")
        raw = file.read_bytes()
        obj = json.loads(raw)
        if set(obj)!={"key","payload","units"} or raw!=encode(obj):
            raise ValueError("result encoding")
        name,body = obj["key"],obj["payload"]
        if not re.fullmatch("provider-effect:v1:[0-9a-f]{64}",name) or name in found:
            raise ValueError("result key")
        if (not re.fullmatch("[0-9a-f]{64}",body) or type(obj["units"]) is not int
                or not 0<obj["units"]<100):
            raise ValueError("result values")
        found[name] = (int(file.name[-1]),dict(effect_key=name,payload_sha256=body,
                       provider_operation_id_sha256=digest(raw),status="completed"))
    return found


class Handler(Provider):
    def respond(self,status,payload=None):
        host = self.server
        if self.command=="GET" and status==200:
            if (payload["effect_key"]!=self.headers.get("idempotency-key") or
                    payload["payload_sha256"]!=self.headers.get("x-hepta-effect-payload-sha256")):
                raise ValueError("lookup mismatch")
        if self.command=="GET" and status==503:
            with (host.out/"failed-once").open("xb") as f:
                f.write(b"3")
                f.flush()
                os.fsync(f.fileno())
        sync(host.out)
        super().respond(status,payload)


def single(fd,root):
    index = restore(root)
    failed = root/"failed-once"
    previous = []
    if failed.exists():
        if failed.read_bytes()!=b"3":
            raise ValueError("failure counter")
        previous = [3]
    h = SimpleNamespace(guard=threading.Lock(),out=root,acks=index,posts=[],units=[],errors=[],lookups=list(previous))
    old = len(index)
    with socket.socket(fileno=fd) as stream:
        stream.settimeout(3)
        Handler(stream,stream.getpeername(),h)
        sync(root)
    return dict(posts=h.posts,lookups=h.lookups[len(previous):],units=h.units,errors=h.errors,prior=old)


class Listener(HTTPServer):
    def finish_request(self,request,client_address):
        fd = request.fileno()
        result = subprocess.run([sys.executable,"-B","-S",Path(__file__).resolve(),"worker",str(fd),self.out],
                                pass_fds=(fd,),capture_output=True,timeout=8)
        if result.returncode!=0:
            self.errors.append("worker")
            return
        self.reports.append(json.loads(result.stdout))

    def handle_error(self,request,client_address):
        self.errors.append("connection")


def supervise(child):
    with tempfile.TemporaryDirectory() as tmp, Listener(("127.0.0.1",0),Handler) as server:
        server.out = Path(tmp)
        server.reports,server.errors = [],[]
        thread = threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            code = child(str(server.server_port),tmp)
        finally:
            server.shutdown()
            thread.join(timeout=10)
        summary = {k:[v for r in server.reports for v in r[k]] for k in ("posts","lookups","units","errors")}
        summary["errors"].extend(server.errors)
        return dict(code=code,workers=len(server.reports),recovered=[r["prior"] for r in server.reports],**summary)


def test():
    def call(port,tmp):
        env = dict(os.environ,HEPTA_QUOTE_PORT=port,HEPTA_QUOTE_OUTPUT=tmp)
        return subprocess.call(["just","test","-p","codex-hepta-agentd","--locked","--lib",
                                "-E","test(quote_authorized_readback)","--retries","0"],env=env)
    result = supervise(call)
    print("provider audit",json.dumps(result,sort_keys=True),flush=True)
    return int(result!=dict(code=0,workers=7,posts=[0,1,2,3],lookups=[1,3,3],units=[13,43,43,19],
                            errors=[],recovered=[0,1,2,2,3,4,4]))


if __name__=="__main__":
    if len(sys.argv)==4 and sys.argv[1]=="worker":
        print(json.dumps(single(int(sys.argv[2]),Path(sys.argv[3])),sort_keys=True))
    else:
        sys.exit(test())
