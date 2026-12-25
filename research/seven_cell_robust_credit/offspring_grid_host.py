"""Use only public prefix features and fixed A/B fits for the numeric job."""
import json
from pathlib import Path
import sys

from offspring_core import INPUTS,data,ident
from offspring_grid import batch
from replay import digest,HERE,same


def prepare(root,folder,dest):
    rows=[]
    expected=[]
    for k in INPUTS:
        x,_,meta=data(root,k,"fit")
        a=json.loads((folder/(k+"_base.json")).read_bytes())
        same(meta,a["info"],"prefix lengths")
        _,r,t=a["baseline"]["event"]["option"]
        rows.append([x,r,t])
        table=json.loads((folder/(k+"_masks.json")).read_bytes())
        expected.append(ident([item["states"] for item in table["candidates"]]))
    dest.write_text("INPUTS="+json.dumps(rows,separators=(",",":"))+"\n"+(HERE/"offspring_grid.py").read_text())
    result=batch(rows,False)
    same(result["keys"],expected,"native HIA trajectories")
    print(json.dumps(dict(source=digest(dest),result=result),sort_keys=True,indent=2))


if __name__=="__main__":
    prepare(*(Path(p).resolve() for p in sys.argv[1:]))
