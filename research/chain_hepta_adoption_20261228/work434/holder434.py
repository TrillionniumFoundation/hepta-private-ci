"""Single synthetic holder. Exchange newline-terminated JSON over inherited pipes only."""
from base64 import b64decode,b64encode
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys

HERE=Path(__file__).resolve().parent
S=runpy.run_path(str(HERE/"discovery434.py"))
CODEC="95fed0f50719885964493bbb2c373f80a9ab7f525cf0e425fdc97b5b762867d9"


def unpack(value):
    return b64decode(value,validate=True)


def run(peer,filename):
    S["check"](sha256(filename.read_bytes()).hexdigest()==CODEC,"codec")
    codec=runpy.run_path(str(filename))
    server=S["Endpoint"](codec)
    for line in sys.stdin.buffer:
        req=json.loads(line)
        op=req["op"]
        if op=="install":
            index=unpack(req["index"])
            package=unpack(req["package"])
            role=server.install(index,package)
            out=dict(peer=peer,role=role,package=sha256(package).hexdigest(),
                     directory=sha256(index).hexdigest())
        else:
            if op=="offer":
                data=server.offer(peer,bytes.fromhex(req["directory"]),req["role"],
                                  req["sequence"],req["ticks"]).wire()
            else:
                S["check"](op=="call","operation")
                data=server.handle(req["time"],unpack(req["wire"]))
            out=dict(wire=b64encode(data).decode())
        print(json.dumps(out,separators=(",",":"),sort_keys=True),flush=True)


if __name__=="__main__":
    run(int(sys.argv[1]),Path(sys.argv[2]).resolve())
