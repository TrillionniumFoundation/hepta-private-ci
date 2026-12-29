"""Rerun the frozen task using the experimental self-hosted hardware profile.

Wide, inline and C images execute every update, from identical states. Keep all timings and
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
ORDERS = ("ABCCBA","CBAABC","BCAACB","ACBBCA","BACCAB","CABBAC")


from fp_trial import case,core

WORD = "07468e55ff551691c8d7797f722e358b3261c67a067372a6880d427dd2314b9f"
ORDER = "033744abe73ec2bc48e4718b427b327246b0ffa3"
INLINE = "452df4e926ac407f2fff01d5372d32c87c55da3f59fb24477ebe9afa890cc8d9"
PAST = "17f27e42fadb14a5b471c96e535072ce14ab9790903af8d5df3075a81e92d0af"


def run(archive,prior,qual,old,hardware,folder,variant,out):
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    control = json.loads(pin(old,STRICT))
    previous = json.loads(pin(ROOT/"fp_trial.json",PAST))
    pin(ROOT/"fp_trial.py",previous["design"])
    info = json.loads(pin(folder/"word_images.json",WORD))
    other = json.loads(pin(variant/"inline_images.json",INLINE))
    need(other["plan"]==ORDER and other["parent"]==WORD,"inline")
    q = json.loads(pin(qual,QUAL))
    need(control["plan"]==PLAN and control["model"]==q["hardware"]["source"]==SOURCE,
         "reference")
    pin(ROOT/"sequence_trial.py",control["source"])
    pin(ROOT/"sequence_cell.py",control["api"])
    pin(ROOT/"sequence_qualify.py",q["source"])
    programs = info["programs"]
    fast = other["programs"]["sequence"]["image"]
    wide = programs["sequence"]["image"]
    cells = {"A":Cell(hardware/"hw/a.so",control["image"]),
             "B":Cell(folder/"sequence0/kernel.so",wide),
             "C":Cell(variant/"sequence0/kernel.so",fast)}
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
    need([evaluation(cells["C"],initial(seed),tests) for seed in SEEDS]==start,"initial inline")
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
    need(len(rows)==len(previous["rows"]) and all(a["observed"]==b["observed"] and
         a["config"]==b["config"] and a["order"]==b["order"] for a,b in zip(
              rows,previous["rows"],strict=True)),"prior panel")
    report = dict(plan=ORDER,design=digest(Path(__file__).read_bytes()),strict=STRICT,
                  images=WORD,prior=PAST,hardware=control["image"],wide=wide,inline=fast,variant=INLINE,
                  short=short,initial=[digest(package(x)) for x in start],rows=rows,
                  active=False,stock=False,settlement=False,torch=torch.__version__)
    with out.open("xb") as f:
        f.write(package(report))


if __name__=="__main__":
    run(*(Path(v).resolve() for v in sys.argv[1:]))
