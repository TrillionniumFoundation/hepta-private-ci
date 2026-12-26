"""Run the existing eight-slot Agentd protocol after HIA assignment."""
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import sys
from tempfile import TemporaryFile

from cache_audit import draw
from cache_owner import WORD,serve
from cache_tasks import HERE,ref,require,tasks
from quarter_bare import mapped
from sensor_routes import LOCK,MODES,split

GATE = "9c6a0eea13c00bf6c998e8f43c0a613bdb4df68e6545128197b44a3c9c9684e5"


def plan():
    raw = (HERE/"sensor_routes.json").read_bytes()
    require(sha256(raw).hexdigest()==GATE,"sensor plans")
    data = json.loads(raw)
    require(data["kernel"]==LOCK and set(data["modes"])==set(MODES),"routing")
    return data["modes"]


def run(archive,address,sensor,mode):
    book = plan()[mode]
    fds = []
    try:
        fn = mapped(sensor,LOCK,"sensor",fds)["sensor_bit"]
        groups = []
        for tag in "ABC":
            data = split(mode,book["cuts"],tasks(archive,tag)[0],fn)
            groups.append([[(ref(t),t.x,t.y) for t in bucket] for bucket in data])
    finally:
        while fds:
            os.close(fds.pop())
    a,b,c = groups
    with TemporaryFile() as storage, socket.socket(socket.AF_UNIX) as server:
        for i in range(8):
            for _,_,y in draw(a[i],3)+draw(b[i],5)+c[i][:1]:
                storage.write(WORD.pack(y))
        storage.flush()
        require(storage.tell()==4*72,"protocol inputs")
        server.settimeout(450)
        server.bind(address)
        try:
            server.listen(1)
            print("ready",file=sys.stderr,flush=True)
            transcript = serve(server,groups,book,storage)
            # The reusable protocol helper labels receipts with the previous clock plan.
            # The evidence for this instance is the actual checked plan and routing mode.
            transcript.update(gate=GATE,mode=mode)
            return transcript
        finally:
            os.unlink(address)


if __name__=="__main__":
    os.umask(0o077)
    print(json.dumps(run(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]),sys.argv[4]),
                     sort_keys=True,indent=2))
