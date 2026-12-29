"""Rerun the frozen task using the experimental self-hosted hardware profile.

All three images execute every update, from identical states. Keep all timings and
fail if an initial, training, validation or generative replay differs.
"""
import json
from pathlib import Path
import sys

from sequence_trial import (DEV,EMBED,HEAD,JOINT,PLAN,QUAL,SEEDS,SIZES,SOURCE,Cell,
                            digest,evaluation,flat,generation,initial,inputs,need,
                            package,pin,train_one)
from sequence_qualify import smoke

ROOT = Path(__file__).resolve().parent
STRICT = "5d202b9366ae6dccd0dd0a857b67e47ad42873d49de0a2bc8b95f9c33157c8d3"
IMAGES = "9840baa14c7d2b421fe25cdce2bf27c542263938ef9406b35732924fb3477594"
PROBES = "fb59e7f3d2e795df2b38840727a01266a9ac83759e8505ca6c18195a722f0080"
UNROLL = "63cf1869970c5d08a3ca015c403df7ae6f151dd770190f3629b86299f2c71947"
UNROLL_PROBES = "5f9ccdfecf5266de241bc3c455a0549117eaae86458605231e130232fcc96d87"
ORDERS = ("ABCCBA","CBAABC","BCAACB","ACBBCA","BACCAB","CABBAC")


def case(cell,seed,mode,train,tests):
    x = initial(seed)
    states = []
    for epoch in (1,2,3):
        x,info = train_one(cell,x,mode,train)
        row = dict(epoch=epoch,state=digest(x),embed=digest(x[:8*EMBED]),train=info)
        if epoch!=2:
            row["dev"] = evaluation(cell,x,tests)
        states.append(row)
    return dict(epochs=states,generation=generation(cell,x,seed))


def core(row):
    d = json.loads(package(row))
    for e in d["epochs"]:
        del e["train"]["ns"]
    return dict(epochs=d["epochs"],generation=d["generation"])


def run(archive,prior,qual,old,hardware,folder,faster,out):
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    control = json.loads(pin(old,STRICT))
    info = json.loads(pin(folder/"build/images.json",IMAGES))
    pin(folder/"probes.json",PROBES)
    second = json.loads(pin(faster/"build/images.json",UNROLL))
    pin(faster/"probes.json",UNROLL_PROBES)
    need(second["base"]==IMAGES and second["compiler"]==info["compiler"],"unroll")
    q = json.loads(pin(qual,QUAL))
    need(control["plan"]==PLAN and control["model"]==q["hardware"]["source"]==SOURCE,
         "reference")
    pin(ROOT/"sequence_trial.py",control["source"])
    pin(ROOT/"sequence_cell.py",control["api"])
    pin(ROOT/"sequence_qualify.py",q["source"])
    sse = info["programs"]["sequence"]["image"]
    cells = {"A":Cell(hardware/"hw/a.so",control["image"]),
             "B":Cell(folder/"build/sequence0/kernel.so",sse),
             "C":Cell(faster/"build/sequence0/kernel.so",second["programs"]["sequence"]["image"])}
    short = smoke(cells["B"])
    need(short["rejected"]==28,"reject count")
    for a,b in zip(short["modes"],q["strict"]["modes"],strict=True):
        need((a["state"],a["events"])==(b["state"],b["events"]),"short")
    cshort = smoke(cells["C"])
    for d in (short,cshort):
        for row in d["modes"]:
            need(row.pop("execution_ns")>0,"clock")
    need(cshort==short,"helper smoke")
    print("smoke",short["rejected"],flush=True)
    panels,meta = inputs(archive,prior)
    tests = {k:flat(v) for k,v in zip(DEV,panels[1:],strict=True)}
    need(package(meta)==package(control["meta"]),"panel")
    start = [evaluation(cells["B"],initial(seed),tests) for seed in SEEDS]
    need(start==[v["dev"] for v in control["initial"]],"initial")
    need([evaluation(cells["C"],initial(seed),tests) for seed in SEEDS]==start,"initial unroll")
    rows = []
    progress = out.with_suffix(".partial")
    need(not out.exists() and not progress.exists(),"new run")
    for j,ref in enumerate(control["runs"]):
        n,seed,mode = (ref[k] for k in ("n","seed","mode"))
        need(n in SIZES and seed in SEEDS and mode in (JOINT,HEAD),"case")
        train = flat(panels[0][:n])
        truth = core(ref)
        timing = []
        order = ORDERS[j%6]
        for tag in order:
            rec = case(cells[tag],seed,mode,train,tests)
            need(core(rec)==truth,"case "+str((j,n,seed,mode,tag)))
            timing.append([v["train"]["ns"] for v in rec["epochs"]])
        rows.append(dict(index=j,order=order,config=[n,seed,mode],ns=timing,
                         observed=digest(package(core(rec)))))
        with progress.open("ab") as saved:
            saved.write(package(rows[-1]))
        print(j,n,seed,mode,order,[sum(c) for c in timing],flush=True)
    report = dict(plan=PLAN,design=digest(Path(__file__).read_bytes()),strict=STRICT,
                  images=IMAGES,probes=PROBES,unroll=UNROLL,unroll_probes=UNROLL_PROBES,hardware=control["image"],hia=sse,
                  short=short,initial=[digest(package(x)) for x in start],rows=rows,
                  active=False,stock=False,settlement=False,torch=torch.__version__)
    with out.open("xb") as f:
        f.write(package(report))


if __name__=="__main__":
    run(*(Path(v).resolve() for v in sys.argv[1:]))
