"""Create four task shards. This module is used at setup only, never in the device policy."""
from dataclasses import asdict
import json
from pathlib import Path
import sys

from peer_agent import basis_for,canonical
from peer_fixture import read
from peer_protocol import HERE,load,replay
from ticket_env import scenario


def shards(book):
    catalog,_,_ = read(book)
    b = json.loads((HERE/"peer_data.json").read_bytes())["basis"]
    for i in range(4):
        policies = []
        for model in range(3):
            table = [[k,address,scores[model]] for k,address,scores in catalog.values()
                     if address is not None]
            policies.append(dict(basis=basis_for(b,model),rows=table))
        groups = []
        for g in range(8):
            tasks = [asdict(scenario("dev",70000+512*g+t*4+i)) for t in range(128)]
            groups.append(dict(model=(g+i)%3,tasks=tasks))
        yield dict(node=i,groups=groups,policies=policies)


if __name__=="__main__":
    output = Path(sys.argv[2])
    output.mkdir(mode=0o700)
    for shard in shards(sys.argv[1]):
        (output/f"node{shard['node']}.json").write_bytes(canonical(shard))
