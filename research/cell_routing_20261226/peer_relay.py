"""Recreate the relay with four separate Python processes per barrier in a temporary workspace."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from peer_agent import canonical,digest,require
from peer_device import CUT,empty
from peer_four import route
from peer_pack import shards
from peer_protocol import HERE
from ticket_env import CODE


def step(path,t,inbox):
    call = [sys.executable,"-B","-S","peer_device.py",str(t)]
    data = subprocess.run(call,cwd=path,input=canonical(inbox),stdout=subprocess.PIPE,check=True)
    return json.loads(data.stdout)


def reproduce(simulator,book):
    module = Path(simulator).read_bytes()
    require(sha256(module).hexdigest()==CODE,"simulator")
    evidence = json.loads((HERE/"peer_four.json").read_bytes())
    with TemporaryDirectory() as tmp, ThreadPoolExecutor(max_workers=4) as pool:
        nodes = []
        for shard in shards(book):
            p = Path(tmp)/str(shard["node"])
            p.mkdir(mode=0o700)
            nodes.append(p)
            for name in ("peer_device.py","peer_agent.py","ticket_env.py"):
                (p/name).write_bytes((HERE/name).read_bytes())
            (p/"ticket_api.py").write_bytes(module)
            (p/"shard.json").write_bytes(canonical(shard))
        inbox = [empty() for _ in nodes]
        barriers = []
        for t in range(CUT+1):
            jobs = [pool.submit(step,p,t,x) for p,x in zip(nodes,inbox)]
            rows = [r.result() for r in jobs]
            require(rows==evidence["barriers"][t],"independent execution")
            inbox = route(t,[r["out"] for r in rows])
            barriers.append(rows)
        return digest(barriers)


if __name__=="__main__":
    print(reproduce(sys.argv[1],sys.argv[2]))
