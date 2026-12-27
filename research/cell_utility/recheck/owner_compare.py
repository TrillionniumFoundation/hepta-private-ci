"""Alternate published Adam and direct fits, sharing checkpoint and wire export."""
import contextlib
import io
import json
from pathlib import Path
from time import perf_counter_ns
import sys

import numpy as np
import torch
from owner_fit import train as direct,check,data
from export_native import canonical,digest
from train_native_inventory import train as adam


def validate(module,task,dest,path):
    r = json.loads((dest/"training-result.json").read_bytes())
    raw = (dest/f"{task}.native.json").read_bytes()
    wire = json.loads(raw)
    doc,x,y,s = data(path,task)
    check(digest(raw)==r["native_sha256"] and digest(path.read_bytes())==r["input_sha256"],"binding")
    check(wire["lineage_sources"]==r["source_ids"]==sorted(s),"sources")
    check(wire["encoder_sha256"]==doc["encoder_sha256"] and wire["rank"]==4,"profile")
    check(wire["parameter_sha256"]==r["parameter_sha256"],"parameters")
    check(r["correct"]==r["rows"]==8,"accuracy")
    if module=="adam":
        rc = r["receipt"]
        check(rc["steps"]==600 and rc["sample_presentations"]==19200 and rc["unique_rows_seen"]==8
              and rc["updated_head"] and rc["max_gradient_norm"]["head.weight"]>0,"adam")
        compute = round(rc["wall_seconds"]*1e9)
    else:
        compute = r["solve_ns"]
        check(not r["receipt"]["backpropagation"],"direct")
    return r,compute


def compare(rounds):
    methods = {"adam":adam,"direct":direct}
    torch.set_num_threads(1)
    cases = [(kind,i) for i in (1,0) for kind in ("semantic","skill")]
    report = dict(torch=torch.__version__,numpy=np.__version__,threads=torch.get_num_threads(),
                  paired={},runs=[],first="semantic1",source="research fixture",production=False)
    for j in range(rounds):
        for k,(kind,changed) in enumerate(cases):
            case = kind+str(changed)
            path = Path(case+".json")
            name_order = list(methods)[::(-1 if (k+j)%2 else 1)]
            for name in name_order:
                dest = Path(f"{name}_{case}_{j}")
                with contextlib.redirect_stdout(io.StringIO()):
                    start = perf_counter_ns()
                    methods[name](path,dest,kind)
                    full = perf_counter_ns()-start
                r,compute = validate(name,kind,dest,path)
                invariant = {a:r[a] for a in ("owner_cut_digest","encoder_sha256","cell_training_cut_digest",
                                              "input_sha256","correct")}
                meta = report["paired"].setdefault(case,dict(shared=invariant,methods={}))
                check(invariant==meta["shared"],"mismatched comparison")
                fixed = r["parameter_sha256"]
                check(meta["methods"].setdefault(name,fixed)==fixed,"parameter drift")
                report["runs"].append([case,name,j,full,compute,r["serialized_bytes"],
                                       round(r["wall_seconds_with_checkpoint_and_export"]*1e9)])
    return report


def regress():
    x = np.zeros((8,384),np.float32)
    from owner_fit import solve
    try:
        solve(x,np.zeros((8,12)),"semantic")
    except ValueError:
        pass
    else:
        raise ValueError("singular accepted")
    old = json.loads(Path("semantic1.json").read_bytes())
    for t in range(4):
        d = json.loads(canonical(old))
        if t==0:
            d["owner_snapshot"]["records"][0]["record"]["value"]["reserve"] = 7
        if t==1:
            d["feature_rows"][1] = d["feature_rows"][0]
        if t==2:
            d["owner_snapshot"]["scope"] = "unregistered"
        if t==3:
            d["owner_snapshot"]["current_source_ids"].pop()
        path = Path(f"test{t}.json")
        with path.open("xb") as f:
            f.write(canonical(d))
        try:
            data(path,"semantic")
        except ValueError:
            continue
        raise ValueError("wrong input accepted")


if __name__=="__main__":
    regress()
    result = compare(int(sys.argv[1]))
    print(canonical(result).decode())
