"""Post-registration ceiling only. Full C values must never enter earlier decisions."""
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from event_fit import Targets,ident
from offspring_core import Native,INPUTS,data,run,score
from offspring_rules import load_table
from replay import digest,read,same


def audit(args):
    image,extension,root,cache,key=args
    if not (cache/"masks.json").is_file():
        raise ValueError("first freeze B")
    api=Native(image,extension)
    fit=load_table(cache,key,"base")
    b=load_table(cache,key,"masks")["candidates"]
    x,y,meta=data(root,key,"test")
    target=Targets(y)
    ref=read("offspring_"+INPUTS[key]["batch"]+"_score.json")["sources"][key]["masks"]
    table=[]
    for mask in range(256):
        rows,pred,proof=run(api,x,fit["baseline"]["event"],mask)
        same(ident(rows[:meta["b"]]),b[mask]["states"],"B actions")
        same(ident(pred[:meta["b"]]),b[mask]["prefix"],"B predictions")
        item=dict(**score(target,pred,rows,F(fit["scale"]),meta["b"],meta["n"]),frames=proof)
        if str(mask) in ref:
            same(item,ref[str(mask)],"committed results")
        table.append(item)
    dest=cache/(key+"_all.json")
    with dest.open("x") as f:
        json.dump(dict(candidates=table,counts=api.count,digest=ident(table)),f,sort_keys=True,separators=(",",":"))
        f.write("\n")
    return key,digest(dest)


if __name__=="__main__":
    locations=[Path(p).resolve() for p in sys.argv[1:]]
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs=[locations+[k] for k in INPUTS]
        print(json.dumps(dict(pool.map(audit,jobs)),sort_keys=True,indent=2))
