"""One local producer per training service. A fresh receiver restores all exact moments."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

import numpy as np

from dialogue_data import load
from dialogue_fit import digest,inputs
from interval_frame import FRAME,KINDS,native,restore,unpack
from prefix import HERE,require
from quadratic import P,S,RIDGE,expand,lift
from quadratic_eval import PINS

PROGRAMS = ("INTERVAL_PLAN.md","interval_transfer.py","interval_frame.py","interval_restore.cc",
            "quadratic_counts.cc","quadratic.py","quadratic_eval.py","dialogue_data.py",
            "dialogue_fit.py","dialogue_inputs.json","dialogue_sources.json")
SIZE = 26


def exact(api,h):
    a,b = expand(api,h)
    a.flat[::P+1] += RIDGE
    return digest(lift(np.linalg.solve(a,b)))


def receive(base,lib):
    api = native(lib)
    expected = {f"{i}.{k}" for i in range(SIZE) for k in KINDS}
    require({p.name for p in base.iterdir()}==expected, "membership")
    first = (HERE/"quadratic_fit1.json").read_bytes()
    require(sha256(first).hexdigest()==PINS[0], "origin")
    lock = json.loads(first)["methods"]["direct"]
    total = {k:np.zeros(S+P,np.uint32) for k in KINDS}
    decode = {k:0 for k in KINDS}
    per_source = []
    checked = 0
    for i in range(SIZE):
        frames = {}
        for k in KINDS:
            t = clock()
            raw = (base/f"{i}.{k}").read_bytes()
            local,mask = unpack(raw,k,i)
            if mask:
                local = restore(api,local,mask)
            frames[k] = local
            total[k] += local
            decode[k] += clock()-t
        require(np.array_equal(frames["polarity"],frames["interval"]),"local inverse")
        restored = restore(api,frames["interval"],intervals=True)
        require(np.array_equal(restored,frames["raw"]), "local exact")
        checked += len(restored)
        per_source.append(frames["raw"])
    models = {}
    for k in KINDS:
        t = clock()
        full = total[k] if k=="raw" else restore(api,total[k],intervals=True)
        decode[k] += clock()-t
        require(np.array_equal(full,total["raw"]),"integer merge")
        require(sha256(full.tobytes()).hexdigest()==lock["check"]["counts_sha256"],"locked counts")
        models[k] = exact(api,full)
        require(models[k]==lock["digest"], "model")
    # Compute each retained sum from the other sources, without unsigned subtraction.
    for i in range(SIZE):
        require(np.all(total["raw"]>=per_source[i]),"membership")
        retained = total["raw"]-per_source[i]
        other = np.zeros_like(retained)
        for j,x in enumerate(per_source):
            if i!=j:
                other += x
        require(np.array_equal(retained,other),"withdrawal")
        checked += len(other)
    print(json.dumps(dict(rows=int(total["raw"][0]),counts=len(total["raw"]),models=models,
                          withdrawals=SIZE,source_checks=checked,ns=decode)))


def main(panel):
    tr = load(panel,"train",inputs()["train"])
    require(np.array_equal(np.unique(tr.source),np.arange(SIZE)), "train roster")
    cfg = dict(sources={f:sha256((HERE/f).read_bytes()).hexdigest() for f in PROGRAMS},
               ns={},parallelism=4,header=FRAME.size)
    with TemporaryDirectory() as t:
        lib = Path(t)/"interval.so"
        start = clock()
        subprocess.run(["g++","-std=c++17","-O3","-shared","-fPIC","-Wall","-Wextra","-Werror",
                        str(HERE/"interval_restore.cc"),"-o",str(lib)],check=True)
        cfg["ns"]["compile"] = clock()-start
        cfg["library"] = sha256(lib.read_bytes()).hexdigest()
        base = Path(t)/"frames"
        base.mkdir()
        for i in range(SIZE):
            rows = tr.source==i
            np.savez(base/f"{i}.npz",x=tr.x[rows],y=tr.y[rows])

        def sender(i):
            cmd = [sys.executable,"-B",str(HERE/"interval_frame.py"),str(base),str(i),str(lib)]
            return json.loads(subprocess.check_output(cmd))
        start = clock()
        with ThreadPoolExecutor(max_workers=cfg["parallelism"]) as pool:
            records = list(pool.map(sender,range(SIZE)))
        cfg["ns"]["senders"] = clock()-start
        cfg["ns"]["peers"] = [r.pop("ns") for r in records]
        for i,r in enumerate(records):
            (base/f"{i}.npz").unlink()
            for k in KINDS:
                require((base/f"{i}.{k}").stat().st_size==r["arms"][k]["sent"],"frame length")
        cfg["peers"] = records
        cfg["totals"] = {k:{j:sum(r["arms"][k][j] for r in records)
                           for j in records[0]["arms"][k]} for k in KINDS}
        cfg["rows"] = sum(r["rows"] for r in records)
        require(cfg["rows"]==len(tr.y),"total")
        start = clock()
        cmd = [sys.executable,"-B",str(HERE/"interval_transfer.py"),"receive",str(base),str(lib)]
        out = json.loads(subprocess.check_output(cmd))
        require(out["rows"]==len(tr.y),"sample alignment")
        cfg["ns"]["receiver"] = clock()-start
        cfg["ns"]["decode"] = out.pop("ns")
        cfg["receiver"] = out
    print(json.dumps(cfg,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    if sys.argv[1]=="receive":
        receive(Path(sys.argv[2]),Path(sys.argv[3]))
    else:
        main(Path(sys.argv[1]))
