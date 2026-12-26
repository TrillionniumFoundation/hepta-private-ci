"""Compare fixed checkpoints. Training time, total selection and testing are separate."""
from hashlib import sha256
import json
from pathlib import Path
import platform
from statistics import median
import sys

import numpy as np
from threadpoolctl import threadpool_info

from compact import batch, score
from construct import ORDER
from construct_fit import collect, digest, prepare
from optimizers import infer
from prefix import DOMAINS, HERE, load, require

PIN = "e3200de779f33d7bb1859df171c5def5b9861c6837a5a6ad65ad412bc69df2e2"


def check():
    raw = (HERE/"construct_lock.json").read_bytes()
    require(sha256(raw).hexdigest() == PIN,"fit")
    z = json.loads(raw)
    for f,h in z["source"].items():
        require(sha256((HERE/f).read_bytes()).hexdigest() == h,"code")
    return z


def timing(root,d,row):
    cols,data,dev,start = prepare(root,d)
    require(cols == row["columns"],"features")
    samples = {k:[] for k in ORDER}
    for i in range(-1,len(ORDER)):
        for name in ORDER[i:]+ORDER[:i]:
            target = row["arms"][name]
            step,record,snap,times,wall = collect(name,data,dev,start)
            require(step == target["selected"] and all(
                digest(p) == target["digest"][str(k)] and record[k] == target["metrics"][str(k)]
                for k,p in snap.items()),"training replay")
            if i >= 0:
                samples[name].append(dict(selected=times[step],first=times.get(target["first"]),
                                          whole=wall,full=times[max(times)]))
    result = {}
    for name,rows in samples.items():
        require(len(rows) == 6,"rotation")
        center = {k:median(r[k] for r in rows) if rows[0][k] is not None else None for k in rows[0]}
        result[name] = dict(samples=rows,medians=center)
    return result


def evaluate(root,d,folder,row):
    test = batch(load(root,d,("score",)),row["columns"])
    with np.load(folder/(d+".npz"),allow_pickle=False) as f:
        stored = {k:f[k] for k in f.files}
    out = {}
    for name,r in row["arms"].items():
        for t,hashes in r["digest"].items():
            require(digest([stored[f"{name}_{t}_{j}"] for j in range(len(hashes))]) == hashes,
                    "weights")
        def metric(t):
            if t is None:
                return None
            p = [stored[f"{name}_{t}_{j}"] for j in range(len(r["digest"][str(t)]))]
            return score(test,infer(test.x,p))
        out[name] = dict(selected=metric(r["selected"]), first=metric(r["first"]))
    ref = out["full_bp"]["selected"]
    for name,r in out.items():
        r["quality"] = all(r["selected"][k]+.005 >= ref[k] for k in ("old","new","o4"))
    return out


def main(root,folder):
    z = check()
    pools = [{k:p[k] for k in ("num_threads","version","internal_api")} for p in threadpool_info()]
    require(pools and all(p["num_threads"] == 1 for p in pools),"threading")
    out = dict(pin=PIN, program=sha256(Path(__file__).read_bytes()).hexdigest(),
               python=platform.python_version(), numpy=np.__version__, pools=pools)
    for d in DOMAINS:
        scores = evaluate(root,d,folder,z[d])
        clocks = timing(root,d,z[d])
        fast = clocks["greedy"]["medians"]["whole"] < clocks["full_bp"]["medians"]["whole"]
        out[d] = dict(scores=scores,ns=clocks,pass_domain=fast and scores["greedy"]["quality"])
    out["pass_both"] = all(out[d]["pass_domain"] for d in DOMAINS)
    print(json.dumps(out,sort_keys=True,separators=(",",":")))


if __name__ == "__main__":
    main(*(Path(p) for p in sys.argv[1:]))
