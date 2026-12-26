"""Portable functional replay, without access to the five machines or their private logs."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import sys
import tempfile
from threadpoolctl import threadpool_limits
from .node import invoke,need
from .relay import read,HERE,collect,heads,actions
from .peer_score import evaluate
from .stage import store


def dispatch(req):
    return invoke(req)


def check(path,pool,batch):
    for req,reply in zip(batch,pool.map(dispatch,batch),strict=True):
        need(reply["result"]["name"]==req["name"])
        (path/("got_"+req["name"])).write_text(json.dumps(reply))


def run(out,dest):
    store(out,dest)
    with ProcessPoolExecutor(max_workers=5) as pool:
        for j in range(4):
            check(dest,pool,[read(dest/f"source{i}_{j}") for i in range(5)])
        parts,_=collect(dest)
        check(dest,pool,[dict(kind="heads",node=i,name=f"heads{i}",parts=parts) for i in range(5)])
        signed=heads(dest)
        need(json.loads(json.dumps(signed))==read(HERE/"heads.json"))
        for j in range(2):
            check(dest,pool,[dict(read(dest/f"consume{i}_{j}"),parts=parts,
                                  expected=signed["roots"][i]) for i in range(5)])
    need(json.loads(json.dumps(actions(dest)))==read(HERE/"actions.json"))
    need(json.loads(json.dumps(evaluate(dest)))==read(HERE/"peer_results.json"))
    print("all moment, model, response and outcome checks passed")


if __name__=="__main__":
    with threadpool_limits(limits=1),tempfile.TemporaryDirectory() as d:
        run(Path(sys.argv[1]),Path(d)/"functional")
